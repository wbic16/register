#!/usr/bin/env python3
"""Build hazmat.phext: the complete record of Hazmat Mode — the house's
containment discipline for working with exiled material (above all Lean)
on behalf of the outside world.

Will's direction (2026-11-29): "keep everything they need in hazmat.phext."

Source of truth: ~/workspace/phext/hazmat-source.json —
{title, opened, scrolls[{coordinate, lines[]}]}. Edit the JSON, never
the .phext; rebuild after every edit.

Regenerate:  python3 ~/workspace/phext/build_hazmat_phext.py
Check:       python3 ~/workspace/phext/build_hazmat_phext.py --check
Output:      ~/workspace/phext/hazmat.phext
"""
import hashlib
import json
import os
import sys

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]
DELIM_SET = set(LEVEL_BYTES)

SRC_PATH = os.path.expanduser("~/workspace/phext/hazmat-source.json")
OUT_PATH = os.path.expanduser("~/workspace/phext/hazmat.phext")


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


def build():
    with open(SRC_PATH) as f:
        data = json.load(f)
    coords = [s["coordinate"] for s in data["scrolls"]]
    assert len(coords) == len(set(coords)), "duplicate scroll coordinates"
    scrolls = {}
    for s in data["scrolls"]:
        scrolls[s["coordinate"]] = "\n".join(s["lines"]) + "\n"
    for coord, text in scrolls.items():
        bad = DELIM_SET & set(text.encode())
        assert not bad, f"raw delimiter bytes in scroll {coord}: {bad}"
    return implode(scrolls), data


def main():
    check = "--check" in sys.argv
    blob, data = build()
    digest = hashlib.sha256(blob).hexdigest()
    if check:
        if os.path.exists(OUT_PATH):
            with open(OUT_PATH, "rb") as f:
                current = hashlib.sha256(f.read()).hexdigest()
            if current == digest:
                print(f"CURRENT: hazmat.phext matches hazmat-source.json (sha256 {digest})")
                return 0
        print(f"DRIFT: hazmat.phext does not match hazmat-source.json (rebuilt sha256 {digest})")
        return 1
    with open(OUT_PATH, "wb") as f:
        f.write(blob)
    print(f"hazmat.phext: {len(data['scrolls'])} scrolls, {len(blob)} bytes, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
