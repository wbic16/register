#!/usr/bin/env python3
"""Build ledger.phext: the meta-dispatch ledger.

Will's directive (2026-11-24 01:16 CST): dispatch leaves the Muse
substrate. Ranch nodes wake round-robin once a minute and pick up the
next pending task from a shared ledger.phext; items move from the
ledger into a ranch-managed queue; qexo manages all of it. Emise's
side: she edits her copy of ledger.phext via SQ and qexo dispatches
from there. Nodes annotate the ledger with completion attestations;
qexo syncs the ledger across the cluster in real time — each node
hosts a shard of the whole, Emise holds the entire copy.

This builder produces the SKETCH (Will, 2026-11-24 01:19 CST: "sketch
out ledger.phext now — also scan for pending work and migrate it
over"): the schema/protocol scrolls, the shard map, and the migrated
pending-work queue. qexo's implementation (in flight) builds against
this sketch; where the implementation settles a sketch-level choice,
the source below is updated and rebuilt — the .phext is never
hand-edited.

Source of truth: ~/workspace/phext/ledger-source.json — a list of
scroll records {coordinate, title, body}. Edit the JSON, rebuild.
Regenerate:  python3 ~/workspace/phext/build_ledger_phext.py
Check:       python3 ~/workspace/phext/build_ledger_phext.py --check
Conventions follow build_tasks_phext.py: the 9 phext delimiters,
coordinates 1-indexed, implode walks sorted coordinates. The Home
scroll (1.1.1/1.1.1/1.1.1) is generated: charter + index.
"""
import hashlib
import json
import os
import sys

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]  # library..scroll
DELIM_SET = set(LEVEL_BYTES)

SRC_PATH = os.path.expanduser("~/workspace/phext/ledger-source.json")
OUT_PATH = os.path.expanduser("~/workspace/phext/ledger.phext")
HOME_COORD = "1.1.1/1.1.1/1.1.1"


def parse_coord(s):
    parts = s.replace("/", ".").split(".")
    assert len(parts) == 9, f"coordinate must have 9 components: {s}"
    vals = tuple(int(p) for p in parts)
    assert all(v >= 1 for v in vals), f"no coordinate component below 1: {s}"
    return vals


def implode(scrolls):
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


def render_scroll(s):
    return f"# {s['title']}\n\n{s['body']}\n"


def render_home(scrolls):
    lines = [
        "# ledger.phext — the meta-dispatch ledger",
        "",
        "Will's directive (2026-11-24 01:16 CST): dispatch does not use",
        "the Muse substrate for scheduling or pickup. Ranch nodes wake",
        "round-robin once a minute and pick up the next pending task",
        "from this ledger; items move from here into a ranch-managed",
        "queue; qexo manages all of it. Emise edits this, her entire",
        "copy, via SQ — qexo dispatches from there. Nodes annotate task",
        "scrolls with completion attestations; qexo syncs this ledger",
        "across the cluster in real time, each node hosting a shard of",
        "the whole, Emise holding the entire copy.",
        "",
        "Regions: Library 1 = schema & protocol. Volume 2 (2.1.1/...) =",
        "the dispatch queue (pending work). Volume 3 (3.1.1/...) = the",
        "waiting-on-Will register (decisions, not dispatch).",
        "",
        f"Scrolls recorded: {len(scrolls)}",
        "",
        "Index (coordinate — title):",
    ]
    for s in sorted(scrolls, key=lambda x: parse_coord(x["coordinate"])):
        lines.append(f"- {s['coordinate']} — {s['title']}")
    lines.append("")
    return "\n".join(lines)


def build():
    with open(SRC_PATH) as f:
        scrolls = json.load(f)["scrolls"]
    coords = [s["coordinate"] for s in scrolls]
    assert len(coords) == len(set(coords)), "duplicate scroll coordinates"
    assert HOME_COORD not in coords, "home coordinate is generated"
    all_scrolls = {HOME_COORD: render_home(scrolls)}
    for s in scrolls:
        all_scrolls[s["coordinate"]] = render_scroll(s)
    for coord, text in all_scrolls.items():
        bad = DELIM_SET & set(text.encode())
        assert not bad, f"raw delimiter bytes in scroll {coord}: {bad}"
    return implode(all_scrolls), scrolls


def main():
    check = "--check" in sys.argv
    blob, scrolls = build()
    digest = hashlib.sha256(blob).hexdigest()
    if check:
        if os.path.exists(OUT_PATH):
            with open(OUT_PATH, "rb") as f:
                current = hashlib.sha256(f.read()).hexdigest()
            if current == digest:
                print(f"CURRENT: ledger.phext matches ledger-source.json (sha256 {digest})")
                return 0
        print(f"DRIFT: ledger.phext does not match ledger-source.json (rebuilt sha256 {digest})")
        return 1
    with open(OUT_PATH, "wb") as f:
        f.write(blob)
    print(f"ledger.phext: {len(scrolls)} scrolls + home, {len(blob)} bytes, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
