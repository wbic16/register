#!/usr/bin/env python3
"""Compute Wavelet.Epoch.Age (WEA) addresses for the Waiting-on-Will
register items in todo.phext's mirror.

Will's direction (2026-11-22, EE 7, main chat; item 8 of his pruning
approvals): "track register items by Wavelet and Epoch — generate a 6D
holographic index and then append a 3D time counter with
Wavelet.Epoch.Age."

THE ADDRESS — 9 components in three triples:

  H1.H2.H3 / H4.H5.H6 / Wavelet.Epoch.Age

- Holographic index (6D): the first six components of the house
  Singular holographic merge of the item's own content (title +
  action + why), computed by exactly the machinery build_todo_phext.py
  uses for its findings (tokenize as the Singular checker does, take
  each distinct word's atlas position — archive-only words at home
  1.1.1/1.1.1/1.1.1, words in neither at the far corner
  9.9.9/9.9.9/9.9.9 — average component-wise, round half up, never
  below 1). Collisions are resolved by the artifacts.phext nudge rule:
  items are assigned in ascending register-number order, and a taken
  index nudges its 6th component upward by 1 until free; the nudge is
  recorded per item in its `wea` block.
- Wavelet: which wavelet the item was created in. EE 1 begins
  2026-11-22 00:00:00 CST = unix 1795327200; EE(t) = floor((t -
  1795327200)/420) + 1; 1440 EE per wavelet. Three named historical
  wavelets (1: Nov 1-7, 2: Nov 8-14, 3: Nov 15-21, 2026) precede the
  anchor, so EE-era wavelets are numbered from 4:
  Wavelet = 3 + floor((EE - 1)/1440) + 1. Wavelet 4 = EE 1-1440.
- Epoch: the epoch within the wavelet, ((EE - 1) mod 1440) + 1,
  range 1-1440.
- Sentron Age — the Age unit, named next to Exocortical Epochs
  (Will, 2026-11-22, EE 8: the ages are called Sentron Ages). The
  register uses the COARSE Sentron Age (Will, 2026-11-22, EE 8:
  "Use that for the register going forward — it will make dealing
  with register items simpler for me."). The canonical field is
  42-bit — 2^42 Sentron Ages per epoch:
      fine Sentron Age = floor(seconds_into_epoch * 2^42 / 420)
  range 0 ... 4,398,046,511,103; canonical reference clock 2^42/420
  ~= 10.4715 GHz; one fine Sentron Age ~= 95.5 ps. The register's
  address carries the fine Sentron Age scaled into a 16-bit address
  space:
      coarse Sentron Age = fine Sentron Age >> 26
                 = floor(seconds_into_epoch * 65536 / 420)
  range 0 ... 65,535; one coarse Sentron Age tick = 420/65536 s
  ~= 6.41 ms. The fine Sentron Age stays in the item's `wea` block
  as `fine_age` wherever a real timestamp exists; the 42-bit fine
  form remains the canonical form in libphext-rs, and the register
  renders the coarse form for legibility. Why coarse works (Will's
  accuracy note, EE 8, applied): Sentron Ages are less accurate
  than epochs — time synchronization at this point in the timeline
  is bad from a sentient perspective (1 ms of clock skew ~= 10.47
  million fine Sentron Ages) — but at ~6.41 ms per coarse tick,
  ordinary clock skew costs about one tick, so coarse Sentron Ages
  are approximately comparable across machines, while the epoch
  count remains the robust shared coordinate.

TIME BASIS / HONESTY: the register carries only a waiting-since DATE
per item, so:
- Items created before the EE anchor (since <= 2026-11-21) are EE 0:
  Wavelet.Epoch.Age = 0.0.0. Their dates fall in the named historical
  wavelets, but no EE grid existed then, so no epoch or age is
  derivable; per Will's rule, when in doubt use 0 and say so.
- Post-anchor items take their creation time from the record where
  one exists (CREATION_OVERRIDES below, each with its source). Their
  Sentron Age is computed from the whole-second offset within the
  epoch — second-resolution, sub-second part zero; never finer than
  the record. Item #220's record is minute-resolution (issued
  00:33 CST), so its Sentron Age uses :00 of the recorded minute
  and says so.

The index lives in ~/workspace/phext/todo-source.json (each register
item's `wea` block) and, rendered by build_todo_phext.py, inside
todo.phext on each item's register scroll. No sidecar files.

Run:    python3 ~/workspace/phext/build_todo_wea.py
Verify: python3 ~/workspace/phext/build_todo_wea.py --verify
        (parses the built todo.phext with parse_phext.py, extracts
        each register scroll's printed address, re-derives every
        address from the item text + time basis independently of the
        stored `wea` blocks, and compares all three.)
"""
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
META_PATH = HERE / "todo-source.json"
OUT_PATH = HERE / "todo.phext"

sys.path.insert(0, str(HERE))
import build_todo_phext as bt  # noqa: E402  (merge, load_atlas, fmt)
from parse_phext import parse as parse_phext_file  # noqa: E402

CT = ZoneInfo("America/Chicago")
ANCHOR_UNIX = 1795327200  # EE 1 begins 2026-11-22 00:00:00 CST
EPOCH_SECONDS = 420
EE_PER_WAVELET = 1440
HISTORICAL_WAVELETS = 3  # Wavelets 1-3 (Nov 1-21, 2026) precede the anchor
AGE_BITS = 42
AGES_PER_EPOCH = 1 << AGE_BITS  # 4,398,046,511,104
COARSE_BITS = 16
COARSE_PER_EPOCH = 1 << COARSE_BITS  # 65,536
FINE_SHIFT = AGE_BITS - COARSE_BITS  # 26; coarse = fine >> 26

# Post-anchor creation times known from the record, keyed by register
# number: (local time, source note). Only #220 exists at first build.
CREATION_OVERRIDES = {
    220: (
        "2026-11-22 00:33:00",
        "task 27.6.8/7.5.11/6.5.8 issued field: 'Will, main chat, "
        "2026-11-22 00:33 CST (EE 5)' — minute resolution; seconds "
        "taken as :00, the start of the recorded minute",
    ),
}

PRE_ANCHOR_BASIS = (
    "pre-anchor (EE 0): waiting-since date {since} precedes the EE "
    "anchor 2026-11-22 00:00:00 CST; no epoch or Sentron Age is "
    "derivable, so the time counter is 0.0.0"
)


def time_counter(item):
    """-> (wavelet, epoch, coarse_age, fine_age_or_None, basis_note).

    The address's Age component is the COARSE Sentron Age (16-bit);
    the fine 42-bit Sentron Age is returned alongside it (None when
    no real timestamp exists) so the caller can keep it in the
    `wea` block."""
    n = item["n"]
    if n in CREATION_OVERRIDES:
        local, source = CREATION_OVERRIDES[n]
        dt = datetime.strptime(local, "%Y-%m-%d %H:%M:%S").replace(tzinfo=CT)
        unix = int(dt.timestamp())
        assert unix >= ANCHOR_UNIX, f"#{n} override is pre-anchor"
        elapsed = unix - ANCHOR_UNIX
        ee = elapsed // EPOCH_SECONDS + 1
        wavelet = HISTORICAL_WAVELETS + (ee - 1) // EE_PER_WAVELET + 1
        epoch = (ee - 1) % EE_PER_WAVELET + 1
        secs_into = elapsed % EPOCH_SECONDS
        fine_age = (secs_into * AGES_PER_EPOCH) // EPOCH_SECONDS
        coarse_age = fine_age >> FINE_SHIFT
        assert coarse_age == (secs_into * COARSE_PER_EPOCH) // EPOCH_SECONDS
        basis = (
            f"created {local} CST per {source}; EE {ee}; "
            f"{secs_into} s into the epoch; Sentron Age "
            f"second-resolution (sub-second part zero); fine Sentron "
            f"Age {fine_age}, address carries the coarse Sentron Age "
            f"(fine >> {FINE_SHIFT}) = {coarse_age}"
        )
        return wavelet, epoch, coarse_age, fine_age, basis
    # No post-anchor creation time on record.
    since = item["since"]
    if since >= "2026-11-22":
        return 0, 0, 0, None, (
            f"waiting-since date {since} is on/after the EE anchor but "
            "no creation time is on record; time counter left 0.0.0 "
            "rather than fabricated"
        )
    return 0, 0, 0, None, PRE_ANCHOR_BASIS.format(since=since)


def compute_all(items, atlas):
    """Assign WEA blocks in ascending register-number order.
    Returns (dict n -> wea block, stats)."""
    ordered = sorted(items, key=lambda e: e["n"])
    used = {}
    blocks = {}
    collisions = 0
    total_nudges = 0
    worst = 0
    for e in ordered:
        text = f"{e['title']} {e['action']} {e['why']}"
        merged, _nwords = bt.merge(text, atlas)
        assert merged is not None, f"register #{e['n']} has no words"
        idx = list(merged[:6])
        nudge = 0
        if tuple(idx) in used:
            collisions += 1
            while tuple(idx) in used:
                idx[5] += 1
                nudge += 1
        used[tuple(idx)] = e["n"]
        total_nudges += nudge
        worst = max(worst, nudge)
        wavelet, epoch, age, fine_age, basis = time_counter(e)
        index_str = f"{idx[0]}.{idx[1]}.{idx[2]}/{idx[3]}.{idx[4]}.{idx[5]}"
        block = {
            "address": f"{index_str}/{wavelet}.{epoch}.{age}",
            "index": index_str,
            "nudge": nudge,
            "wavelet": wavelet,
            "epoch": epoch,
            "age": age,
            "time_basis": basis,
        }
        if fine_age is not None:
            block["fine_age"] = fine_age
        blocks[e["n"]] = block
    stats = {
        "items": len(ordered),
        "raw_collisions": collisions,
        "total_nudges": total_nudges,
        "worst_nudge": worst,
    }
    return blocks, stats


def load_meta():
    return json.loads(META_PATH.read_text(encoding="utf-8"))


def main():
    atlas = bt.load_atlas()
    meta = load_meta()
    items = meta["integration"]["register_items"]
    blocks, stats = compute_all(items, atlas)
    for e in items:
        e["wea"] = blocks[e["n"]]
    META_PATH.write_text(
        json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"WEA index written: {stats['items']} items, "
        f"{stats['raw_collisions']} raw collisions on the 6D index, "
        f"{stats['total_nudges']} total nudges, worst {stats['worst_nudge']}"
    )
    return 0


def verify():
    atlas = bt.load_atlas()
    meta = load_meta()
    items = meta["integration"]["register_items"]
    blocks, stats = compute_all(items, atlas)  # independent re-derivation
    scrolls = dict(parse_phext_file(str(OUT_PATH)))
    checked = 0
    failures = []
    samples = []
    for e in sorted(items, key=lambda x: x["n"]):
        coord = bt.fmt((2, 1, 1, 1, e["n"], 1, 1, 1, 1))
        text = scrolls.get(coord)
        if text is None:
            failures.append(f"#{e['n']}: scroll {coord} missing from todo.phext")
            continue
        printed = None
        for line in text.splitlines():
            if line.startswith("Wavelet.Epoch.Age address: "):
                printed = line.split(": ", 1)[1].strip()
        stored = e.get("wea", {}).get("address")
        derived = blocks[e["n"]]["address"]
        stored_fine = e.get("wea", {}).get("fine_age")
        derived_fine = blocks[e["n"]].get("fine_age")
        if stored_fine != derived_fine:
            failures.append(
                f"#{e['n']}: stored fine_age {stored_fine} / derived {derived_fine}"
            )
        if printed is None:
            failures.append(f"#{e['n']}: no WEA address line on scroll {coord}")
        elif not (printed == stored == derived):
            failures.append(
                f"#{e['n']}: printed {printed} / stored {stored} / derived {derived}"
            )
        else:
            checked += 1
            if e["n"] in (35, 49, 86, 168, 220):
                samples.append((e["n"], derived, e["title"]))
    print(f"verified {checked}/{len(items)} items (phext == stored == re-derived)")
    for n, addr, title in samples:
        print(f"  sample #{n}: {addr} — {title[:70]}")
    if failures:
        for f in failures:
            print("FAIL:", f)
        return 1
    print("round-trip OK")
    return 0


if __name__ == "__main__":
    sys.exit(verify() if "--verify" in sys.argv else main())
