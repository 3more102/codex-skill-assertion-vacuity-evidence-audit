#!/usr/bin/env python3
"""Read-only audit of explicit finite assertion implication evidence."""
import argparse
import json
import os
import re
import stat
import sys

MAX_BYTES = 1 << 20
MAX_ROWS = 10_000
CLAIMS = ("samples", "opportunities", "passed", "failed", "unknown", "inactive", "vacuity")
VACUITY = {"zero_samples", "nonvacuous", "indeterminate", "vacuous"}
SEVERITY = {"PASS": 0, "REVIEW": 1, "FAIL": 2}
EXIT = {"PASS": 0, "FAIL": 1, "REVIEW": 2}


class Invalid(ValueError):
    pass


def fingerprint(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def read_stable(path):
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_NONBLOCK"):
        raise Invalid("POSIX no-follow/nonblocking reads required")
    before = os.lstat(path)
    if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES:
        raise Invalid("not a bounded regular file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        opened = os.fstat(fd)
        if fingerprint(before) != fingerprint(opened):
            raise Invalid("file changed before open")
        chunks = []
        remaining = MAX_BYTES + 1
        while remaining:
            chunk = os.read(fd, min(remaining, 65536))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
        after = os.fstat(fd)
        final = os.lstat(path)
        if (fingerprint(opened) != fingerprint(after) or
                fingerprint(after) != fingerprint(final) or len(data) != opened.st_size):
            raise Invalid("file changed during read")
        if len(data) > MAX_BYTES:
            raise Invalid("oversized file")
        return data
    finally:
        os.close(fd)


def unique_pairs(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise Invalid(f"duplicate key: {k!r}")
        result[k] = v
    return result


def parse_int(s):
    if len(s) > 7:
        raise Invalid("integer token too large")
    return int(s)


def forbidden(s):
    raise Invalid(f"unsupported JSON numeric token: {s[:32]!r}")


def decode(data):
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique_pairs,
                          parse_int=parse_int, parse_float=forbidden, parse_constant=forbidden)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as e:
        raise Invalid("invalid UTF-8/JSON structure") from e


def exact(obj, required, optional=()):
    if type(obj) is not dict or not set(required) <= obj.keys() <= set(required) | set(optional):
        raise Invalid("object fields do not match schema")


def audit(document):
    exact(document, ("schema_version", "properties"))
    if type(document["schema_version"]) is not int or document["schema_version"] != 1:
        raise Invalid("schema_version must be integer 1")
    properties = document["properties"]
    if type(properties) is not list or not 1 <= len(properties) <= 128:
        raise Invalid("properties must contain 1–128 entries")
    seen = set()
    total = 0
    reports = []
    for prop in properties:
        exact(prop, ("id", "require_nonvacuous", "samples"), ("claims",))
        ident, require, samples = prop["id"], prop["require_nonvacuous"], prop["samples"]
        if type(ident) is not str or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.:-]{0,95}", ident) or ident in seen:
            raise Invalid("invalid or duplicate property id")
        seen.add(ident)
        if type(require) is not bool or type(samples) is not list:
            raise Invalid("invalid requirement or samples type")
        total += len(samples)
        if total > MAX_ROWS:
            raise Invalid("too many samples")
        claims = prop.get("claims", {})
        exact(claims, (), CLAIMS)
        for key, value in claims.items():
            if key == "vacuity":
                if type(value) is not str or value not in VACUITY:
                    raise Invalid("invalid vacuity claim")
            elif type(value) is not int or not 0 <= value <= MAX_ROWS:
                raise Invalid("invalid count claim")
        counts = dict(samples=len(samples), opportunities=0, passed=0, failed=0, unknown=0, inactive=0)
        unknown_a = 0
        for row in samples:
            exact(row, ("antecedent", "consequent"))
            a, c = row["antecedent"], row["consequent"]
            if any(x is not None and type(x) is not bool for x in (a, c)):
                raise Invalid("sample values must be Boolean or null")
            if a is True:
                counts["opportunities"] += 1
                counts["passed" if c is True else "failed" if c is False else "unknown"] += 1
            elif a is False:
                counts["inactive"] += 1
            else:
                unknown_a += 1
                counts["unknown"] += 1
        vacuity = ("zero_samples" if not samples else "nonvacuous" if counts["opportunities"]
                   else "indeterminate" if unknown_a else "vacuous")
        counts["vacuity"] = vacuity
        missing = [k for k in CLAIMS if k not in claims]
        contradictions = [{"field": k, "claimed": claims[k], "observed": counts[k]}
                          for k in CLAIMS if k in claims and claims[k] != counts[k]]
        fail = []
        review = []
        if counts["failed"]:
            fail.append("known_failed_observation")
        if contradictions:
            fail.append("contradicted_claim")
        if require and vacuity in ("zero_samples", "vacuous"):
            fail.append("required_opportunity_absent")
        if require and vacuity == "indeterminate":
            review.append("required_opportunity_indeterminate")
        if missing:
            review.append("missing_claims")
        if counts["unknown"]:
            review.append("unknown_observations")
        if vacuity == "zero_samples":
            review.append("zero_samples")
        status = "FAIL" if fail else "REVIEW" if review else "PASS"
        reports.append(dict(id=ident, require_nonvacuous=require, counts=counts, missing_claims=missing,
                            contradictions=contradictions, fail_reasons=fail, review_reasons=review, status=status))
    status = max((p["status"] for p in reports), key=SEVERITY.get)
    return dict(schema_version=1, status=status, properties=reports)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence")
    args = parser.parse_args()
    try:
        result = audit(decode(read_stable(args.evidence)))
    except (Invalid, OSError) as e:
        print(json.dumps({"status": "INVALID", "error": str(e)}, ensure_ascii=True, sort_keys=True))
        return 3
    print(json.dumps(result, ensure_ascii=True, indent=2, sort_keys=True))
    return EXIT[result["status"]]


if __name__ == "__main__":
    sys.exit(main())
