#!/usr/bin/env python3
"""Build pipelines.phext: the fleet video-pipeline register.

Created 2026-11-21 as stage 4 of the Phextron dashboard build (task
21.4.10/5.5.8/6.4.6). Until this register existed, video-pipeline state
lived only in build trees, goal records, and per-node queue directories,
and the Phextron Video Pipelines panel had no fleet source to read
(docs/RECON.md section 4 in wbic16/phextron). This register is that
source: one scroll per pipeline, written by the pipelines themselves.

Source of truth: ~/workspace/phext/pipelines-source.json — a list of
pipeline records {coordinate, name, kind, state, last_activity, source,
updated}. Edit the JSON, never the .phext; rebuild after every edit.
The writer path for a pipeline updating its own entry is
update_pipeline.py beside this builder (it edits the JSON, rebuilds,
and verifies --check CURRENT).

Regenerate:  python3 ~/workspace/phext/build_pipelines_phext.py
Check:       python3 ~/workspace/phext/build_pipelines_phext.py --check
             (rebuilds in memory; prints CURRENT / DRIFT, exit 0/1)
Output:      ~/workspace/phext/pipelines.phext (deterministic for a
             given source file). Conventions follow build_tasks_phext.py:
             the 9 phext delimiters, coordinates 1-indexed, implode
             walks sorted coordinates.

The Home scroll (1.1.1/1.1.1/1.1.1) is generated: it carries the
register's purpose, the writer path, rollups computed from the entries
(counts by kind, most recent activity), and an index of every pipeline.
Rollups are always builder-computed from the entries, never hand-written.
"""
import hashlib
import json
import os
import sys

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]  # library..scroll
DELIM_SET = set(LEVEL_BYTES)

SRC_PATH = os.path.expanduser("~/workspace/phext/pipelines-source.json")
OUT_PATH = os.path.expanduser("~/workspace/phext/pipelines.phext")
HOME_COORD = "1.1.1/1.1.1/1.1.1"
KINDS = ("film", "animation", "training", "other")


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


def render_pipeline(p):
    lines = [f"# {p['name']}", ""]
    lines.append(f"Coordinate: {p['coordinate']}")
    lines.append(f"Kind: {p['kind']}")
    lines.append(f"State: {p['state']}")
    lines.append(f"Last activity: {p['last_activity']}")
    lines.append(f"Source: {p['source']}")
    lines.append(f"Updated: {p['updated']}")
    lines.append("")
    return "\n".join(lines)


def render_home(pipelines):
    by_kind = {}
    for p in pipelines:
        by_kind[p["kind"]] = by_kind.get(p["kind"], 0) + 1
    newest = max((p["last_activity"] for p in pipelines), default="none")
    kind_line = ", ".join(f"{k} {by_kind[k]}" for k in KINDS if k in by_kind)
    lines = [
        "# pipelines.phext — the fleet video-pipeline register",
        "",
        "One scroll per video pipeline: its name, kind (film / animation /",
        "training / other), state summary, last activity, the source its",
        "truth lives in, and the timestamp of the entry's last update.",
        "Created 2026-11-21 (Phextron stage 4, task 21.4.10/5.5.8/6.4.6)",
        "so the Phextron Video Pipelines panel reads one live register",
        "instead of walking build trees.",
        "",
        "Writer path: a pipeline updates its own entry with",
        "update_pipeline.py beside the builder (it edits",
        "pipelines-source.json, rebuilds, and verifies --check CURRENT).",
        "Source of truth: pipelines-source.json; never hand-edit the .phext.",
        "",
        f"Pipelines recorded: {len(pipelines)}",
        f"By kind: {kind_line}",
        f"Most recent activity: {newest}",
        "",
        "Index (coordinate — name — kind — last activity):",
    ]
    for p in sorted(pipelines, key=lambda x: parse_coord(x["coordinate"])):
        lines.append(
            f"- {p['coordinate']} — {p['name']} — {p['kind']} — {p['last_activity']}"
        )
    lines.append("")
    return "\n".join(lines)


def build():
    with open(SRC_PATH) as f:
        pipelines = json.load(f)["pipelines"]
    coords = [p["coordinate"] for p in pipelines]
    assert len(coords) == len(set(coords)), "duplicate pipeline coordinates"
    assert HOME_COORD not in coords, "home coordinate is generated, not a pipeline"
    for p in pipelines:
        assert p["kind"] in KINDS, f"unknown kind {p['kind']} for {p['name']}"
        parse_coord(p["coordinate"])
    scrolls = {HOME_COORD: render_home(pipelines)}
    for p in pipelines:
        scrolls[p["coordinate"]] = render_pipeline(p)
    for coord, text in scrolls.items():
        bad = DELIM_SET & set(text.encode())
        assert not bad, f"raw delimiter bytes in scroll {coord}: {bad}"
    return implode(scrolls), pipelines


def main():
    check = "--check" in sys.argv
    blob, pipelines = build()
    digest = hashlib.sha256(blob).hexdigest()
    if check:
        if os.path.exists(OUT_PATH):
            with open(OUT_PATH, "rb") as f:
                current = hashlib.sha256(f.read()).hexdigest()
            if current == digest:
                print(f"CURRENT: pipelines.phext matches pipelines-source.json (sha256 {digest})")
                return 0
        print(f"DRIFT: pipelines.phext does not match pipelines-source.json (rebuilt sha256 {digest})")
        return 1
    with open(OUT_PATH, "wb") as f:
        f.write(blob)
    print(f"pipelines.phext: {len(pipelines)} pipelines + home, {len(blob)} bytes, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
