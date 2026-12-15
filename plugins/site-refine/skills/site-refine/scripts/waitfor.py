#!/usr/bin/env python3
"""waitfor.py - wait inside the turn for background work, instead of ending the turn.

Ending a turn to wait makes the session look stopped to the user. Run this in the foreground
(Bash timeout 600000) and it returns as soon as the work is done, or after --max seconds.

  python3 waitfor.py --file R/jobs/lighthouse.done          # a file appears and stops growing
  python3 waitfor.py --file R/review/review-r2.md --file R/review/review-r2-B.md
  python3 waitfor.py --process lighthouse --process screens.mjs   # none of these still running
  python3 waitfor.py --text "R/selfcheck.log::All checks done"    # a file contains some text
  python3 waitfor.py --gone R/jobs/build.lock                     # a file has gone

All conditions must be met, unless --any. Exit 0 when done; exit 3 when --max (default 540 s)
runs out, saying what is still pending, so call it again; exit 2 on bad arguments.

For a background job, have it leave a marker when it ends:
  (cmd > R/jobs/NAME.log 2>&1; echo $? > R/jobs/NAME.done)   with run_in_background
then:  python3 waitfor.py --file R/jobs/NAME.done
"""
import argparse
import os
import subprocess
import sys
import time

STEP = 3


def ancestors():
    """Our own process and its parents: their command lines contain the patterns too."""
    out = subprocess.run(["ps", "-axo", "pid=,ppid=,command="], capture_output=True, text=True).stdout
    procs = {}
    for line in out.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            procs[int(parts[0])] = (int(parts[1]), parts[2] if len(parts) > 2 else "")
    mine, p = set(), os.getpid()
    while p and p not in mine:
        mine.add(p)
        p = procs.get(p, (0, ""))[0]
    return procs, mine


def running(pattern):
    procs, mine = ancestors()
    return [pid for pid, (_pp, cmd) in procs.items() if pid not in mine and pattern in cmd]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", action="append", default=[], help="wait until this file exists and stops growing")
    ap.add_argument("--gone", action="append", default=[], help="wait until this file no longer exists")
    ap.add_argument("--process", action="append", default=[], help="wait until no process command line contains this")
    ap.add_argument("--text", action="append", default=[], help="FILE::TEXT - wait until FILE contains TEXT")
    ap.add_argument("--any", action="store_true", help="return when any one condition is met")
    ap.add_argument("--max", type=int, default=540, help="seconds to wait before returning (default 540, at most 590)")
    a = ap.parse_args()
    for t in a.text:
        if "::" not in t:
            ap.error("--text needs FILE::TEXT")
    conds = ([("file", f) for f in a.file] + [("gone", f) for f in a.gone] +
             [("process", p) for p in a.process] + [("text", t) for t in a.text])
    if not conds:
        ap.error("give at least one of --file, --gone, --process, --text")
    limit = min(max(a.max, 5), 590)
    sizes = {}
    t0 = time.time()

    def met(kind, val):
        if kind == "file":
            if not os.path.exists(val):
                return False
            s = os.path.getsize(val)
            prev, sizes[val] = sizes.get(val), s
            return prev == s  # same size on two checks in a row: finished writing
        if kind == "gone":
            return not os.path.exists(val)
        if kind == "process":
            return not running(val)
        f, txt = val.split("::", 1)
        try:
            with open(f, errors="replace") as fh:
                return txt in fh.read()
        except OSError:
            return False

    while True:
        state = [(k, v, met(k, v)) for k, v in conds]
        done = any(s for _k, _v, s in state) if a.any else all(s for _k, _v, s in state)
        waited = int(time.time() - t0)
        if done:
            print("Done after %ds: %s" % (waited, "; ".join("%s %s" % (k, v) for k, v, s in state if s)))
            return 0
        if waited >= limit:
            print("Still waiting after %ds for: %s. Carry on with other work or call waitfor.py again; "
                  "don't end the turn." % (waited, "; ".join("%s %s" % (k, v) for k, v, s in state if not s)))
            return 3
        time.sleep(STEP)


if __name__ == "__main__":
    sys.exit(main())
