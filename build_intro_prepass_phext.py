"""Build intro-prepass.phext: the production surface for the
15-second weekly intro prepass (task 24.7.8/9.7.11/7.8.12).

Step 0 of artist-dispatch: the arc sketch is inscribed here BEFORE
any drawing, at the Singular holographic merge of its own text
(22.6.9/8.6.10/7.6.9), and cited by every packet. Scrolls: the arc
sketch (section sketch), the dispatch packets (section packets),
and the QC record (section qc) added at close. Coordinates are
computed from each scroll's own body text, never hand-picked,
never re-coordinated. Source of truth: intro-prepass-source.json +
intro-prepass-sources/ beside this builder; never hand-edit the
.phext. Regenerate: python3 build_intro_prepass_phext.py
Check: python3 build_intro_prepass_phext.py --check
"""
import hashlib
import json
import os
import sys

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]  # library..scroll
DELIM_SET = set(LEVEL_BYTES)

SRC_PATH = os.path.expanduser("~/workspace/phext/intro-prepass-source.json")
OUT_PATH = os.path.expanduser("~/workspace/phext/intro-prepass.phext")
HOME_COORD = "1.1.1/1.1.1/1.1.1"
QUESTION = "generate a prepass video of your current skill"


def parse_coord(s):
    parts = s.replace("/", ".").split(".")
    assert len(parts) == 9, f"coordinate must have 9 components: {s}"
    vals = tuple(int(p) for p in parts)
    assert all(v >= 1 for v in vals), f"no coordinate component below 1: {s}"
    return vals


def implode(scrolls):
    """scrolls: dict coord-string -> text. Same state machine as
    build_tasks_phext.py / build_artifacts_phext.py."""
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


def read_source(rec):
    path = os.path.expanduser("~/" + "workspace/phext/" + rec["source"]) \
        if not rec["source"].startswith("/") else rec["source"]
    with open(path, "rb") as f:
        raw = f.read()
    return raw, hashlib.sha256(raw).hexdigest()


def render_scroll(rec, raw):
    text = raw.decode("utf-8")
    lines = [
        f"# {rec['title']}",
        "",
        f"Section: {rec['section']}",
        f"Coordinate: {rec['coordinate']} (Singular holographic merge of this scroll's body text)",
        f"Body source: {rec['source']}",
    ]
    if rec.get("repo_source"):
        lines.append(f"Record of origin: {rec['repo_source']}")
    lines += [f"Body SHA-256: {rec['sha256']}", "", "---", ""]
    scroll = "\n".join(lines) + text
    if not scroll.endswith("\n"):
        scroll += "\n"
    return scroll


def render_home(records):
    lines = [
        "# intro-prepass.phext — 15-second weekly intro, prepass surface",
        "",
        "Will's ask (2026-11-22 00:44 CST, task 24.7.8/9.7.11/7.8.12):",
        f"\"{QUESTION}\"",
        "",
        "Step 0: the arc sketch (22.6.9/8.6.10/7.6.9) was inscribed",
        "before any drawing and is cited by every packet. Navigate:",
        "sketch for the guiding light, packets for the dispatch, qc",
        "for the verdicts. Source of truth: intro-prepass-source.json",
        "beside the builder (build_intro_prepass_phext.py); never",
        "hand-edit the .phext.",
        "",
    ]
    for section in ("sketch", "packets", "qc"):
        group = [r for r in records if r["section"] == section]
        if not group:
            continue
        lines.append(f"## {section} ({len(group)} scrolls)")
        lines.append("")
        for r in sorted(group, key=lambda x: parse_coord(x["coordinate"])):
            lines.append(f"- {r['coordinate']} — {r['title']}")
        lines.append("")
    return "\n".join(lines)


def load_manifest():
    with open(SRC_PATH) as f:
        return json.load(f)["scrolls"]


def build():
    records = load_manifest()
    coords = [r["coordinate"] for r in records]
    assert len(coords) == len(set(coords)), "duplicate scroll coordinates"
    assert HOME_COORD not in coords, "home coordinate is generated, not a scroll"
    scrolls = {HOME_COORD: render_home(records)}
    stale = []
    for r in records:
        raw, digest = read_source(r)
        if digest != r["sha256"]:
            stale.append((r, digest))
        scrolls[r["coordinate"]] = render_scroll(r, raw)
    for coord, text in scrolls.items():
        bad = DELIM_SET & set(text.encode())
        assert not bad, f"raw delimiter bytes in scroll {coord}: {bad}"
    return implode(scrolls), records, stale


def main():
    check = "--check" in sys.argv
    blob, records, stale = build()
    digest = hashlib.sha256(blob).hexdigest()
    if check:
        ok = os.path.exists(OUT_PATH)
        if ok:
            with open(OUT_PATH, "rb") as f:
                current = hashlib.sha256(f.read()).hexdigest()
            ok = current == digest
        if stale:
            for r, digest_now in stale:
                print(f"STALE: {r['source']} changed since inscription "
                      f"(recorded sha256 {r['sha256'][:16]}…, current {digest_now[:16]}…) — "
                      f"refresh the manifest entry and rebuild")
            return 1
        if ok:
            print(f"CURRENT: intro-prepass.phext matches intro-prepass-source.json and all "
                  f"{len(records)} body sources match their recorded sha256 (phext sha256 {digest})")
            return 0
        print(f"DRIFT: intro-prepass.phext does not match intro-prepass-source.json (rebuilt sha256 {digest})")
        return 1
    if stale:
        for r, digest_now in stale:
            print(f"REFUSING TO BUILD: {r['source']} changed since inscription "
                  f"(recorded sha256 {r['sha256'][:16]}…, current {digest_now[:16]}…). "
                  f"Refresh the manifest entry first.")
        return 1
    with open(OUT_PATH, "wb") as f:
        f.write(blob)
    print(f"intro-prepass.phext: {len(records)} scrolls + home, {len(blob)} bytes, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
