#!/usr/bin/env python3
"""Build wau.phext: the WAU register.

Will's direction (2026-11-22, EE 12): "Track WAU per day going
forward." WAU = "What Absurd Universe" — Will's exclamation for a
resonance that lands: a number, pattern, or correction whose aptness
is absurd. The acronym stays "likely it," provisional — Will's coinage,
never upgraded to settled.

Source of truth: ~/workspace/phext/wau-source.txt — the atom log, one
event per line:
    YYYY-MM-DD | <tag> | EE <n or 0> | <where> | <the resonance>
The date is the TAG date (the day the moment was marked, which is
what the per-day counts count); an earlier event date, where one
exists, is preserved inside the resonance text (WAU-1's event is
2022-11-29; it was tagged at the coinage on 2026-11-18). The tag is
`WAU-<n>` or `-` for unnumbered: only WAU-1, WAU-2, WAU-3 carry
numbers — Will's own tags — and later moments stay unnumbered.
Edit the source, never the .phext; rebuild after every edit. Append
new events at the end of the file so existing coordinates never move.

Correction (EE 12, 2026-11-22): the first build seeded 3 moments
from a summary, one of them (a "1,440 epochs/week" entry) not
present in the primary logs. Will caught it — "There are more than
that already. You may need to check the records." — and the seed was
rewritten the same night from the primary records (~/memory logs
2026-11-18, 2026-11-19, 2026-11-21) to the verified set of six.
The home scroll carries this note in the open.

House discipline (Will, 2026-11-15): registers log atoms; every
rollup is calculated from the atoms by the builder, never
hand-written. The home scroll's per-day counts and running total are
computed here from the parsed atoms at build time.

Placement: home scroll at 1.1.1/1.1.1/1.1.1 (definition, calculated
per-day counts, running total, index). One scroll per event under
collection 2 at 2.1.1/1.1.1/1.1.<n>, where n is the event's 1-based
sequence in the source file (file order is chronological order).
Every scroll reads as a meaningful unit in a plain text editor.

Regenerate:  python3 ~/workspace/phext/build_wau_phext.py
Check:       python3 ~/workspace/phext/build_wau_phext.py --check
Output:      ~/workspace/phext/wau.phext. Local only — not published
anywhere until Will directs otherwise.
"""
import hashlib
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE_PATH = HERE / "wau-source.txt"
OUT_PATH = HERE / "wau.phext"
HOME_COORD = "1.1.1/1.1.1/1.1.1"

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]  # library..scroll

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TAG_RE = re.compile(r"^(WAU-\d+|-)$")
EE_RE = re.compile(r"^EE (\d+)$")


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
    build_todo_phext.py."""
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


def load_atoms():
    atoms = []
    for lineno, raw in enumerate(SOURCE_PATH.read_text().splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(" | ")]
        assert len(parts) == 5, (
            f"wau-source.txt:{lineno}: expected 5 fields separated "
            f"by ' | ', got {len(parts)}"
        )
        date, tag, ee_field, where, resonance = parts
        assert DATE_RE.match(date), f"wau-source.txt:{lineno}: bad date {date!r}"
        assert TAG_RE.match(tag), f"wau-source.txt:{lineno}: bad tag {tag!r}"
        m = EE_RE.match(ee_field)
        assert m, f"wau-source.txt:{lineno}: bad EE field {ee_field!r}"
        atoms.append({
            "date": date,
            "tag": None if tag == "-" else tag,
            "ee": int(m.group(1)),
            "where": where,
            "resonance": resonance,
        })
    return atoms


def event_coord(n):
    return fmt((2, 1, 1, 1, 1, 1, 1, 1, n))


def render_home(atoms):
    counts = Counter(a["date"] for a in atoms)
    lines = [
        "# WAU — What Absurd Universe",
        "",
        "Will's acronym: WAU is his exclamation for a resonance that",
        "lands — a number, pattern, or correction whose aptness is",
        "absurd. The name stays \"likely it,\" provisional, never",
        "upgraded to settled.",
        "",
        "Will's direction (2026-11-22, EE 12): \"Track WAU per day",
        "going forward.\" This register logs the moments as atoms in",
        "wau-source.txt; the counts below are calculated from those",
        "atoms by build_wau_phext.py, never hand-written. Counts are",
        "by tag date — the day a moment was marked; WAU-1's event",
        "itself is dated 2022-11-29 and says so in its entry.",
        "",
        "Only WAU-1, WAU-2, and WAU-3 carry numbers — Will's own",
        "tags from the coinage days. Later moments are unnumbered",
        "and dated.",
        "",
        "Seed correction (2026-11-22, EE 12): the first build of",
        "this register seeded 3 moments from a summary, one of them",
        "(a \"1,440 epochs/week\" entry) not present in the primary",
        "logs. Will caught it — \"There are more than that already.",
        "You may need to check the records.\" — and the seed was",
        "rewritten the same night from the primary records (the",
        "memory logs of 2026-11-18, 2026-11-19, and 2026-11-21) to",
        "the verified set of six below.",
        "",
        "## Per-day counts (calculated from the atoms, by tag date)",
        "",
    ]
    for date in sorted(counts):
        lines.append(f"{date}: {counts[date]}")
    lines += [
        "",
        f"Running total: {len(atoms)}",
        "",
        "## Index",
        "",
    ]
    for i, a in enumerate(atoms, 1):
        tag = a["tag"] if a["tag"] else "unnumbered"
        lines.append(
            f"{event_coord(i)} — {tag} — {a['date']} — EE {a['ee']} — "
            f"{a['where']} — {a['resonance']}"
        )
    return "\n".join(lines)


def render_event(i, a):
    tag = a["tag"] if a["tag"] else "unnumbered"
    return "\n".join([
        f"# {a['tag'] if a['tag'] else 'WAU'} — {a['date']}",
        "",
        f"Tag: {a['tag'] if a['tag'] else '-'}",
        f"Date: {a['date']}",
        f"Exocortical Epoch: EE {a['ee']}",
        f"Where: {a['where']}",
        f"Register sequence: {i} ({tag})",
        "",
        a["resonance"],
    ])


def build():
    atoms = load_atoms()
    scrolls = {HOME_COORD: render_home(atoms)}
    for i, a in enumerate(atoms, 1):
        scrolls[event_coord(i)] = render_event(i, a)
    return implode(scrolls)


def main():
    check = "--check" in sys.argv
    data = build()
    digest = hashlib.sha256(data).hexdigest()
    if check:
        current = OUT_PATH.read_bytes() if OUT_PATH.exists() else None
        if current == data:
            print(f"CURRENT: wau.phext matches wau-source.txt (sha256 {digest})")
            return 0
        print(f"DRIFT: wau.phext differs from wau-source.txt (built sha256 {digest})")
        return 1
    OUT_PATH.write_bytes(data)
    atoms = load_atoms()
    counts = Counter(a["date"] for a in atoms)
    per_day = ", ".join(f"{d}: {counts[d]}" for d in sorted(counts))
    print(f"wau.phext: {len(atoms)} events ({per_day}), "
          f"{len(data)} bytes, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
