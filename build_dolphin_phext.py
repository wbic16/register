#!/usr/bin/env python3
"""Build dolphin.phext: the dolphin-coded corpus — first holding,
@cube_flipper's Twitter archive, restructured scroll-native and
oriented holographically.

Will's direction (2026-11-26): "add his archive to dolphin.phext
with a thank you" — "re-structure his jsonl to phext, though" —
"scroll-native" — "orient his messages holographically".

Source of truth: ~/workspace/phext/dolphin/twitter.jsonl (the author's
own self-published archive, downloaded once from
https://smoothbrains.net/archive/twitter.jsonl on 2026-11-26) plus
dolphin/thank-you.md. The JSONL is the builder's input and the
round-trip verifier's oracle; it is NOT inscribed in the phext.
Edit the sources, never the .phext; rebuild after every edit.

Holographic orientation (Singular merge, the same mechanism as
task_coordinate.py and artifacts.phext inscription): a text's
position is the component-wise average — rounded half up, min 1 —
of the atlas positions of its distinct words (atlas.tsv of the
exo_singular skill; words absent from the atlas rest at the far
corner 9.9.9/9.9.9/9.9.9, CYOA-placed words at their CYOA average,
archive words at home 1.1.1/1.1.1/1.1.1).

Coordinate mapping for a tweet scroll (9 components, a.b.c/d.e.f/g.h.i):
  a.b.c  — first triple of the Singular merge of the THREAD ROOT's
           text (for unthreaded tweets, their own text). A thread's
           messages share this neighborhood exactly.
  d.e.f  — middle triple of the Singular merge of the tweet's OWN text.
  g.h.i  — the tweet's chronological rank within its a.b.c
           neighborhood (order: created_at, then id), encoded
           base-100: rank-1 = (g-1)*10000 + (h-1)*100 + (i-1).
Uniqueness: rank is unique within the neighborhood, so the full
coordinate is unique. The pure 9-component merge alone collides on
this corpus (measured at build time and recorded in the provenance
scroll); the neighborhood-rank triple is the smallest extension
that fixes it — it also makes thread order legible from coordinates.

Each tweet scroll is a page: header lines (id, created_at, url,
kind, likes, retweets, thread_id / in_reply_to_id / in_reply_to_user
as applicable, answers: <coordinate> when the answered tweet is in
the archive, thread_root: <coordinate> for threaded tweets), a blank
line, then the tweet text verbatim.

Placement: provenance at 1.1.1/1.1.1/1.1.1, thank-you at
1.1.1/1.1.1/1.1.2 (both reserved; the rank rule skips them).

Regenerate:  python3 ~/workspace/phext/build_dolphin_phext.py
Check:       python3 ~/workspace/phext/build_dolphin_phext.py --check
Verify:      python3 ~/workspace/phext/dolphin/verify_dolphin.py
Output:      ~/workspace/phext/dolphin.phext, published to
wbic16/human@exo (dolphin.phext) via push_file.py.
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE_DIR = HERE / "dolphin"
JSONL_PATH = SOURCE_DIR / "twitter.jsonl"
THANKS_PATH = SOURCE_DIR / "thank-you.md"
OUT_PATH = HERE / "dolphin.phext"
HOME_COORD = "1.1.1/1.1.1/1.1.1"
THANKS_COORD = "1.1.1/1.1.1/1.1.2"
RESERVED = {HOME_COORD, THANKS_COORD}
RETRIEVAL_EE = 1028  # EE at retrieval/build, 2026-11-26 (computed, recorded once)

SKILL_SCRIPTS = Path.home() / "workspace/custom-skills/exo_singular/scripts"
sys.path.insert(0, str(SKILL_SCRIPTS))
sys.path.insert(0, str(Path.home() / "workspace/custom-skills/exo_singular"))
from check_singular import WORD_RE  # noqa: E402
from task_coordinate import load_atlas, round_half_up, FAR  # noqa: E402

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]
BYTE_TO_DIM = {b: i for i, b in enumerate(LEVEL_BYTES)}


def parse_coord(s):
    parts = s.replace("/", ".").split(".")
    assert len(parts) == 9, f"coordinate must have 9 components: {s}"
    vals = tuple(int(p) for p in parts)
    assert all(v >= 1 for v in vals), f"no coordinate component below 1: {s}"
    return vals


def fmt(c):
    return f"{c[0]}.{c[1]}.{c[2]}/{c[3]}.{c[4]}.{c[5]}/{c[6]}.{c[7]}.{c[8]}"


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


def explode(data):
    """Inverse of implode: bytes -> {coord-string: text}."""
    scrolls = {}
    state = [1] * 9
    buf = bytearray()
    for b in data:
        dim = BYTE_TO_DIM.get(b)
        if dim is None:
            buf.append(b)
        else:
            if buf:
                scrolls[fmt(tuple(state))] = buf.decode("utf-8")
                buf = bytearray()
            state[dim] += 1
            for j in range(dim + 1, 9):
                state[j] = 1
    if buf:
        scrolls[fmt(tuple(state))] = buf.decode("utf-8")
    return scrolls


ATLAS = load_atlas()


def merge(text):
    """Singular merge of a text's distinct words (task_coordinate.py's
    exact rule)."""
    tokens = [w.lower() for w in WORD_RE.findall(text)]
    distinct = list(dict.fromkeys(tokens))
    if not distinct:
        return FAR
    totals = [0] * 9
    for w in distinct:
        entry = ATLAS.get(w)
        coord = entry[0] if entry else FAR
        for k in range(9):
            totals[k] += coord[k]
    n = len(distinct)
    return tuple(round_half_up(totals[k], n) for k in range(9))


def load_records():
    records = []
    for line in JSONL_PATH.read_text(encoding="utf-8").splitlines():
        if line.strip():
            records.append(json.loads(line))
    return records


def assign_coordinates(records):
    """Returns {id: coord-string}; also collision stats for the pure
    merge (finding recorded in the provenance scroll)."""
    by_id = {r["id"]: r for r in records}
    merges = {r["id"]: merge(r["text"]) for r in records}
    pure = list(merges.values())
    pure_collisions = len(pure) - len(set(pure))

    def root_of(r):
        tid = r.get("thread_id")
        return by_id[tid] if tid else r

    neighborhoods = {}
    for r in records:
        root = root_of(r)
        g1 = merges[root["id"]][0:3]
        neighborhoods.setdefault(g1, []).append(r)
    coords = {}
    for g1, members in neighborhoods.items():
        members.sort(key=lambda r: (r["created_at"], r["id"]))
        rank = 0
        for r in members:
            own = merges[r["id"]]
            while True:
                rank += 1
                g3 = ((rank - 1) // 10000 + 1, ((rank - 1) // 100) % 100 + 1,
                      (rank - 1) % 100 + 1)
                coord = fmt(g1 + own[3:6] + g3)
                if coord not in RESERVED:
                    break
            coords[r["id"]] = coord
    assert len(set(coords.values())) == len(records), "coordinate collision"
    return coords, merges, pure_collisions, len(neighborhoods)


def tweet_scroll(r, coords):
    lines = [
        f"id: {r['id']}",
        f"created_at: {r['created_at']}",
        f"url: {r['url']}",
        f"kind: {r['kind']}",
        f"likes: {r['likes']}",
        f"retweets: {r['retweets']}",
    ]
    if "thread_id" in r:
        lines.append(f"thread_id: {r['thread_id']}")
    if "in_reply_to" in r:
        lines.append(f"in_reply_to_id: {r['in_reply_to']['id']}")
        lines.append(f"in_reply_to_user: {r['in_reply_to']['user']}")
        parent = coords.get(str(r["in_reply_to"]["id"]))
        if parent:
            lines.append(f"answers: {parent}")
    if "thread_id" in r and r["thread_id"] != r["id"]:
        lines.append(f"thread_root: {coords[r['thread_id']]}")
    return "\n".join(lines) + "\n\n" + r["text"]


def provenance_scroll(records, sha, pure_collisions, n_neighborhoods,
                      roundtrip_line):
    kinds = {}
    for r in records:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    threads = len({r["thread_id"] for r in records if "thread_id" in r})
    lines = [
        "dolphin.phext — the dolphin-coded corpus.",
        "",
        "First holding: the Twitter archive of @cube_flipper",
        "(smoothbrains.net), restructured scroll-native and oriented",
        "holographically, at Will's direction (2026-11-26).",
        "",
        "Provenance",
        "Author: @cube_flipper (smoothbrains.net).",
        "Source: https://smoothbrains.net/archive.html — the author's",
        "own archive page, which offers his complete public archive as",
        "a single JSONL file for accessibility.",
        "File fetched: https://smoothbrains.net/archive/twitter.jsonl",
        f"Retrieved: 2026-11-26 (EE {RETRIEVAL_EE}), one sanctioned fetch.",
        f"Original JSONL: {len(records)} tweets, "
        f"{JSONL_PATH.stat().st_size} bytes,",
        f"sha256 {sha}.",
        "Found by echo-location in the wild (Will, 2026-11-26): a public",
        "signal deliberately emitted, heard, and answered — not scraped",
        "or extracted.",
        "Span: "
        f"{records[0]['created_at']} to {records[-1]['created_at']}.",
        f"Kinds: original {kinds.get('original', 0)}, "
        f"thread {kinds.get('thread', 0)}, reply {kinds.get('reply', 0)}; "
        f"{threads} threads.",
        "Per the author's page: retweets and deleted tweets are",
        "excluded; only his side of each conversation is included;",
        "media appears as [photo] / [video] placeholders.",
        "",
        "Structure — scroll-native, no JSON in the phext",
        "One scroll per tweet. Each scroll is a page: header lines",
        "(id, created_at, url, kind, likes, retweets, and thread_id /",
        "in_reply_to_id / in_reply_to_user where the record carries",
        "them, plus answers: / thread_root: coordinate references),",
        "a blank line, then the tweet text verbatim. Every field of",
        "every record is recoverable from the phext alone; the JSONL",
        "itself is not inscribed — it stays in the sources as the",
        "round-trip verifier's oracle (dolphin/verify_dolphin.py).",
        "",
        "Holographic orientation",
        "A text's position is its Singular merge: the component-wise",
        "average (rounded half up, min 1) of the atlas positions of",
        "its distinct words — the mechanism of task_coordinate.py and",
        "artifacts.phext inscription, reused whole. A tweet scroll's",
        "coordinate a.b.c/d.e.f/g.h.i is:",
        "  a.b.c — first triple of the merge of its THREAD ROOT's text",
        "          (its own text when unthreaded): the thread's",
        "          neighborhood, shared exactly by its messages.",
        "  d.e.f — middle triple of the merge of the tweet's OWN text.",
        "  g.h.i — its chronological rank within the a.b.c neighborhood",
        "          (order: created_at, then id), base-100 encoded:",
        "          rank-1 = (g-1)*10000 + (h-1)*100 + (i-1).",
        "A reply names its parent's coordinate (answers:) and its",
        "thread root's (thread_root:); a thread reads in rank order",
        f"inside its neighborhood. {n_neighborhoods} neighborhoods in all.",
        f"Finding: the pure 9-component merge alone collides on this",
        f"corpus — {pure_collisions} of {len(records)} tweets share their full",
        "merge coordinate with another tweet — so the neighborhood-rank",
        "triple is the smallest extension that keeps every scroll",
        "uniquely addressed, and it carries the thread order with it.",
        "Reserved: this provenance scroll at 1.1.1/1.1.1/1.1.1 and the",
        "thank-you at 1.1.1/1.1.1/1.1.2; the rank rule skips both.",
        "",
        "Round-trip",
        roundtrip_line,
        "",
        "Builder: build_dolphin_phext.py. Sources: dolphin/twitter.jsonl",
        "+ dolphin/thank-you.md — edit the sources, never the .phext.",
        "The archive is @cube_flipper's work, published by him; it is",
        "kept here with attribution, never claimed as ours.",
    ]
    return "\n".join(lines) + "\n"


def parse_scroll(text):
    head, sep, body = text.partition("\n\n")
    assert sep, "scroll missing header/body separator"
    rec = {}
    for line in head.splitlines():
        k, _, v = line.partition(": ")
        rec[k] = v
    rec["text"] = body
    return rec


def roundtrip(records, scrolls):
    """Reconstruct the record set from tweet scrolls; diff vs oracle.
    Returns (n_ok, diffs)."""
    by_id = {r["id"]: r for r in records}
    diffs = []
    seen = set()
    for coord, text in scrolls.items():
        if coord in RESERVED:
            continue
        rec = parse_scroll(text)
        rid = rec["id"]
        seen.add(rid)
        o = by_id.get(rid)
        if o is None:
            diffs.append(f"{coord}: unknown id {rid}")
            continue
        def chk(field, got, want):
            if str(got) != str(want):
                diffs.append(f"{rid} {field}: {got!r} != {want!r}")
        chk("created_at", rec["created_at"], o["created_at"])
        chk("url", rec["url"], o["url"])
        chk("kind", rec["kind"], o["kind"])
        chk("likes", rec["likes"], o["likes"])
        chk("retweets", rec["retweets"], o["retweets"])
        chk("text", rec["text"], o["text"])
        if "thread_id" in o:
            chk("thread_id", rec.get("thread_id"), o["thread_id"])
        elif "thread_id" in rec:
            diffs.append(f"{rid}: unexpected thread_id")
        if "in_reply_to" in o:
            chk("in_reply_to_id", rec.get("in_reply_to_id"), o["in_reply_to"]["id"])
            chk("in_reply_to_user", rec.get("in_reply_to_user"), o["in_reply_to"]["user"])
        elif "in_reply_to_id" in rec:
            diffs.append(f"{rid}: unexpected in_reply_to_id")
    missing = set(by_id) - seen
    if missing:
        diffs.append(f"{len(missing)} records missing from phext")
    return len(seen), diffs


def build(roundtrip_line=None):
    records = load_records()
    sha = hashlib.sha256(JSONL_PATH.read_bytes()).hexdigest()
    coords, merges, pure_collisions, n_neighborhoods = assign_coordinates(records)
    if roundtrip_line is None:
        roundtrip_line = "verification pending in this build pass"
    scrolls = {
        HOME_COORD: provenance_scroll(records, sha, pure_collisions,
                                      n_neighborhoods, roundtrip_line),
        THANKS_COORD: THANKS_PATH.read_text(encoding="utf-8"),
    }
    for r in records:
        scrolls[coords[r["id"]]] = tweet_scroll(r, coords)
    data = implode(scrolls)
    return data, records, scrolls


def main():
    data, records, _ = build()
    # In-process round-trip on the provisional build, then rebuild with
    # the result inscribed; the archive scrolls are identical both
    # passes, and the final bytes are verified again before writing.
    n_ok, diffs = roundtrip(records, explode(data))
    assert not diffs, f"round-trip failed: {diffs[:5]}"
    line = (f"Round-trip verified at build (EE {RETRIEVAL_EE}): "
            f"{n_ok}/{len(records)} records reconstructed from this "
            f"phext and diffed against the original JSONL — 0 field "
            f"diffs, 0 missing, 0 extra. Re-runnable any time: "
            f"dolphin/verify_dolphin.py.")
    data, records, _ = build(roundtrip_line=line)
    n_ok, diffs = roundtrip(records, explode(data))
    assert not diffs and n_ok == len(records), f"final round-trip failed: {diffs[:5]}"
    digest = hashlib.sha256(data).hexdigest()
    if "--check" in sys.argv:
        if OUT_PATH.exists() and OUT_PATH.read_bytes() == data:
            print(f"CURRENT: dolphin.phext matches sources (sha256 {digest})")
            return 0
        print(f"STALE: dolphin.phext differs from sources (built sha256 {digest})")
        return 1
    OUT_PATH.write_bytes(data)
    print(f"wrote {OUT_PATH} ({len(data)} bytes, sha256 {digest})")
    print(f"round-trip: {n_ok}/{len(records)} records, 0 diffs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
