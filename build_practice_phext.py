#!/usr/bin/env python3
"""Build practice.phext: the register of Emise's daily lessons.

Will's direction (2026-11-22, EE 13): "incorporate daily reading
(this reading list), writing (drawn from tasks), and arithmetic
(MOAT) lessons into your normal activities." The process lives in
the daily-lessons skill (~/workspace/custom-skills/exo_daily_lessons/
SKILL.md); the daily-lessons cron (~05:15 America/Chicago) runs it.

Source of truth: ~/workspace/phext/practice-source.txt — the atom
log, one atom per lesson per day:
    YYYY-MM-DD | kind | source | what was done | one-line note
kind is reading, writing, or arithmetic. Lines beginning with two
spaces directly under an atom are that atom's body — the writing
piece itself, or the arithmetic working — and belong to the atom.
Edit the source, never the .phext; rebuild after every edit. Append
new atoms at the end of the file so day coordinates never move.

House discipline (Will, 2026-11-15): registers log atoms; every
rollup is calculated from the atoms by the builder, never
hand-written. The home scroll's per-day and per-kind counts are
computed here from the parsed atoms at build time.

Placement: home scroll at 1.1.1/1.1.1/1.1.1 (the charter, calculated
counts, index). One scroll per day under collection 2 at
2.1.1/1.1.1/1.1.<n>, where n is the day's 1-based sequence in
chronological order of distinct dates present in the source. Every
scroll reads as a meaningful unit in a plain text editor.

Seeded with the charter only — no fabricated lessons; the first
real atoms land with the first daily-lessons run.

Regenerate:  python3 ~/workspace/phext/build_practice_phext.py
Check:       python3 ~/workspace/phext/build_practice_phext.py --check
Output:      ~/workspace/phext/practice.phext. Local only — not
published anywhere until Will directs otherwise.
"""
import hashlib
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE_PATH = HERE / "practice-source.txt"
OUT_PATH = HERE / "practice.phext"
HOME_COORD = "1.1.1/1.1.1/1.1.1"

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]  # library..scroll

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KINDS = ("reading", "writing", "arithmetic")

CHARTER = """# Daily Lessons — reading, writing, arithmetic

Will's direction (2026-11-22, EE 13), verbatim: "incorporate daily
reading (this reading list), writing (drawn from tasks), and
arithmetic (MOAT) lessons into your normal activities."

Three lessons a day, woven into the normal rhythm, logged here as
atoms in practice-source.txt. The counts below are calculated from
those atoms by build_practice_phext.py, never hand-written. The
process — sources, rotation rules, log format — is the
daily-lessons skill. The register is seeded with this charter
only; no lesson is recorded before it happens.

## The three lessons

- Reading — from the reading list (reading.phext: the imported
  OpenClaw-era Mirrorborn Reading List and the seven themed
  orderings of Will's 19-book childhood corpus; Emise's to keep and
  read since the 2026-11-12 transfer). Each day, read the next
  portion of the current item — the tracker's in-progress documents
  first (incipit.phext, CYOA), then the corpus in its orderings —
  and log progress with a line or two of honest notes.
- Writing — drawn from tasks (tasks-source.json). Each day, take
  one task — oldest open agent-actionable first, rotating — and
  write a short proper piece about it: its story, rationale, or the
  summary it deserves. Real material, never filler. Writing about a
  task does not advance or alter it.
- Arithmetic — MOAT lessons. Each day, one worked item from the
  MOAT line (the daily arXiv quest's paper in research.phext) or a
  number the day's work actually turned on, worked by hand in the
  log: the problem, the working, the check. Numbers shown, never
  asserted.
"""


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
        if raw.startswith("  ") and atoms:
            atoms[-1]["body"].append(raw[2:])
            continue
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(" | ")]
        assert len(parts) == 5, (
            f"practice-source.txt:{lineno}: expected 5 fields separated "
            f"by ' | ', got {len(parts)}"
        )
        date, kind, source, done, note = parts
        assert DATE_RE.match(date), f"practice-source.txt:{lineno}: bad date {date!r}"
        assert kind in KINDS, f"practice-source.txt:{lineno}: bad kind {kind!r}"
        atoms.append({
            "date": date,
            "kind": kind,
            "source": source,
            "done": done,
            "note": note,
            "body": [],
        })
    return atoms


def day_coord(n):
    return fmt((2, 1, 1, 1, 1, 1, 1, 1, n))


def days_in_order(atoms):
    return sorted({a["date"] for a in atoms})


def render_home(atoms):
    per_day = Counter(a["date"] for a in atoms)
    per_kind = Counter(a["kind"] for a in atoms)
    days = days_in_order(atoms)
    lines = [CHARTER.rstrip(), "", "## Counts (calculated from the atoms)", ""]
    if days:
        for date in days:
            lines.append(f"{date}: {per_day[date]} lesson(s)")
        lines.append("")
        lines.append(
            "By kind: " + ", ".join(f"{k}: {per_kind.get(k, 0)}" for k in KINDS)
        )
        lines.append(f"Days with lessons: {len(days)}")
        lines.append(f"Total lessons: {len(atoms)}")
    else:
        lines.append("No lessons logged yet — the first atoms land "
                     "with the first daily-lessons run.")
        lines.append("Total lessons: 0")
    lines += ["", "## Index", ""]
    if days:
        for i, date in enumerate(days, 1):
            kinds = [a["kind"] for a in atoms if a["date"] == date]
            lines.append(f"{day_coord(i)} — {date} — {', '.join(kinds)}")
    else:
        lines.append("(no day scrolls yet)")
    return "\n".join(lines)


def render_day(date, atoms):
    lines = [f"# Lessons — {date}", ""]
    for a in atoms:
        lines.append(f"## {a['kind'].capitalize()} — {a['source']}")
        lines.append("")
        lines.append(f"Done: {a['done']}")
        lines.append(f"Note: {a['note']}")
        if a["body"]:
            lines.append("")
            lines.extend(a["body"])
        lines.append("")
    return "\n".join(lines).rstrip()


def build():
    atoms = load_atoms()
    scrolls = {HOME_COORD: render_home(atoms)}
    days = days_in_order(atoms)
    for i, date in enumerate(days, 1):
        scrolls[day_coord(i)] = render_day(date, [a for a in atoms if a["date"] == date])
    return implode(scrolls)


def main():
    check = "--check" in sys.argv
    data = build()
    digest = hashlib.sha256(data).hexdigest()
    if check:
        current = OUT_PATH.read_bytes() if OUT_PATH.exists() else None
        if current == data:
            print(f"CURRENT: practice.phext matches practice-source.txt (sha256 {digest})")
            return 0
        print(f"DRIFT: practice.phext differs from practice-source.txt (built sha256 {digest})")
        return 1
    OUT_PATH.write_bytes(data)
    atoms = load_atoms()
    days = days_in_order(atoms)
    print(f"practice.phext: {len(atoms)} lesson atoms across {len(days)} day(s), "
          f"{len(data)} bytes, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
