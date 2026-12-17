//! Memory the app has freed, handed back to the system. The allocator keeps freed pages
//! for the next allocation, and Activity Monitor counts them as the app's own until the
//! system runs short and asks for them: after a burst (an email's picture decoded, a large
//! mailbox listed) Nimbra would look as large as it was at its busiest. Measured on a Mac:
//! 269 MB down to 117 MB after reading a few emails.

#[cfg(any(target_os = "macos", all(target_os = "linux", target_env = "gnu")))]
mod settling {
    use std::sync::{Condvar, Mutex};
    use std::time::{Duration, Instant};

    /// How long things stay quiet after the last `settle` before the memory is handed
    /// back: a burst (pictures decoded one after another, a mailbox listed) is let finish.
    const QUIET: Duration = Duration::from_secs(2);
    /// Nothing is handed back sooner after the app starts: launching is left alone.
    const LAUNCHING: Duration = Duration::from_secs(5);

    /// When `settle` was last asked, while a give-back is due.
    static ASKED: Mutex<Option<Instant>> = Mutex::new(None);
    static WAKE: Condvar = Condvar::new();

    pub fn settle() {
        *ASKED.lock().unwrap() = Some(Instant::now());
        WAKE.notify_one();
    }

    /// The thread: asleep until asked (no timer, so an idle app is never woken), then
    /// once things have been quiet for `QUIET`, and not while launching, hands back.
    pub fn run() {
        let started = Instant::now();
        let mut asked = ASKED.lock().unwrap();
        loop {
            let Some(at) = *asked else {
                asked = WAKE.wait(asked).unwrap();
                continue;
            };
            let due = (at + QUIET).max(started + LAUNCHING);
            let now = Instant::now();
            if now < due {
                asked = WAKE.wait_timeout(asked, due - now).unwrap().0;
                continue;
            }
            *asked = None;
            drop(asked);
            super::give_back();
            asked = ASKED.lock().unwrap();
        }
    }
}

/// Starts the thread that hands freed memory back after activity (`settle`).
pub fn install() {
    #[cfg(any(target_os = "macos", all(target_os = "linux", target_env = "gnu")))]
    let _ = std::thread::Builder::new()
        .name("nimbra-memory".into())
        .spawn(settling::run);
}

/// Memory was let go (an email's picture decoded, a conversation closed, a mailbox listed,
/// the app sent to the background): it is handed back once things are quiet. Cheap: call
/// it as often as it happens.
pub fn settle() {
    #[cfg(any(target_os = "macos", all(target_os = "linux", target_env = "gnu")))]
    settling::settle();
}

/// Hands back what the allocator holds freed, now.
#[cfg(target_os = "macos")]
fn give_back() {
    unsafe extern "C" {
        fn malloc_zone_pressure_relief(zone: *mut std::ffi::c_void, goal: usize) -> usize;
    }
    // SAFETY: a null zone asks every malloc zone; a goal of 0 frees all it can. The call
    // takes the zones' own locks, so it is safe while other threads allocate.
    unsafe {
        malloc_zone_pressure_relief(std::ptr::null_mut(), 0);
    }
}

/// Hands back what the allocator holds freed, now.
#[cfg(all(target_os = "linux", target_env = "gnu"))]
fn give_back() {
    // SAFETY: glibc's malloc_trim takes the arenas' locks; 0 keeps no padding at the top.
    unsafe {
        libc::malloc_trim(0);
    }
}
