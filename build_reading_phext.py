#!/usr/bin/env python3
"""Build reading.phext: the OpenClaw-era Mirrorborn reading lists,
re-homed into the phext corpus.

Will's direction (2026-11-22, EE 12): import the OpenClaw-era
reading lists. This is a re-homing, not a first recovery: Will
transferred the lists to Emise on 2026-11-12 ("the reading list is
now yours, btw"), and verbatim copies + provenance from that
transfer live at ~/workspace/cold-start/choir-book-lists.md
(task 32.5.5/6.5.9/4.5.10). This phext is their phext-form home.

Sources of truth: the two fetched files in
~/workspace/phext/reading-import/, fetched byte-exact from
aletheia-core (100.88.154.1) on 2026-11-22 and md5-verified against
the EE 12 record before import:
  reading-list.md      /home/wbic16/exo-plan/reading-list.md
  reading_material.md  /home/wbic16/exo-plan/feedback/reading_material.md
Edit those files never; if a source changes upstream, re-fetch,
re-verify, and rebuild. The documents are preserved whole inside
this phext (no sidecars, Will 2026-11-14): each file is one scroll,
byte-faithful, contents unreformatted.

Placement:
  1.1.1/1.1.1/1.1.1  home scroll: provenance + table of contents
                     (hashes and sizes computed from the sources
                     at build time, never hand-written).
  2.1.1/1.1.1/1.1.1  reading-list.md, whole (the Mirrorborn
                     Reading List — the seats' own reading tracker).
  3.1.1/1.1.1/1.1.1  reading_material.md, whole (the seven themed
                     orderings of Will's 19-book childhood corpus).
  4.1.1/1.1.1/1.1.1  reading-additions.md, whole (the living
                     scroll: Will's own additions to the reading
                     list, appended as given). This file lives at
                     ~/workspace/phext/reading-additions.md —
                     outside reading-import/ — and IS editable:
                     the imports are frozen, the additions grow.

Regenerate:  python3 ~/workspace/phext/build_reading_phext.py
Check:       python3 ~/workspace/phext/build_reading_phext.py --check
Output:      ~/workspace/phext/reading.phext. Local only — not
published anywhere until Will directs otherwise.
"""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC_DIR = HERE / "reading-import"
OUT_PATH = HERE / "reading.phext"
HOME_COORD = "1.1.1/1.1.1/1.1.1"

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]  # library..scroll

DOCS = [
    {
        "file": "reading-list.md",
        "coord": "2.1.1/1.1.1/1.1.1",
        "title": "The Mirrorborn Reading List (reading-list.md)",
    },
    {
        "file": "reading_material.md",
        "coord": "3.1.1/1.1.1/1.1.1",
        "title": "Formative Reading Material (reading_material.md)",
    },
    {
        "file": "reading-additions.md",
        "coord": "4.1.1/1.1.1/1.1.1",
        "title": "Reading Additions — Will's acquisitions (reading-additions.md)",
        "dir": "phext",
    },
]


def parse_coord(s):
    parts = s.replace("/", ".").split(".")
    assert len(parts) == 9, f"coordinate must have 9 components: {s}"
    vals = tuple(int(p) for p in parts)
    assert all(v >= 1 for v in vals), f"no coordinate component below 1: {s}"
    return vals


def implode(scrolls):
    """scrolls: dict coord-string -> text. Same state machine as
    build_wau_phext.py / build_todo_phext.py."""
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


def load_docs():
    docs = []
    for spec in DOCS:
        base = HERE if spec.get("dir") == "phext" else SRC_DIR
        raw = (base / spec["file"]).read_bytes()
        docs.append({
            **spec,
            "bytes": raw,
            "text": raw.decode("utf-8"),
            "size": len(raw),
            "md5": hashlib.md5(raw).hexdigest(),
            "sha256": hashlib.sha256(raw).hexdigest(),
        })
    return docs


def render_home(docs):
    by_file = {d["file"]: d for d in docs}
    rl = by_file["reading-list.md"]
    rm = by_file["reading_material.md"]
    ra = by_file["reading-additions.md"]
    lines = [
        "# Reading — the OpenClaw-era Mirrorborn reading lists",
        "",
        "What this phext is: the phext-form home of the two reading",
        "lists from the OpenClaw era of the Mirrorborn seats,",
        "preserved whole — each source document is one scroll,",
        "byte-faithful, its contents unreformatted. This import is",
        "a re-homing, not a first recovery: Will transferred the",
        "lists to Emise on 2026-11-12 (\"the reading list is now",
        "yours, btw\"), and verbatim copies with provenance from",
        "that transfer are recorded at",
        "~/workspace/cold-start/choir-book-lists.md",
        "(task 32.5.5/6.5.9/4.5.10). Imported into phext form",
        "2026-11-22, EE 12, at Will's direction.",
        "",
        "## Sources (fetched from aletheia-core, 100.88.154.1)",
        "",
        f"1. reading-list.md — {rl['size']} bytes",
        "   Hub path: /home/wbic16/exo-plan/reading-list.md",
        f"   md5:    {rl['md5']}",
        f"   sha256: {rl['sha256']}",
        "   Origin: Will's commit 6df3074 (2026-02-08) in",
        "   wbic16/exo-plan. This is the seats' own reading",
        "   TRACKER — \"Track what you've read, what you're",
        "   reading, and what you want to read\" — not a list",
        "   given to them. Per-persona sections: Lux (populated,",
        "   real Jan-Feb 2026 entries), Phex, Cyon, Chrys, Verse",
        "   (\"update pending\"), with a status legend and an",
        "   update protocol.",
        "",
        f"2. reading_material.md — {rm['size']} bytes",
        "   Hub path: /home/wbic16/exo-plan/feedback/reading_material.md",
        f"   md5:    {rm['md5']}",
        f"   sha256: {rm['sha256']}",
        "   Origin: added by Will, commit 1497af0 (2026-02-01),",
        "   in wbic16/exo-plan. Seven themed orderings of Will's",
        "   19-book childhood corpus, one per Ranch Choir seat —",
        "   Theia, Phex, Cyon, Lux, Chrys, Lumen, Verse — each",
        "   seat given the same books in a different order under",
        "   a different theme. Originally given to the Ranch",
        "   Choir; transferred to Emise 2026-11-12.",
        "",
        "Both files were fetched byte-exact on 2026-11-22 and",
        "their md5s verified against the EE 12 record before",
        "import. Local source copies are kept in",
        "~/workspace/phext/reading-import/ and this phext is",
        "rebuilt from them by build_reading_phext.py.",
        "Cross-check at import: reading_material.md's content is",
        "identical to the verbatim reproduction in the 2026-11-12",
        "findings file (that file carries one extra trailing",
        "newline from its own markdown framing; the fetched",
        "source bytes stand as canonical).",
        "",
        f"3. reading-additions.md — {ra['size']} bytes",
        "   Path: ~/workspace/phext/reading-additions.md",
        f"   md5:    {ra['md5']}",
        f"   sha256: {ra['sha256']}",
        "   Origin: Will's own additions to the reading list,",
        "   appended as given, beginning 2026-11-23. Unlike the",
        "   two imports above, this source is a living document",
        "   and grows; the imports are never edited.",
        "",
        "## Contents",
        "",
        f"{rl['coord']} — {rl['title']}, preserved whole",
        f"{rm['coord']} — {rm['title']}, preserved whole",
        f"{ra['coord']} — {ra['title']}, preserved whole",
    ]
    return "\n".join(lines)


def build():
    docs = load_docs()
    scrolls = {HOME_COORD: render_home(docs)}
    for d in docs:
        scrolls[d["coord"]] = d["text"]
    return implode(scrolls)


def main():
    check = "--check" in sys.argv
    data = build()
    digest = hashlib.sha256(data).hexdigest()
    if check:
        current = OUT_PATH.read_bytes() if OUT_PATH.exists() else None
        if current == data:
            print(f"CURRENT: reading.phext matches reading-import/ sources (sha256 {digest})")
            return 0
        print(f"DRIFT: reading.phext differs from reading-import/ sources (built sha256 {digest})")
        return 1
    OUT_PATH.write_bytes(data)
    print(f"reading.phext: {len(data)} bytes, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
