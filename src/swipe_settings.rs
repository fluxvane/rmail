//! Settings › General › Swipe Actions: what two fingers across a row of the message list
//! do, and whether the mouse swipes too (`swipe.rs`). Built from the window's own rows and choices; there is no Figma frame
//! for it yet.

use super::*;
use crate::swipe::{SwipeAction, Swipes};

impl SettingsWindow {
    pub(super) fn swipe_settings(&mut self, t: &Theme, cx: &mut Context<Self>) -> AnyElement {
        let swipes = self.owner.read(cx).swipes;
        let names = SwipeAction::ALL.map(SwipeAction::name);
        let names = names.each_ref().map(|name| name.as_ref());
        let place = |action: SwipeAction| {
            SwipeAction::ALL
                .iter()
                .position(|a| *a == action)
                .unwrap_or(0)
        };
        let pick = |change: fn(&mut Swipes, SwipeAction)| {
            move |this: &mut Self, i: usize, cx: &mut Context<Self>| {
                let mut next = swipes;
                change(&mut next, SwipeAction::ALL[i]);
                this.owner.update(cx, |n, cx| n.set_swipes(next, cx));
            }
        };
        let right = row(
            t,
            &t!("settings-swipe-right"),
            &t!("settings-swipe-right-detail"),
            self.choice_with(
                t,
                "swipe-right",
                &t!("settings-swipe-right"),
                &names,
                place(swipes.right),
                cx,
                pick(|s, a| s.right = a),
            ),
        );
        let left = row(
            t,
            &t!("settings-swipe-left"),
            &t!("settings-swipe-left-detail"),
            self.choice_with(
                t,
                "swipe-left",
                &t!("settings-swipe-left"),
                &names,
                place(swipes.left),
                cx,
                pick(|s, a| s.left = a),
            ),
        );
        let left_full = row(
            t,
            &t!("settings-swipe-left-full"),
            &t!("settings-swipe-left-full-detail"),
            self.choice_with(
                t,
                "swipe-left-full",
                &t!("settings-swipe-left-full"),
                &names,
                place(swipes.left_full),
                cx,
                pick(|s, a| s.left_full = a),
            ),
        );
        // Kept with the swipes, not the settings: a switch row like `toggle`'s.
        let mouse = row(
            t,
            &t!("settings-swipe-mouse"),
            &t!("settings-swipe-mouse-detail"),
            switch(t, swipes.mouse)
                .id("swipe-mouse")
                .stop(self.stops.get("swipe-mouse", cx).round(10.5), t)
                .on_click(cx.listener(move |this, _, _, cx| {
                    let next = Swipes {
                        mouse: !swipes.mouse,
                        ..swipes
                    };
                    this.owner.update(cx, |n, cx| n.set_swipes(next, cx));
                })),
        );
        group(
            t,
            Some(&t!("settings-swipe-actions")),
            vec![right, left, left_full, mouse],
        )
    }
}
