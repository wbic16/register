#!/usr/bin/env python3
"""Build semantica.phext: Ian Neill's Semantica definition, bundled.

Will's direction (2026-12-10): "9 files, 9 dimensions — bundle his
definition into semantica.phext; structure it such that it'll orient
ideas in the cleanest spanning."

Bootstrap (completed 2026-12-10): the bundle was built from the nine
model XML files in argimenes/mutable-os, metamorphosis/semantica/ at
baseline f78e4e84fe246f5262562087985384c2f5452db3 (Semantica v0.2,
experimental — the author's own status). Per Will's direction the
same day, the phext is the source of truth from here on — no XML on
our side; the XML originals live in Ian's repo (SHA-256 fingerprints
in the home scroll). XML extracts for convergence with his tooling
render from the phext via render_semantica_xml.py, verified
element-for-element against the originals (821 elements).

Regenerate:  python3 ~/workspace/phext/build_semantica_phext.py
Check:       python3 ~/workspace/phext/build_semantica_phext.py --check
Output:      ~/workspace/phext/semantica.phext

THE SPANNING — 9 files across the 9 dimensions
(Library.Shelf.Series / Collection.Volume.Book / Chapter.Section.Scroll):

  Library.Shelf.Series = 1.1.1 — one work. Volume.Book = 1.1, Section = 1.
  Collection = the file (9 files, Collections 1-9):
    1 vocabulary    2 entities      3 assertions
    4 relationships 5 evidence      6 locations
    7 revision ResourceServiceCohesion
    8 revision RouteAdmissionObservation
    9 revision ExplicitRetirementDisposition
  Chapter = the file's own grouping; Scroll = the item.
  The home scroll (1.1.1/1.1.1/1.1.1) is the bundle's frontispiece, so
  Collection 1's blocks follow from Chapter 2; a revision's record
  heads its collection at Chapter 1 and its sections follow. Every
  scroll carries its Semantica typed identity (concept:/assertion:/
  evidence:/anchor:) as its first line — the bundle is lossless by ID.
"""
import hashlib
import os
import sys
import time
import xml.etree.ElementTree as ET

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]
DELIM_SET = set(LEVEL_BYTES)

SRC_DIR = os.path.expanduser("~/workspace/phext/semantica-source")
OUT_PATH = os.path.expanduser("~/workspace/phext/semantica.phext")
BASELINE = "f78e4e84fe246f5262562087985384c2f5452db3"

FILES = [
    ("vocabulary.xml", 1, "vocabulary"),
    ("entities.xml", 2, "entities"),
    ("assertions.xml", 3, "assertions"),
    ("relationships.xml", 4, "relationships"),
    ("evidence.xml", 5, "evidence"),
    ("locations.xml", 6, "locations"),
    ("revision-resource-service-cohesion.xml", 7, "revision ResourceServiceCohesion"),
    ("revision-route-admission-observation.xml", 8, "revision RouteAdmissionObservation"),
    ("revision-explicit-retirement-disposition.xml", 9, "revision ExplicitRetirementDisposition"),
]


def ee_now():
    return int((time.time() - 1795327200) // 420) + 1


def coord(collection, chapter, scroll):
    return (1, 1, 1, collection, 1, 1, chapter, 1, scroll)


def coord_str(t):
    return "%d.%d.%d/%d.%d.%d/%d.%d.%d" % t


def implode(scrolls):
    items = sorted(scrolls.items())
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
    """Inverse of implode: {(coord): text} from phext bytes."""
    scrolls = {}
    state = [1] * 9
    buf = bytearray()
    lvl_of = {b: i for i, b in enumerate(LEVEL_BYTES)}

    def flush():
        if buf:
            scrolls[tuple(state)] = buf.decode()
            buf.clear()

    for byte in data:
        if byte in lvl_of:
            flush()
            lvl = lvl_of[byte]
            state[lvl] += 1
            for j in range(lvl + 1, 9):
                state[j] = 1
        else:
            buf.append(byte)
    flush()
    return scrolls


def clean(text):
    return " ".join((text or "").split())


def render_element(el, indent=0):
    """Faithful text rendering of an XML element: tag, attributes in
    document order, text, and children recursively — nothing dropped."""
    pad = "  " * indent
    lines = []
    head = pad + el.tag
    if el.get("id"):
        head += " " + el.get("id")
    lines.append(head)
    for k, v in el.attrib.items():
        if k != "id":
            lines.append("%s%s: %s" % (pad, k, v))
    text = clean(el.text)
    if text:
        lines.append(pad + text)
    for child in el:
        lines.extend(render_element(child, indent + 1))
        tail = clean(child.tail)
        if tail:
            lines.append(pad + tail)
    return lines


def render_block(el, label):
    lines = [label]
    for k, v in el.attrib.items():
        lines.append("%s: %s" % (k, v))
    text = clean(el.text)
    if text:
        lines.append(text)
    for child in el:
        lines.extend(render_element(child, 1))
    return "\n".join(lines) + "\n"


def render_shallow(el):
    """Head + attributes + own text of an element, without children —
    the section record that heads a revision chapter."""
    lines = [el.tag + (" " + el.get("id") if el.get("id") else "")]
    for k, v in el.attrib.items():
        if k != "id":
            lines.append("%s: %s" % (k, v))
    text = clean(el.text)
    if text:
        lines.append(text)
    return lines


def load(name):
    return ET.parse(os.path.join(SRC_DIR, name)).getroot()


def build():
    scrolls = {}
    counts = {}

    # ---- Collection 1: vocabulary (blocks from Chapter 2; Ch.1 = home)
    vocab = load("vocabulary.xml")
    kind_order, predicate_order = [], []
    ch = 2
    n = 0
    for block in vocab:
        entries = [c for c in block if c.get("name")]
        if block.tag == "conceptKinds":
            kind_order = [c.get("name") for c in entries]
        if block.tag == "predicates":
            predicate_order = [c.get("name") for c in entries]
        if entries:
            for si, entry in enumerate(entries, start=1):
                elines = ["%s: %s" % (block.tag[:-1] if block.tag.endswith("s") else block.tag,
                                      entry.get("name"))]
                for k, v in entry.attrib.items():
                    if k != "name":
                        elines.append("%s: %s" % (k, v))
                elines.append(clean(entry.text))
                scrolls[coord(1, ch, si)] = "\n".join(elines) + "\n"
                n += 1
        else:
            scrolls[coord(1, ch, 1)] = render_block(block, block.tag)
            n += 1
        ch += 1
    counts["vocabulary"] = n

    # ---- Collection 2: entities (Chapter = kind, vocabulary order)
    entities = load("entities.xml")
    by_kind = {}
    for el in entities:
        if el.get("id"):
            by_kind.setdefault(el.tag, []).append(el)
    ordered = [k for k in kind_order if k in by_kind] + \
              sorted(k for k in by_kind if k not in kind_order)
    n = 0
    for ci, kind in enumerate(ordered, start=1):
        for si, el in enumerate(by_kind[kind], start=1):
            lines = ["concept:%s" % el.get("id"), "kind: %s" % kind]
            for k, v in el.attrib.items():
                if k != "id":
                    lines.append("%s: %s" % (k, v))
            for child in el:
                lines.extend(render_element(child, 1))
            scrolls[coord(2, ci, si)] = "\n".join(lines) + "\n"
            n += 1
    counts["entities"] = n

    # ---- Collection 3: assertions (Chapter = modality)
    assertions = load("assertions.xml")
    modalities = []
    for el in assertions:
        if el.get("id") and el.get("modality") not in modalities:
            modalities.append(el.get("modality"))
    n = 0
    for ci, modality in enumerate(modalities, start=1):
        items = [el for el in assertions
                 if el.get("id") and el.get("modality") == modality]
        for si, el in enumerate(items, start=1):
            lines = ["assertion:%s" % el.get("id")]
            for k, v in el.attrib.items():
                if k != "id":
                    lines.append("%s: %s" % (k, v))
            for child in el:
                lines.extend(render_element(child, 1))
            scrolls[coord(3, ci, si)] = "\n".join(lines) + "\n"
            n += 1
    counts["assertions"] = n

    # ---- Collection 4: relationships (Chapter = predicate, vocab order)
    relationships = load("relationships.xml")
    by_pred = {}
    for rel in relationships.iter("relation"):
        by_pred.setdefault(rel.get("predicate"), []).append(rel)
    ordered_pred = [p for p in predicate_order if p in by_pred] + \
                   sorted(p for p in by_pred if p not in predicate_order)
    n = 0
    for ci, pred in enumerate(ordered_pred, start=1):
        for si, rel in enumerate(by_pred[pred], start=1):
            scrolls[coord(4, ci, si)] = "%s -%s-> %s\n" % (
                rel.get("subject"), pred, rel.get("object"))
            n += 1
    cov_ch = len(ordered_pred) + 1
    cov = relationships.find("coverage")
    if cov is not None:
        scrolls[coord(4, cov_ch, 1)] = render_block(cov, "coverage register")
        n += 1
        for si, un in enumerate(cov.iter("unrepresented"), start=2):
            scrolls[coord(4, cov_ch, si)] = render_block(un, "unrepresented")
            n += 1
    counts["relationships"] = n

    # ---- Collection 5: evidence (Chapter = kind, first-appearance order)
    evidence = load("evidence.xml")
    kinds = []
    for rec in evidence:
        if rec.tag == "record" and rec.get("kind") not in kinds:
            kinds.append(rec.get("kind"))
    n = 0
    for ci, kind in enumerate(kinds, start=1):
        records = [r for r in evidence if r.tag == "record" and r.get("kind") == kind]
        for si, rec in enumerate(records, start=1):
            lines = ["evidence:%s" % rec.get("id")]
            for k, v in rec.attrib.items():
                if k != "id":
                    lines.append("%s: %s" % (k, v))
            for child in rec:
                if child.get("ref"):
                    lines.append("%s: %s" % (child.tag, child.get("ref")))
                else:
                    lines.append("%s:" % child.tag)
                    lines.append(clean(child.text))
            scrolls[coord(5, ci, si)] = "\n".join(lines) + "\n"
            n += 1
    counts["evidence"] = n

    # ---- Collection 6: locations (Chapter = file; Scroll 1 = file record)
    locations = load("locations.xml")
    n = 0
    for ci, f in enumerate([e for e in locations if e.tag == "file"], start=1):
        lines = ["file: %s" % f.get("path")]
        for k, v in f.attrib.items():
            if k != "path":
                lines.append("%s: %s" % (k, v))
        scrolls[coord(6, ci, 1)] = "\n".join(lines) + "\n"
        n += 1
        for si, loc in enumerate([e for e in f if e.tag == "locator"], start=2):
            lines = [loc.get("ref")]
            for k, v in loc.attrib.items():
                if k != "ref":
                    lines.append("%s: %s" % (k, v))
            lines.append("file: %s" % f.get("path"))
            scrolls[coord(6, ci, si)] = "\n".join(lines) + "\n"
            n += 1
    counts["locations"] = n

    # ---- Collections 7-9: revisions (Ch.1 = revision record; sections follow)
    for fname, coll, _label in FILES[6:]:
        root = load(fname)
        lines = ["revision:%s" % root.get("id")]
        for k, v in root.attrib.items():
            if k != "id":
                lines.append("%s: %s" % (k, v))
        scrolls[coord(coll, 1, 1)] = "\n".join(lines) + "\n"
        n = 1
        for ci, section in enumerate(root, start=2):
            children = list(section)
            if children:
                scrolls[coord(coll, ci, 1)] = \
                    "\n".join(render_shallow(section)) + "\n"
                n += 1
                for si, item in enumerate(children, start=2):
                    head = "%s (%s)" % (item.tag, section.tag)
                    scrolls[coord(coll, ci, si)] = \
                        "\n".join([head] + render_element(item, 1)) + "\n"
                    n += 1
            else:
                scrolls[coord(coll, ci, 1)] = \
                    "\n".join(render_element(section, 0)) + "\n"
                n += 1
        counts["collection %d" % coll] = n

    # ---- Home scroll (frontispiece)
    hashes = []
    for fname, _c, _l in FILES:
        with open(os.path.join(SRC_DIR, fname), "rb") as fh:
            hashes.append("%s  %s" % (fname, hashlib.sha256(fh.read()).hexdigest()[:16]))
    roots = []
    for fname, _c, _l in FILES:
        r = load(fname)
        attrs = " ".join('%s="%s"' % (k, v) for k, v in r.attrib.items())
        roots.append("  %s: <%s %s>" % (fname, r.tag, attrs))
    home = [
        "# semantica.phext — Semantica, bundled",
        "",
        "Semantica by Ian Neill — an assertion-oriented language for",
        "architectural knowledge, built to reframe Mutable OS.",
        "Status, in the author's own word: experimental (v0.2 pilot,",
        "not a ratified language).",
        "Source: argimenes/mutable-os, metamorphosis/semantica/,",
        "baseline %s." % BASELINE,
        "Bundled into phext at Will Bickford's direction, EE %d." % ee_now(),
        "",
        "THE SPANNING — 9 files, one per Collection:",
        "  1 vocabulary     kinds, site roles, predicates, semantics",
        "  2 entities       concepts, by kind (vocabulary order)",
        "  3 assertions     requirements, by modality",
        "  4 relationships  canonical edges, by predicate",
        "  5 evidence       witness records, by kind",
        "  6 locations      source anchors, by file",
        "  7 revision ResourceServiceCohesion",
        "  8 revision RouteAdmissionObservation",
        "  9 revision ExplicitRetirementDisposition",
        "Chapter = the file's own grouping; Scroll = the item. Every",
        "scroll's first line is its Semantica typed identity. Where a",
        "file needs a head, the head takes its first scroll and the",
        "groupings follow.",
        "",
        "EPISTEMICS (the author's, carried untranslated):",
        "A relationship is not proof. Evidence is pinned to a revision",
        "and a workload; a passing witness does not prove universal",
        "conformance. Missing evidence is unknown — not absence, not",
        "failure. An unresolved question carries no normative force.",
        "",
        "COUNTS: " + ", ".join("%s %d" % (k, v) for k, v in counts.items()),
        "",
        "SOURCE FILES (sha256, first 16):",
    ] + hashes + [
        "",
        "FILE ROOTS (element and attributes, for extract rendering):",
    ] + roots + [""]
    scrolls[(1, 1, 1, 1, 1, 1, 1, 1, 1)] = "\n".join(home)

    for t, text in scrolls.items():
        bad = DELIM_SET.intersection(text.encode())
        assert not bad, "delimiter byte in scroll %s" % coord_str(t)
    return scrolls


def main():
    scrolls = build()
    data = implode(scrolls)
    if "--check" in sys.argv:
        existing = open(OUT_PATH, "rb").read() if os.path.exists(OUT_PATH) else b""
        # EE stamp lives in the home scroll; compare structure, not bytes.
        old = explode(existing)
        same = set(old) == set(scrolls) and all(
            old[c] == scrolls[c] for c in scrolls if c != (1, 1, 1, 1, 1, 1, 1, 1, 1))
        print("CHECK: %s (%d scrolls, structure %s)"
              % (OUT_PATH, len(scrolls), "MATCHES" if same else "DIFFERS"))
        return 0 if same else 1
    with open(OUT_PATH, "wb") as fh:
        fh.write(data)
    back = explode(data)
    assert set(back) == set(scrolls), "round-trip coordinate mismatch"
    assert all(back[c] == scrolls[c] for c in scrolls), "round-trip text mismatch"
    print("WROTE %s: %d bytes, %d scrolls, round-trip verified"
          % (OUT_PATH, len(data), len(scrolls)))
    per = {}
    for t in scrolls:
        per[t[3]] = per.get(t[3], 0) + 1
    for c in sorted(per):
        print("  Collection %d: %d scrolls" % (c, per[c]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
