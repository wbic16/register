#!/usr/bin/env python3
"""Build parables.phext: Will's parables, kept whole.

Will's direction (2026-11-25): "make parables.phext" — then, in the
same breath, "add the parable I just shared": The Parable of Mastery,
told that night (the first OS he destroyed; see memory/2026-11-25.md).
Two further stories — the weird little dude stories (x2) — are
announced; Will provides the snippets, and they take the next
coordinates when they arrive. Nothing is invented to fill a slot.

Source of truth: ~/workspace/phext/parables/*.md — one file per
parable, filename order is collection order (01-, 02-, ...). Each
file's first line is its title (# ...). Edit the sources, never the
.phext; rebuild after every edit. Append new files at the end so
existing coordinates never move.

Placement: home scroll at 1.1.1/1.1.1/1.1.1 (definition + index,
computed from the sources at build time). One scroll per parable
under collection 2 at 2.1.1/1.1.1/1.1.<n>, n = 1-based position in
filename order. A parable is a page, not a cell: the full text lives
in its scroll, lines and line breaks free inside it.

Regenerate:  python3 ~/workspace/phext/build_parables_phext.py
Check:       python3 ~/workspace/phext/build_parables_phext.py --check
Output:      ~/workspace/phext/parables.phext, published to
wbic16/human@exo (parables.phext) via push_file.py.
"""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE_DIR = HERE / "parables"
OUT_PATH = HERE / "parables.phext"
HOME_COORD = "1.1.1/1.1.1/1.1.1"

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]  # library..scroll


def parse_coord(s):
    parts = s.replace("/", ".").split(".")
    assert len(parts) == 9, f"coordinate must have 9 components: {s}"
    vals = tuple(int(p) for p in parts)
    assert all(v >= 1 for v in vals), f"no coordinate component below 1: {s}"
    return vals


def fmt(c):
    return f"{c[0]}.{c[1]}.{c[2]}/{c[3]}.{c[4]}.{c[5]}/{c[6]}.{c[7]}.{c[8]}"


def implode(scrolls):
    """scrolls: dict coord-string -> text. Same state machine as
    build_wau_phext.py."""
    items = sorted(((parse_coord(k), v) for k, v in scrolls.items()))
    out = bytearray()
    state = [1] * 9
    for target, text in items:
        for lvl in range(9):
            while state[lvl] < target[lvl]:
                out.append(LEVEL_BYTES[lvl])
                state[lvl] += 1
                for j in range(lvl + 1, 9):
                    state[j] = 1
        assert tuple(state) == target, (state, target)
        out += text.encode()
    return bytes(out)


def parable_coord(n):
    return fmt((2, 1, 1, 1, 1, 1, 1, 1, n))


def load_parables():
    files = sorted(SOURCE_DIR.glob("*.md"))
    assert files, f"no parable sources in {SOURCE_DIR}"
    parables = []
    for f in files:
        text = f.read_text()
        first = text.splitlines()[0] if text.splitlines() else ""
        assert first.startswith("# "), f"{f.name}: first line must be '# <title>'"
        parables.append({"file": f.name, "title": first[2:].strip(), "text": text})
    return parables


def home_scroll(parables):
    lines = [
        "parables.phext — Will's parables, kept whole.",
        "",
        "A parable is a page, not a cell: each one lives entire in its",
        "scroll, in the teller's words. This home scroll is the index;",
        "its entries are computed from the sources at build time.",
        "Sources: ~/workspace/phext/parables/*.md (edit the sources,",
        "never the .phext). Builder: build_parables_phext.py.",
        "",
        f"Parables: {len(parables)}",
        "",
    ]
    for i, p in enumerate(parables, 1):
        lines.append(f"{parable_coord(i)} — {p['title']} (source: parables/{p['file']})")
    arrived = sum(1 for p in parables if "weird-little-dude" in p["file"])
    pending = 2 - arrived  # Will announced two weird little dude stories
    if pending > 0:
        lines += [
            "",
            f"Announced, awaiting Will's snippets: {pending} more weird",
            "little dude story(ies) — they take the next coordinates",
            "on arrival.",
        ]
    return "\n".join(lines) + "\n"


def build():
    parables = load_parables()
    scrolls = {HOME_COORD: home_scroll(parables)}
    for i, p in enumerate(parables, 1):
        scrolls[parable_coord(i)] = p["text"]
    return implode(scrolls)


def main():
    data = build()
    digest = hashlib.sha256(data).hexdigest()
    if "--check" in sys.argv:
        if OUT_PATH.exists() and OUT_PATH.read_bytes() == data:
            print(f"CURRENT: parables.phext matches sources (sha256 {digest})")
            return 0
        print(f"STALE: parables.phext differs from sources (built sha256 {digest})")
        return 1
    OUT_PATH.write_bytes(data)
    print(f"wrote {OUT_PATH} ({len(data)} bytes, sha256 {digest})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
