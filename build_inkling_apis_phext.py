#!/usr/bin/env python3
"""Build inkling-apis.phext: the Inkling fleet deployment register.

Will's directive (2026-11-22, task 20.7.10/10.7.12/7.8.8): "give me a
page with all of the inkling apis, bake that into Phextron." The
Phextron Inkling APIs panel reads this register: one scroll per grid
node carrying the node's Inkling deployment state (serving /
installing / held / blocked), its quant, install progress, and — for
a node that has finished — the Exocortical Epoch its completion
landed in. The roster itself (names, RAM, tailnet addresses) is NOT
copied here: the panel reads it from wiring.phext, the roster of
record, and merges by node initials.

Source of truth: ~/workspace/phext/inkling-apis-source.json — edit
the JSON, never the .phext; rebuild after every edit. The source is
refreshed from the deployment records of task 35.10.9/13.9.17/8.9.12
(the status sweeps and rollout log in ~/workspace/inkling-deploy/).

Regenerate:  python3 ~/workspace/phext/build_inkling_apis_phext.py
Check:       python3 ~/workspace/phext/build_inkling_apis_phext.py --check
             (rebuilds to a temp file; prints CURRENT / DRIFT, exit 0/1)
Output:      ~/workspace/phext/inkling-apis.phext (deterministic for a
             given source file). Conventions follow
             build_stash_phext.py: the 9 phext delimiters, coordinates
             1-indexed, implode walks sorted coordinates.

The Home scroll (1.1.1/1.1.1/1.1.1) is generated: it carries the
directive, the as-of stamp of the evidence, its provenance, and
counts COMPUTED from the entries by this builder — never hand-written
rollups. Node scrolls sit at 1.1.1/1.1.1/1.1.N in roster order.
Percents are computed from bytes/target by the builder; a completion
EE is computed from its unix timestamp (EE 1 = 1795327200, epochs of
420 s, EE 0 before the anchor) — computed, never stored in the source.
"""
import hashlib
import json
import os
import sys

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]  # library..scroll
DELIM_SET = set(LEVEL_BYTES)

SRC_PATH = os.path.expanduser("~/workspace/phext/inkling-apis-source.json")
OUT_PATH = os.path.expanduser("~/workspace/phext/inkling-apis.phext")
HOME_COORD = "1.1.1/1.1.1/1.1.1"

EE_ANCHOR_UNIX = 1795327200
EE_LENGTH_SECONDS = 420

# Roster order (wiring.phext rows 1-6). The panel reads the roster
# itself from wiring.phext; this order only fixes scroll placement.
ROSTER = [
    "NK", "AH", "LP", "EP",
    "OF", "HV", "DW", "BW",
    "PV", "TF", "LO", "FF",
    "AC", "VG", "WL", "RM",
    "AM", "JK", "GW", "QH",
    "YM", "KO", "MB", "SC",
]
NAMES = {
    "NK": "ni-knight", "AH": "ashfall-haven", "LP": "logos-prime",
    "EP": "elven-path", "OF": "orchid-flow", "HV": "halycon-vector",
    "DW": "delta-wood", "BW": "best-willow", "PV": "plain-view",
    "TF": "trust-fall", "LO": "lighthouse-omen", "FF": "free-fall",
    "AC": "aletheia-core", "VG": "victory-galleon", "WL": "west-lincoln",
    "RM": "rock-mountain", "AM": "aurora-continuum", "JK": "jacked-kite",
    "GW": "great-white", "QH": "quacked-hill", "YM": "yeet-max",
    "KO": "kaleidoscope-one", "MB": "moon-beam", "SC": "scroll-central",
}
STATES = ("serving", "installing", "held", "blocked")


def ee_of(unix_ts):
    """The Exocortical Epoch of a unix timestamp: EE 0 before the
    anchor, else floor((t - anchor)/420) + 1. Computed, never stored."""
    if unix_ts < EE_ANCHOR_UNIX:
        return 0
    return (unix_ts - EE_ANCHOR_UNIX) // EE_LENGTH_SECONDS + 1


def parse_coord(s):
    parts = s.replace("/", ".").split(".")
    assert len(parts) == 9, f"coordinate must have 9 components: {s}"
    vals = tuple(int(p) for p in parts)
    assert all(v >= 1 for v in vals), f"no coordinate component below 1: {s}"
    return vals


def implode(scrolls):
    """scrolls: dict coord-string -> text. Same state machine as
    build_stash_phext.py / build_tasks_phext.py."""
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


def coord_for(i):
    return f"1.1.1/1.1.1/1.1.{i + 2}"


def percent(node, targets):
    if node.get("bytes") is None or not node.get("quant"):
        return None
    return round(100.0 * node["bytes"] / targets[node["quant"]], 1)


def render_node(node, coord, targets):
    ini = node["initials"]
    lines = [f"# Inkling API - {NAMES[ini]} ({ini})", ""]
    lines.append(f"Coordinate: {coord}")
    lines.append(f"Initials: {ini}")
    lines.append(f"Node: {NAMES[ini]}")
    lines.append(f"State: {node['state']}")
    if node.get("quant"):
        lines.append(f"Quant: {node['quant']}")
    if node.get("bytes") is not None and node.get("quant"):
        lines.append(f"Bytes: {node['bytes']}")
        lines.append(f"Target bytes: {targets[node['quant']]}")
        lines.append(f"Percent: {percent(node, targets):.1f}")
    if node.get("completed_unix") is not None:
        lines.append(f"Completed (unix): {node['completed_unix']}")
        lines.append(f"EE: {ee_of(node['completed_unix'])}")
    lines.append(f"Detail: {node['detail']}")
    for svc in node.get("services", []):
        lines.append(f"Service: {svc['name']} ({svc['kind']})")
        lines.append(f"Service port: {svc['port']}")
        lines.append(f"Service endpoint: {svc['endpoint']}")
        if svc.get("models"):
            lines.append(f"Service models: {svc['models']}")
        if svc.get("state"):
            lines.append(f"Service state: {svc['state']}")
        lines.append(f"Service engine: {svc['engine']}")
        lines.append(f"Service status: {svc['status']}")
        if svc.get("license_gate"):
            lines.append(f"Service license gate: {svc['license_gate']}")
    lines.append("")
    return "\n".join(lines)


def render_home(doc, nodes):
    counts = {s: 0 for s in STATES}
    for n in nodes:
        counts[n["state"]] += 1
    lines = [
        "# inkling-apis.phext - the Inkling fleet deployment register",
        "",
        "Will's directive (2026-11-22): \"give me a page with all of",
        "the inkling apis, bake that into Phextron.\" One scroll per",
        "grid node: the node's Inkling-2-Mini deployment state, quant,",
        "install progress, and the Exocortical Epoch of its completion",
        "where it has finished. The roster (names, RAM, tailnet",
        "addresses) is not copied here - the Phextron Inkling APIs",
        "panel reads it from wiring.phext and merges by initials.",
        "Source of truth: inkling-apis-source.json beside this builder",
        "(build_inkling_apis_phext.py); never hand-edit the .phext.",
        "Counts below are computed from the entries by the builder,",
        "never hand-written. A status is never fresher than this",
        "register's as-of stamp.",
        "",
        f"As of: {doc['as_of_local']}",
        f"As of (unix): {doc['as_of_unix']}",
        f"Task: {doc['task_coordinate']} (deployment: task 35.10.9/13.9.17/8.9.12)",
        f"Fleet port: {doc['port']} (llama-server, OpenAI-compatible API)",
        f"Nodes recorded: {len(nodes)}",
        f"Serving: {counts['serving']} - Installing: {counts['installing']} - Held: {counts['held']} - Blocked: {counts['blocked']}",
        "",
        f"Provenance: {doc['provenance']}",
        "",
        "Client caveat: the ranch HTTP proxy intercepts tailnet-IP",
        "requests - bypass it for these endpoints (curl --noproxy '*').",
        "",
        "Index (coordinate - initials - node - state):",
    ]
    by_ini = {n["initials"]: n for n in nodes}
    for i, ini in enumerate(ROSTER):
        lines.append(f"- {coord_for(i)} - {ini} - {NAMES[ini]} - {by_ini[ini]['state']}")
    lines.append("")
    return "\n".join(lines)


def build():
    with open(SRC_PATH) as f:
        doc = json.load(f)
    nodes = doc["nodes"]
    inis = [n["initials"] for n in nodes]
    assert sorted(inis) == sorted(ROSTER), (
        f"source initials != roster: missing {set(ROSTER) - set(inis)}, extra {set(inis) - set(ROSTER)}"
    )
    for n in nodes:
        assert n["state"] in STATES, f"bad state for {n['initials']}: {n['state']}"
        if n["state"] == "serving":
            assert n.get("completed_unix"), f"serving node {n['initials']} needs completed_unix"
    by_ini = {n["initials"]: n for n in nodes}
    scrolls = {HOME_COORD: render_home(doc, nodes)}
    for i, ini in enumerate(ROSTER):
        scrolls[coord_for(i)] = render_node(by_ini[ini], coord_for(i), doc["targets"])
    for coord, text in scrolls.items():
        bad = DELIM_SET & set(text.encode())
        assert not bad, f"raw delimiter bytes in scroll {coord}: {bad}"
    return implode(scrolls), nodes


def main():
    check = "--check" in sys.argv
    blob, nodes = build()
    digest = hashlib.sha256(blob).hexdigest()
    if check:
        if os.path.exists(OUT_PATH):
            with open(OUT_PATH, "rb") as f:
                current = hashlib.sha256(f.read()).hexdigest()
            if current == digest:
                print(f"CURRENT: inkling-apis.phext matches inkling-apis-source.json (sha256 {digest})")
                return 0
        print(f"DRIFT: inkling-apis.phext does not match inkling-apis-source.json (rebuilt sha256 {digest})")
        return 1
    with open(OUT_PATH, "wb") as f:
        f.write(blob)
    print(f"inkling-apis.phext: {len(nodes)} nodes + home, {len(blob)} bytes, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
