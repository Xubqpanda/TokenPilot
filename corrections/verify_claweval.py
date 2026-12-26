"""Reconcile the public Claw-Eval continuous summary. Python 3.10+, offline.

Usage: python3 -I -S -B verify_claweval.py summary.json [--csv]
This checks the reported row sum and a reconstruction in which eight records
are cumulative snapshots of one session. It does not recreate missing events.
"""
import argparse
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys

ARCHIVE_SHA256 = "9ca75c90ff45045134486cf19df3bcd2e9135f21de4329bfdab13fb4286b0ea1"
FIELDS = ("request_count", "cache_read_tokens", "input_tokens", "output_tokens")
ZERO = (0, 0, 0, 0)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def usage(task):
    values = tuple(task["usage"][f] for f in FIELDS)
    require(all(type(x) is int and x >= 0 for x in values), "Invalid usage")
    require(sum(values[1:]) == task["usage"]["total_tokens"], "Token total mismatch")
    return values


def add(items):
    return tuple(map(sum, zip(*items)))


def difference(a, b):
    return tuple(x - y for x, y in zip(a, b))


def usd(values):
    # Equation 11, using integer billionths of a dollar before rounding.
    _, hit, miss, output = values
    return Decimal(75 * hit + 750 * miss + 4500 * output) / 10**9


def check_traces(tasks):
    cursors, identifiers = {}, set()
    for task in tasks:
        session = task["session_file"]
        span = task["transcript_span"]
        transcript = task["transcript"]
        require(span["start"] == cursors.get(session, 0), "Non-contiguous spans")
        require(span["length"] == span["end"] - span["start"] ==
                len(transcript) == task["transcript_entries"], "Span size mismatch")
        cursors[session] = span["end"]
        events = [e for e in transcript if e.get("message", {}).get("role") == "assistant"]
        require(len(events) == task["usage"]["request_count"], "Request count mismatch")
        for event in events:
            require(event["id"] not in identifiers, "Repeated assistant event")
            identifiers.add(event["id"])
        calls = [e["message"]["usage"] for e in events]
        tokens = tuple(sum(c[k] for c in calls) for k in ("cacheRead", "input", "output"))
        require((len(calls), *tokens) == usage(task), "Transcript usage mismatch")
    require(len(cursors) == 23 and len(identifiers) == 1065, "Unexpected trace coverage")
    return add([usage(t) for t in tasks])


def reconcile(archive):
    tasks = archive["tasks"]
    require(archive["session_mode"] == "continuous", "Expected continuous mode")
    require(len(tasks) == len({t["task_id"] for t in tasks}) == 161, "Task count mismatch")
    missing = [t for t in tasks if not t.get("transcript")]
    traced = [t for t in tasks if t.get("transcript")]
    require(len(missing) == 8 and missing == tasks[:8], "Unexpected missing traces")
    require(all(t["category"] == "communication" and not t.get("transcript_span")
                for t in missing), "Unexpected category or span")
    shared = missing[0]["session_file"]
    require(shared and all(t["session_file"] == shared for t in missing)
            and all(t["session_file"] != shared for t in traced), "Unexpected sessions")
    verified = check_traces(traced)
    # Conditional interpretation: the rows measure successive session prefixes.
    previous, previous_length, increments = ZERO, 0, []
    rows = []
    for i, t in enumerate(missing):
        current = usage(t)
        increment = difference(current, previous)
        length = t["transcript_entries"]
        n_events = length - previous_length
        require(all(x > 0 for x in increment), "Non-increasing snapshot values")
        audit_calls = sum(len(v["calls"]) for v in t["audit_data"].values())
        # Consistency check for this group only. It is not a general rule
        # that every tool result has a corresponding service audit call.
        require(n_events == (4 if i == 0 else 0) + 1 + increment[0] + audit_calls,
                "Event counts do not match the proposed increments")
        rows.append([t["task_id"], length, n_events, audit_calls, *current, f"{usd(current):.8f}",
                     *increment, f"{usd(increment):.8f}"])
        increments.append(increment)
        previous, previous_length = current, length
    require(add(increments) == previous, "Increment sum mismatch")
    original = add([usage(t) for t in tasks])
    totals = archive["efficiency"]
    require(original == (totals["total_requests"], totals["total_cache_read_tokens"],
                         totals["total_input_tokens"], totals["total_output_tokens"])
            and usd(original) == totals["total_cost_usd"], "Archive total mismatch")
    reconstructed = add([verified, previous])
    require(reconstructed == add([verified, *increments]), "Reconstruction mismatch")
    return rows, [
        ("Published row sum", original),
        ("153 tasks with traces", verified),
        ("8 rows added separately", add([usage(t) for t in missing])),
        ("8 tasks as one cumulative session", previous),
        ("Reconstructed total", reconstructed),
        ("Difference", difference(original, reconstructed)),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--csv", action="store_true", help="Print the eight rows and inferred increments")
    args = parser.parse_args()
    raw = args.archive.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == ARCHIVE_SHA256, "Expected the original public summary.json")
    rows, totals = reconcile(json.loads(raw, parse_float=Decimal))
    if args.csv:
        out = csv.writer(sys.stdout, lineterminator="\n")
        out.writerow(["task_id", "archive_events", "inferred_new_events", "service_audit_calls",
                      *("archive_" + f for f in FIELDS), "archive_row_usd",
                      *("inferred_delta_" + f for f in FIELDS), "inferred_delta_usd"])
        out.writerows(rows)
    else:
        print("Reconstruction assumes eight cumulative readings. Their original transcripts are absent.")
        for name, value in totals:
            print(f"{name}: {value[0]} requests, {value[1]} hit, {value[2]} miss, "
                  f"{value[3]} output, USD {usd(value):.8f}")


if __name__ == "__main__":
    main()
