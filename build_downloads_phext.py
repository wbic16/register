#!/usr/bin/env python3
"""Build downloads.phext: the trust-on-first-use pin register.

Will's rule (2026-11-22): "we don't have to validate the remote end
beyond having an expected hash and source, if no hash is known, we
log the first occurrence in downloads.phext and track that in
exo-plan." Companion rule, same exchange: "just always audit the
inputs to a job" / "no unexpected inputs allowed" — a job's inputs
are declared in advance and the set is closed; an artifact that
arrives hash-less gets its first occurrence pinned here (hash +
source), and every later occurrence must match the pin.

Seeded 2026-11-22 at Will's direction ("seed it now with every
download you're aware of"): a sweep of MEMORY.md, the November daily
notes, the workspace registers and goal workspaces, and live node
state (the fleet NFS share on orchid-flow and the node-side Inkling
partials, hashed/statted on-node — multi-GB artifacts are never
streamed to this VM to be hashed).

Evidence grades (mandatory per entry):
  FULL        — sha256 + size + source all from primary evidence or
                computed live.
  PARTIAL     — some of hash/size/source missing; the entry names
                which.
  RECORD-ONLY — mentioned in records, no artifact locatable.

Source of truth: ~/workspace/phext/downloads-source.json — edit the
source, never the .phext; rebuild after every edit. Phext
serialization goes through the house implode state machine (same as
build_telemetry_phext.py / build_todo_phext.py), never hand-rolled.

Coordinate scheme (documented here, the builder is the record):
  1.1.1/1.1.1/1.1.1 — Home: Will's rule, the seeding note, counts by
    grade and status, and an index of every entry, newest first.
  1.1.1/1.1.2/1.1.<n> — one scroll per download. n is the entry's
    sequence number: entries sort by (first_seen, name), n =
    position in that order, 1-based. Caveat (stated honestly, the
    telemetry scheme's assumption does not hold here): a FUTURE
    first occurrence backdated before existing entries would
    renumber later scrolls on rebuild. The source JSON is the
    durable record; coordinates are this build's index.

Regenerate:  python3 ~/workspace/phext/build_downloads_phext.py
Check:       python3 ~/workspace/phext/build_downloads_phext.py --check
             (prints CURRENT when the built phext matches the one on
             disk, STALE when it does not)
Output:      ~/workspace/phext/downloads.phext (deterministic for a
             given source). Published copy lives in wbic16/exo-plan,
             alongside todo.phext / telemetry.phext / tasks.phext.
"""
import hashlib
import json
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE_PATH = HERE / "downloads-source.json"
OUT_PATH = HERE / "downloads.phext"
HOME_COORD = "1.1.1/1.1.1/1.1.1"
ENTRY_COORD_PREFIX = (1, 1, 1, 1, 1, 2, 1, 1)  # + sequence on the scroll axis

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]  # library..scroll

REQUIRED_KEYS = {
    "name", "source", "sha256", "size_bytes", "first_seen", "first_ee",
    "status", "grade", "evidence",
}
GRADES = ("FULL", "PARTIAL", "RECORD-ONLY")
STATUSES = ("active", "partial", "removed", "exiled")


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
    build_telemetry_phext.py."""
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


def load_source():
    meta = json.loads(SOURCE_PATH.read_text())
    entries = meta["downloads"]
    for e in entries:
        missing = REQUIRED_KEYS - e.keys()
        assert not missing, f"entry {e.get('name', '?')} missing keys: {missing}"
        assert e["grade"] in GRADES, f"bad grade in {e['name']}: {e['grade']}"
        assert e["status"] in STATUSES, f"bad status in {e['name']}: {e['status']}"
        if e["sha256"] is not None:
            assert len(e["sha256"]) == 64 and all(
                ch in "0123456789abcdef" for ch in e["sha256"]
            ), f"bad sha256 in {e['name']}"
    entries.sort(key=lambda e: (e["first_seen"], e["name"].lower()))
    return meta, entries


def entry_coord(seq):
    return fmt(ENTRY_COORD_PREFIX + (seq,))


def fmt_size(n):
    if n is None:
        return "not recorded"
    return f"{n:,} B"


def render_entry(seq, e):
    lines = [
        f"# {e['name']}",
        "",
        f"Source: {e['source']}",
        f"SHA-256: {e['sha256'] or 'not pinned'}",
        f"Size: {fmt_size(e['size_bytes'])}",
        f"First occurrence: {e['first_seen']}"
        + (f" (EE {e['first_ee']})" if e.get("first_ee") is not None else ""),
        f"Status: {e['status']}",
        f"Evidence grade: {e['grade']}",
    ]
    if e.get("sha256_note"):
        lines.append(f"Hash note: {e['sha256_note']}")
    if e.get("size_note"):
        lines.append(f"Size note: {e['size_note']}")
    lines += ["", f"Evidence: {e['evidence']}"]
    return "\n".join(lines)


def render_home(meta, entries):
    by_grade = Counter(e["grade"] for e in entries)
    by_status = Counter(e["status"] for e in entries)
    lines = [
        "# downloads.phext — the pin register",
        "",
        "Will's rule (2026-11-22): \"we don't have to validate the",
        "remote end beyond having an expected hash and source, if no",
        "hash is known, we log the first occurrence in downloads.phext",
        "and track that in exo-plan.\" Companion rule, same exchange:",
        "\"just always audit the inputs to a job\" — \"no unexpected",
        "inputs allowed.\" A job's inputs are declared in advance and",
        "the set is closed; an artifact that arrives hash-less gets",
        "its first occurrence pinned here (hash + source), and every",
        "later occurrence must match the pin. A mismatch is an",
        "unexpected input — a defect that stops the job.",
        "",
        f"Seeded: {meta['seeded']}",
        "",
        "Evidence grades (one per entry, mandatory):",
        "- FULL — sha256 + size + source all from primary evidence or",
        "  computed live.",
        "- PARTIAL — some of hash/size/source missing; the entry names",
        "  which.",
        "- RECORD-ONLY — mentioned in records, no artifact locatable.",
        "",
        f"Entries: {len(entries)}",
        "By grade: " + ", ".join(f"{g} {by_grade.get(g, 0)}" for g in GRADES),
        "By status: " + ", ".join(
            f"{s} {by_status[s]}" for s in STATUSES if by_status.get(s)
        ),
        "",
        "Coordinate scheme: this Home scroll at 1.1.1/1.1.1/1.1.1; one",
        "scroll per download at 1.1.1/1.1.2/1.1.<n>, n the entry's",
        "sequence number in (first-occurrence date, name) order. The",
        "builder (~/workspace/phext/build_downloads_phext.py)",
        "documents the scheme and its renumbering caveat in full; the",
        "source of truth is ~/workspace/phext/downloads-source.json.",
        "",
        "## Index (newest first)",
        "",
    ]
    for seq in range(len(entries), 0, -1):
        e = entries[seq - 1]
        sha = (e["sha256"][:12] + "…") if e["sha256"] else "unpinned"
        lines.append(
            f"{entry_coord(seq)} — {e['first_seen']} — {e['name']} — "
            f"{fmt_size(e['size_bytes'])} — sha256 {sha} — "
            f"{e['status']} — {e['grade']}"
        )
    return "\n".join(lines)


def build():
    meta, entries = load_source()
    scrolls = {HOME_COORD: render_home(meta, entries)}
    for seq, e in enumerate(entries, start=1):
        scrolls[entry_coord(seq)] = render_entry(seq, e)
    return implode(scrolls), len(entries)


def main():
    check = "--check" in sys.argv
    data, n = build()
    digest = hashlib.sha256(data).hexdigest()
    if check:
        current = OUT_PATH.read_bytes() if OUT_PATH.exists() else None
        if current == data:
            print(f"CURRENT: downloads.phext matches downloads-source.json (sha256 {digest})")
            return 0
        print(f"STALE: downloads.phext differs from downloads-source.json (built sha256 {digest})")
        return 1
    with tempfile.NamedTemporaryFile("wb", dir=str(HERE), delete=False) as tf:
        tf.write(data)
        tmp = tf.name
    os.replace(tmp, OUT_PATH)
    print(f"downloads.phext: {n} entries + home, {len(data)} bytes, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
