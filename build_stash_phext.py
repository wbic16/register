#!/usr/bin/env python3
"""Build stash.phext: the census of everywhere Will has stashed data.

Will's directive (2026-11-21, task 25.7.9/8.7.10/7.7.10): "make sure
phextron has visibility into everywhere I've stashed data." This
register is the machine-readable answer: one scroll per stash, so the
Phextron Data panel can read the estate's storage map live.

Source of truth: ~/workspace/phext/stash-source.json — a list of stash
records {name, kind, host, path, size_bytes, size_note, counted, items,
freshness, read_method, coverage, notes}. Edit the JSON, never the
.phext; rebuild after every edit. Census method: read-only probes
(df, du, listings, SQ toc, GitHub GraphQL diskUsage), 2026-11-21.

Regenerate:  python3 ~/workspace/phext/build_stash_phext.py
Check:       python3 ~/workspace/phext/build_stash_phext.py --check
             (rebuilds to a temp file; prints CURRENT / DRIFT, exit 0/1)
Output:      ~/workspace/phext/stash.phext (deterministic for a given
             source file). Conventions follow build_tasks_phext.py:
             the 9 phext delimiters, coordinates 1-indexed, implode
             walks sorted coordinates.

The Home scroll (1.1.1/1.1.1/1.1.1) is generated: it carries the
directive and totals COMPUTED from the entries by this builder —
never hand-written rollups. Stash scrolls sit at 1.1.1/1.1.1/1.1.N
in source order. Entries marked counted=false are detail scrolls
(inside a counted parent) or unmeasured gaps; they never add to the
total twice.
"""
import hashlib
import json
import os
import sys

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]  # library..scroll
DELIM_SET = set(LEVEL_BYTES)

SRC_PATH = os.path.expanduser("~/workspace/phext/stash-source.json")
OUT_PATH = os.path.expanduser("~/workspace/phext/stash.phext")
HOME_COORD = "1.1.1/1.1.1/1.1.1"


def parse_coord(s):
    parts = s.replace("/", ".").split(".")
    assert len(parts) == 9, f"coordinate must have 9 components: {s}"
    vals = tuple(int(p) for p in parts)
    assert all(v >= 1 for v in vals), f"no coordinate component below 1: {s}"
    return vals


def implode(scrolls):
    """scrolls: dict coord-string -> text. Same state machine as
    build_tasks_phext.py / build_skills_phext.py."""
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


def human(n):
    if n is None:
        return "unmeasured"
    for unit, div in (("TB", 10**12), ("GB", 10**9), ("MB", 10**6), ("KB", 10**3)):
        if n >= div:
            return f"{n / div:.2f} {unit}"
    return f"{n} B"


def coord_for(i):
    return f"1.1.1/1.1.1/1.1.{i + 2}"


def render_stash(s, coord):
    lines = [f"# {s['name']}", ""]
    lines.append(f"Coordinate: {coord}")
    lines.append(f"Kind: {s['kind']}")
    lines.append(f"Host: {s['host']}")
    lines.append(f"Path: {s['path']}")
    if s["size_bytes"] is None:
        size = "unmeasured"
    else:
        size = f"{s['size_bytes']} bytes ({human(s['size_bytes'])})"
    if s.get("size_note"):
        size += f" — {s['size_note']}"
    lines.append(f"Size: {size}")
    lines.append(f"Counted in estate total: {'yes' if s['counted'] else 'no'}")
    if s.get("items"):
        lines.append(f"Items: {s['items']}")
    lines.append(f"Freshness: {s['freshness']}")
    lines.append(f"Read method: {s['read_method']}")
    lines.append(f"Coverage: {s['coverage']}")
    if s.get("notes"):
        lines.append("")
        lines.append(s["notes"])
    lines.append("")
    return "\n".join(lines)


def render_home(doc, stashes):
    counted = [s for s in stashes if s["counted"] and s["size_bytes"] is not None]
    total = sum(s["size_bytes"] for s in counted)
    unmeasured = [s for s in stashes if s["size_bytes"] is None]
    kinds = {}
    for s in stashes:
        k = kinds.setdefault(s["kind"], {"n": 0, "bytes": 0})
        k["n"] += 1
        if s["counted"] and s["size_bytes"] is not None:
            k["bytes"] += s["size_bytes"]
    lines = [
        "# stash.phext — the stash census",
        "",
        "Will's directive (2026-11-21): \"make sure phextron has",
        "visibility into everywhere I've stashed data.\"",
        "",
        "One scroll per stash: every place data lives across the ranch,",
        "awsbox, this VM, GitHub, the Neon box, and the cloud — with its",
        "size, freshness, and the method Phextron reads it by. Census",
        "method: read-only probes (df, du, listings, SQ toc, GitHub",
        "GraphQL diskUsage) on 2026-11-21. Source of truth:",
        "stash-source.json beside this builder (build_stash_phext.py);",
        "never hand-edit the .phext. Totals below are computed from the",
        "entries by the builder, never hand-written.",
        "",
        f"Census date: {doc['census_date']}",
        f"Task: {doc['task_coordinate']} (parent program: the Phextron dashboards, 21.4.10/5.5.8/6.4.6)",
        f"Stashes recorded: {len(stashes)}",
        f"Total measured (counted entries only): {total} bytes ({human(total)})",
        f"Unmeasured stashes (gaps, named honestly): {len(unmeasured)}",
        "",
        "By kind (count — counted bytes):",
    ]
    for kind in sorted(kinds):
        k = kinds[kind]
        lines.append(f"- {kind}: {k['n']} — {human(k['bytes'])}")
    lines.append("")
    lines.append("Unmeasured stashes:")
    for s in unmeasured:
        lines.append(f"- {s['name']} ({s['host']}) — {s['size_note']}")
    lines.append("")
    lines.append("Index (coordinate — name — kind — host — size):")
    for i, s in enumerate(stashes):
        lines.append(f"- {coord_for(i)} — {s['name']} — {s['kind']} — {s['host']} — {human(s['size_bytes'])}")
    lines.append("")
    return "\n".join(lines)


def build():
    with open(SRC_PATH) as f:
        doc = json.load(f)
    stashes = doc["stashes"]
    names = [s["name"] for s in stashes]
    assert len(names) == len(set(names)), "duplicate stash names"
    scrolls = {HOME_COORD: render_home(doc, stashes)}
    for i, s in enumerate(stashes):
        scrolls[coord_for(i)] = render_stash(s, coord_for(i))
    for coord, text in scrolls.items():
        bad = DELIM_SET & set(text.encode())
        assert not bad, f"raw delimiter bytes in scroll {coord}: {bad}"
    return implode(scrolls), stashes


def main():
    check = "--check" in sys.argv
    blob, stashes = build()
    digest = hashlib.sha256(blob).hexdigest()
    if check:
        if os.path.exists(OUT_PATH):
            with open(OUT_PATH, "rb") as f:
                current = hashlib.sha256(f.read()).hexdigest()
            if current == digest:
                print(f"CURRENT: stash.phext matches stash-source.json (sha256 {digest})")
                return 0
        print(f"DRIFT: stash.phext does not match stash-source.json (rebuilt sha256 {digest})")
        return 1
    with open(OUT_PATH, "wb") as f:
        f.write(blob)
    print(f"stash.phext: {len(stashes)} stashes + home, {len(blob)} bytes, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
