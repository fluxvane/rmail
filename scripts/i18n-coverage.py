#!/usr/bin/env python3
"""How much of Nimbra each language speaks (locales/<id>/*.ftl, against English's).

    scripts/i18n-coverage.py          # write the table in CONTRIBUTING.md (between the
                                      # i18n markers)
    scripts/i18n-coverage.py de sq    # list what each language lacks, and what it still
                                      # has that English no longer does

A message a language lacks is shown in English, so a language can ship before it is
whole. Only the macOS file of platform/ is counted: the three define the same messages.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCALES = ROOT / "locales"
DOC = ROOT / "CONTRIBUTING.md"
ENGLISH = "en-US"
START, END = "<!-- i18n:start -->", "<!-- i18n:end -->"
# Each language in itself, as Settings › General › Language lists it (src/i18n.rs).
NAMES = {
    "en-US": "English",
    "de": "Deutsch",
    "fr": "Français",
    "es": "Español",
    "it": "Italiano",
    "pt-BR": "Português (Brasil)",
    "pt-PT": "Português (Portugal)",
    "sq": "Shqip",
    "nl": "Nederlands",
    "da": "Dansk",
    "sv": "Svenska",
    "nb": "Norsk bokmål",
    "pl": "Polski",
    "cs": "Čeština",
    "tr": "Türkçe",
    "ru": "Русский",
    "uk": "Українська",
    "ja": "日本語",
    "ko": "한국어",
    "zh-Hans": "简体中文",
    "zh-Hant": "繁體中文",
    "fi": "Suomi",
    "hu": "Magyar",
    "ro": "Română",
    "el": "Ελληνικά",
}
MESSAGE = re.compile(r"^([a-zA-Z][a-zA-Z0-9_-]*)\s*=", re.M)


def messages(locale):
    """Every message id of a locale, by the file it is in ("settings", "platform/macos")."""
    found = {}
    folder = LOCALES / locale
    for path in sorted(folder.rglob("*.ftl")):
        name = path.relative_to(folder).with_suffix("").as_posix()
        if name.startswith("platform/") and name != "platform/macos":
            continue
        for match in MESSAGE.finditer(path.read_text(encoding="utf-8")):
            found[match.group(1)] = name
    return found


def table():
    english = messages(ENGLISH)
    rows = ["| Language | Translated | Coverage |", "| --- | --- | --- |"]
    for locale, name in NAMES.items():
        if not (LOCALES / locale).is_dir():
            continue
        have = len(set(messages(locale)) & set(english))
        share = 100 * have // max(len(english), 1)
        rows.append(f"| {name} (`{locale}`) | {have} of {len(english)} | {share}% |")
    return "\n".join(rows)


def write_readme():
    text = DOC.read_text(encoding="utf-8")
    if START not in text or END not in text:
        sys.exit(f"CONTRIBUTING.md has no {START} … {END} markers")
    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    DOC.write_text(f"{head}{START}\n{table()}\n{END}{tail}", encoding="utf-8")
    print(table())


def report(locale):
    english, theirs = messages(ENGLISH), messages(locale)
    missing = sorted(set(english) - set(theirs), key=lambda k: (english[k], k))
    stale = sorted(set(theirs) - set(english), key=lambda k: (theirs[k], k))
    print(f"{locale}: {len(english) - len(missing)} of {len(english)} translated")
    for title, keys, where in (("Missing", missing, english), ("No longer in English", stale, theirs)):
        if keys:
            print(f"\n{title} ({len(keys)}):")
            for key in keys:
                print(f"  {where[key]}.ftl  {key}")


if __name__ == "__main__":
    wanted = sys.argv[1:]
    if not wanted:
        write_readme()
    for locale in wanted:
        if not (LOCALES / locale).is_dir():
            sys.exit(f"no locales/{locale}")
        report(locale)
