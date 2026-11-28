#!/usr/bin/env python3
"""Build telemetry.phext: the deploy telemetry register.

Will's order (2026-11-22, ~12:21 CST): "ensure telemetry from deploys
flows to telemetry.phext in exo-plan." deploy-all.sh (the one-command
awsbox deploy roll-up) emits one plain-text telemetry record per run
into ~/telemetry-outbox/ on awsbox; ~/bin/telemetry-push.sh ships the
pending records to aletheia-core over SSH (dedicated key, the phdoc
push pattern); ~/telemetry-receive.sh on the hub ingests them into
~/workspace/phext/telemetry-records/ (one file per run, named
<run-id>.txt, deduped by run-id), rebuilds this phext, and lands it
in wbic16/exo-plan@exo (repo root, alongside tasks.phext and
todo.phext) through a dedicated clone — fetch first, never force,
remote head verified after push.

Records are plain text, one `key: value` per line (house style, cf.
the echolocation scrolls). Header keys: telemetry (format line,
"deploy-all 1"), run-id (UTC timestamp + host; the dedupe key),
host, source (deploy-all | will-screenshot | synthetic-test | ...),
started-utc / finished-utc (or observed-utc for reconstructed
records), started-ee / finished-ee, parallel-pool, steps, results,
failures, blocked-on-docs, blocked, exit-count, completeness (when
a record is partial). Body lines: one `result:` line per step result
in run order for deploy-all records (the summary lines verbatim,
with their FAIL / BLOCKED-ON-DOCS / BLOCKED suffixes), or typed
`failure:` / `blocked:` lines for reconstructed records. Unknown
keys are carried through verbatim — the format grows by addition.

Coordinate scheme (documented here, the builder is the record):
  1.1.1/1.1.1/1.1.1 — Home: what this register is, the flow that
    feeds it, run count, the latest run's headline counts, and an
    index of every run, newest first.
  1.1.1/1.1.2/1.1.<n> — one scroll per run. n is the run's sequence
    number: runs sort by run-id (run-ids open with a UTC timestamp,
    so the sort is chronological), n = position in that order,
    1-based. A run's coordinate never changes once assigned, because
    a later run always sorts after it (timestamps only move forward;
    a reconstructed record carries the run's own approximate
    timestamp, stated as such in the record).

Sources of truth: ~/workspace/phext/telemetry-records/*.txt — edit
the records, never the .phext; rebuild after every ingest (the
receive script does). Phext serialization goes through the house
implode state machine (same as build_todo_phext.py), never
hand-rolled.

Regenerate:  python3 ~/workspace/phext/build_telemetry_phext.py
Check:       python3 ~/workspace/phext/build_telemetry_phext.py --check
             (prints CURRENT when the built phext matches the one on
             disk, STALE when it does not)
Overrides (used by the hub receive script's dry-run and by tests):
  TELEMETRY_RECORDS_DIR — records directory (default:
  ~/workspace/phext/telemetry-records next to this builder)
  TELEMETRY_OUT_PATH    — output path (default: telemetry.phext
  next to this builder)
Output:      telemetry.phext (deterministic for a given records set).
"""
import hashlib
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECORDS_DIR = Path(os.environ.get("TELEMETRY_RECORDS_DIR", HERE / "telemetry-records"))
OUT_PATH = Path(os.environ.get("TELEMETRY_OUT_PATH", HERE / "telemetry.phext"))
HOME_COORD = "1.1.1/1.1.1/1.1.1"
RUN_COORD_PREFIX = (1, 1, 1, 1, 1, 2, 1, 1)  # + sequence on the scroll axis

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]  # library..scroll

HEADER_KEYS = [
    "telemetry", "run-id", "host", "source", "started-utc", "finished-utc",
    "observed-utc", "started-ee", "finished-ee", "parallel-pool", "steps",
    "results", "failures", "blocked-on-docs", "blocked", "exit-count",
    "completeness",
]


def parse_coord(s):
    parts = s.replace("/", ".").split(".")
    assert len(parts) == 9, f"coordinate must have 9 components: {s}"
    vals = tuple(int(p) for p in parts)
    assert all(v >= 1 for v in vals), f"no coordinate component below 1: {s}"
    return vals


def fmt(c):
    return f"{c[0]}.{c[1]}.{c[2]}/{c[3]}.{c[4]}.{c[5]}/{c[6]}.{c[7]}.{c[8]}"


def implode(scrolls):
    """scrolls: dict coord-string -> text. Same state machine as
    build_todo_phext.py."""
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


COUNT_KEYS = {
    "steps", "results", "failures", "blocked-on-docs", "blocked",
    "exit-count", "parallel-pool", "started-ee", "finished-ee",
}


def parse_record(path):
    """One telemetry record file -> (header dict, body lines list).
    Body lines keep their full `key: value` text, in file order.
    A count key (failures, blocked, ...) is a header field only when
    its value is a bare integer — the same words open typed body
    lines (`blocked: <text>`), and those must never overwrite the
    counts. Other header keys take their first occurrence (headers
    precede the body in every record)."""
    header = {}
    body = []
    for raw in path.read_text().splitlines():
        line = raw.rstrip()
        if not line:
            continue
        key, sep, value = line.partition(":")
        k, v = key.strip(), value.strip()
        if sep and k in COUNT_KEYS and v.isdigit():
            header[k] = v
        elif sep and k in HEADER_KEYS and k not in COUNT_KEYS and k not in header:
            header[k] = v
        else:
            body.append(line)
    return header, body


def load_records():
    records = []
    if RECORDS_DIR.is_dir():
        for path in sorted(RECORDS_DIR.glob("*.txt")):
            header, body = parse_record(path)
            run_id = header.get("run-id")
            assert run_id, f"record has no run-id: {path}"
            assert path.stem == run_id, (
                f"record file name {path.name} != its run-id {run_id} "
                "(the file name is the dedupe key — rename or fix the record)"
            )
            records.append((run_id, header, body))
    records.sort(key=lambda r: r[0])
    return records


def run_coord(seq):
    return fmt(RUN_COORD_PREFIX + (seq,))


def render_run(seq, run_id, header, body):
    lines = [
        f"# Deploy telemetry — {run_id}",
        "",
        f"Run-id: {run_id}",
        f"Host: {header.get('host', 'unknown')}",
        f"Source: {header.get('source', 'unknown')}",
    ]
    if header.get("started-utc"):
        lines.append(f"Started: {header['started-utc']} (EE {header.get('started-ee', '?')})")
    if header.get("finished-utc"):
        lines.append(f"Finished: {header['finished-utc']} (EE {header.get('finished-ee', '?')})")
    if header.get("observed-utc"):
        lines.append(f"Observed: {header['observed-utc']} (reconstructed record — see completeness)")
    if header.get("parallel-pool"):
        lines.append(f"Parallel pool: {header['parallel-pool']} (nproc at run start)")
    counts = []
    for key, label in (("steps", "steps"), ("results", "results"),
                       ("failures", "failures"),
                       ("blocked-on-docs", "blocked-on-docs"),
                       ("blocked", "blocked"), ("exit-count", "exit count")):
        if header.get(key) is not None:
            counts.append(f"{label} {header[key]}")
    if counts:
        lines.append("Counts: " + ", ".join(counts))
    if header.get("completeness"):
        lines.append(f"Completeness: {header['completeness']}")
    lines += ["", "Record (verbatim body, in run order):", ""]
    lines += body if body else ["(no step lines captured)"]
    return "\n".join(lines)


def render_home(records):
    lines = [
        "# telemetry.phext — deploy telemetry",
        "",
        "Will's order (2026-11-22): \"ensure telemetry from deploys flows",
        "to telemetry.phext in exo-plan.\"",
        "",
        "The flow: deploy-all.sh (the one-command awsbox deploy roll-up)",
        "emits one plain-text record per run into ~/telemetry-outbox/ on",
        "awsbox, as its final step — best-effort, never gating, never",
        "changing the run's exit code. ~/bin/telemetry-push.sh ships every",
        "pending record to aletheia-core over SSH (dedicated key, the",
        "phdoc push pattern) and deletes a local copy only after the hub",
        "confirms ingest. ~/telemetry-receive.sh on the hub ingests the",
        "records into ~/workspace/phext/telemetry-records/ (one file per",
        "run-id, deduped by run-id), rebuilds this phext with",
        "~/workspace/phext/build_telemetry_phext.py, and lands it here in",
        "wbic16/exo-plan@exo through a dedicated clone — fetch first,",
        "never force, remote head verified after push.",
        "",
        "Coordinate scheme: this Home scroll at 1.1.1/1.1.1/1.1.1; one",
        "scroll per run at 1.1.1/1.1.2/1.1.<n>, n the run's sequence",
        "number in run-id order (run-ids open with a UTC timestamp, so",
        "the order is chronological and a run's coordinate never",
        "changes). The builder documents the scheme in full.",
        "",
        f"Runs recorded: {len(records)}",
    ]
    if records:
        run_id, header, _body = records[-1]
        lines += [
            "",
            f"Latest run: {run_id}",
            f"  host {header.get('host', '?')}, source {header.get('source', '?')}, "
            f"failures {header.get('failures', '?')}, "
            f"blocked-on-docs {header.get('blocked-on-docs', '?')}, "
            f"blocked {header.get('blocked', '?')}, "
            f"exit count {header.get('exit-count', '?')}",
            "",
            "## Index (newest first)",
            "",
        ]
        for seq in range(len(records), 0, -1):
            rid, h, _b = records[seq - 1]
            when = h.get("finished-utc") or h.get("observed-utc") or h.get("started-utc", "?")
            lines.append(
                f"{run_coord(seq)} — {rid} — {when} — "
                f"failures {h.get('failures', '?')}, "
                f"blocked-on-docs {h.get('blocked-on-docs', '?')}, "
                f"blocked {h.get('blocked', '?')} — source: {h.get('source', '?')}"
            )
    return "\n".join(lines)


def build():
    records = load_records()
    scrolls = {HOME_COORD: render_home(records)}
    for seq, (run_id, header, body) in enumerate(records, start=1):
        scrolls[run_coord(seq)] = render_run(seq, run_id, header, body)
    return implode(scrolls), len(records)


def main():
    check = "--check" in sys.argv
    data, n_runs = build()
    digest = hashlib.sha256(data).hexdigest()
    if check:
        current = OUT_PATH.read_bytes() if OUT_PATH.exists() else None
        if current == data:
            print(f"CURRENT: telemetry.phext matches telemetry-records (sha256 {digest})")
            return 0
        print(f"STALE: telemetry.phext differs from telemetry-records (built sha256 {digest})")
        return 1
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("wb", dir=str(OUT_PATH.parent), delete=False) as tf:
        tf.write(data)
        tmp = tf.name
    os.replace(tmp, OUT_PATH)
    print(f"telemetry.phext: {n_runs} runs + home, {len(data)} bytes, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
