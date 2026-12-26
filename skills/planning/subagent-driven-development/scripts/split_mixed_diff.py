#!/usr/bin/env python3
"""Split ONE file's uncommitted diff into two class patches (for two commits).

Use when two reviewed changes share a dirty tree/file and the review or the
owner requires separate commits. Never `git stash`/`checkout` to separate them.

  scripts/split_mixed_diff.py --file src/app.py \
      --a-mark 'FEATURE_A_CONST,helper_a' \
      --b-mark 'fix_b_marker,FIX_B_PORT' \
      --out-dir /tmp/split

Writes <out-dir>/class_a.diff and <out-dir>/class_b.diff. Each applies to the
index on its own (`git apply --cached <patch>`), then `git add` that change's
own test files and commit. Exits 2 when a hunk carries markers of BOTH classes
(split manually — never guess); exits 1 on an empty diff.

Markers are identifiers/strings ONLY that change introduces; a neutral hunk
(no marker at all, e.g. a shared comment) goes to --neutral (default the first
class).
"""
import argparse
import os
import subprocess
import sys


def split(diff: str, context: int):
    lines = diff.splitlines(keepends=True)
    try:
        idx = next(i for i, ln in enumerate(lines) if ln.startswith("@@"))
    except StopIteration:
        return None, None, None
    header, hunks, cur = lines[:idx], [], []
    for ln in lines[idx:]:
        if ln.startswith("@@"):
            if cur:
                hunks.append(cur)
            cur = [ln]
        else:
            cur.append(ln)
    if cur:
        hunks.append(cur)
    return header, hunks, None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--a-mark", default="")
    ap.add_argument("--b-mark", default="")
    ap.add_argument("--out-dir", default="/tmp/split")
    ap.add_argument("--neutral", choices=("a", "b"), default="a")
    ap.add_argument("--context", type=int, default=3)
    args = ap.parse_args()

    marks = {
        "a": [m for m in args.a_mark.split(",") if m],
        "b": [m for m in args.b_mark.split(",") if m],
    }
    if not marks["a"] or not marks["b"]:
        sys.exit("need at least one marker per class (--a-mark / --b-mark)")

    diff = subprocess.run(
        ["git", "diff", f"-U{args.context}", "--", args.file],
        capture_output=True, text=True, check=True,
    ).stdout
    if not diff.strip():
        sys.exit("empty diff for " + args.file)

    header, hunks, _ = split(diff, args.context)
    groups = {"a": [], "b": [], "mixed": []}
    for hunk in hunks:
        body = "".join(hunk)
        has = {k: any(m in body for m in marks[k]) for k in ("a", "b")}
        if has["a"] and has["b"]:
            groups["mixed"].append(hunk)
        elif has["b"]:
            groups["b"].append(hunk)
        elif has["a"]:
            groups["a"].append(hunk)
        else:
            groups[args.neutral].append(hunk)

    if groups["mixed"]:
        print("MIXED hunks carry markers of both classes — split manually:",
              file=sys.stderr)
        for hunk in groups["mixed"]:
            print("".join(hunk[:15]), file=sys.stderr)
        return 2

    os.makedirs(args.out_dir, exist_ok=True)
    for key in ("a", "b"):
        path = os.path.join(args.out_dir, "class_%s.diff" % key)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("".join(header))
            for hunk in groups[key]:
                fh.write("".join(hunk))
        print("%s: %s (%d hunks)" % (key, path, len(groups[key])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
