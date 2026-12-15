#!/usr/bin/env python3
"""runguard.py - keeps a site-refine run going until its report is ready.

When a run ends its turn to wait for something, the user sees the session as stopped and has to
type "carry on". The guard stops that: a Stop hook (it comes with the plugin; see the README) runs
`runguard.py hook` whenever a session tries to end its turn. If that session started a run that
hasn't finished, the hook refuses, and the session carries on with the next stage instead.

  python3 runguard.py start  --dir R --skill site-refine     # Stage 0, after scope.json
  python3 runguard.py finish --dir R                         # after the report is built and sent
  python3 runguard.py pause  --dir R --reason "the user asked to stop"
  python3 runguard.py status
  python3 runguard.py hook                                   # called by the Stop hook (JSON on stdin)

Only the session that ran `start` is held (it is recorded from CLAUDE_CODE_SESSION_ID).
`finish` lifts the guard only once the report exists. Safety valves: the guard lets go by itself
if the session tries to stop 6 times in a row with nothing new written in the run folder (it is
stuck, not busy), or if the run is more than 36 hours old; either way it says why in
RUN-GUARD.txt in the run folder and tells the user. Esc in the app still interrupts as normal.
"""
import argparse
import datetime
import hashlib
import json
import os
import sys
import time

REG = os.environ.get("RUNGUARD_REG") or os.path.expanduser("~/.claude/run-guard")  # override for tests only
HERE = os.path.dirname(os.path.abspath(__file__))
REPORTS = {"site-refine": ["handover/report.html"]}
MAX_STUCK_BLOCKS = 6
MAX_AGE_H = 36


def rid(d):
    return hashlib.sha1(os.path.abspath(d).encode()).hexdigest()[:10]


def entry_path(i):
    return os.path.join(REG, i + ".json")


def load(p):
    try:
        with open(p) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def save(p, d):
    os.makedirs(REG, exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f, indent=1)
    os.replace(tmp, p)


def stamp():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def note(R, text):
    try:
        with open(os.path.join(R, "RUN-GUARD.txt"), "a") as f:
            f.write("%s  %s\n" % (stamp(), text))
    except OSError:
        pass


def missing_reports(e):
    out = []
    for r in e["report"]:
        p = os.path.join(e["dir"], r)
        if not os.path.exists(p) or os.path.getmtime(p) < e["started_ts"]:
            out.append(r)
    return out


def latest_change(root, budget=3.0, cap=60000):
    """Newest modification time of any file under root (time- and count-limited)."""
    newest, n, t0 = 0.0, 0, time.time()
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in ("node_modules", ".git")]
        for f in fns:
            n += 1
            if n > cap or time.time() - t0 > budget:
                return newest
            try:
                newest = max(newest, os.stat(os.path.join(dp, f)).st_mtime)
            except OSError:
                pass
    return newest


def start(a):
    R = os.path.abspath(a.dir)
    if not os.path.isdir(R):
        sys.exit("No such folder: %s" % R)
    sess = a.session or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    i = rid(R)
    e = {"id": i, "dir": R, "skill": a.skill, "session": sess,
         "report": a.report or REPORTS.get(a.skill, ["report.html"]),
         "started": stamp(), "started_ts": time.time(), "blocks": []}
    old = load(entry_path(i))
    if old and not a.restart:  # same run picked up again (after a summary): keep its start time
        e["started"], e["started_ts"] = old.get("started", e["started"]), old.get("started_ts", e["started_ts"])
    save(entry_path(i), e)
    note(R, "guard on (%s, session %s)" % (a.skill, sess or "claimed at first stop"))
    print("RUNGUARD %s ON: this session can't end its turn until %s is built and "
          "`runguard.py finish --dir %s` has run." % (i, " and ".join(e["report"]), R))


def finish(a):
    R = os.path.abspath(a.dir)
    p = entry_path(rid(R))
    e = load(p)
    if not e:
        print("No guard on %s (already finished or paused)." % R)
        return
    miss = missing_reports(e)
    if miss:
        sys.exit("Not finished: %s not built yet in %s. Build the report first." % (", ".join(miss), R))
    os.remove(p)
    note(R, "finished: report ready, guard lifted")
    print("Guard lifted: the run is finished. You can end the turn after the hand-over message.")


def pause(a):
    R = os.path.abspath(a.dir)
    p = entry_path(rid(R))
    if os.path.exists(p):
        os.remove(p)
    note(R, "paused: %s" % a.reason)
    print("Guard lifted (paused: %s). To resume later: runguard.py start --dir %s --skill ..." % (a.reason, R))


def status(_a):
    if not os.path.isdir(REG) or not [f for f in os.listdir(REG) if f.endswith(".json")]:
        print("No runs held.")
        return
    for f in sorted(os.listdir(REG)):
        e = load(os.path.join(REG, f)) if f.endswith(".json") else None
        if e:
            print("%s  %s  %s  session %s  started %s  stops refused %d  report missing: %s" % (
                e["id"], e["skill"], e["dir"], e.get("session") or "-", e["started"],
                len(e.get("blocks", [])), ", ".join(missing_reports(e)) or "none"))


def token_in(transcript, token, tail=8 << 20):
    try:
        with open(transcript, "rb") as f:
            f.seek(max(0, os.path.getsize(transcript) - tail))
            return token.encode() in f.read()
    except OSError:
        return False


def reason(e, miss):
    R, S = e["dir"], HERE
    if miss:
        where = "the report (%s) isn't built yet" % ", ".join(os.path.join(R, m) for m in miss)
        nxt = "Carry on now with the next stage (read %s/RUN.md if you're unsure where you are)." % R
    else:
        where = "the report is built but the hand-over isn't finished"
        nxt = ("Finish the hand-over now (read the report through, send it with SendUserFile, push "
               "notification), then run: python3 %s/runguard.py finish --dir \"%s\" and write the closing message." % (S, R))
    return (
        "Run guard: the %s run in %s is not finished: %s. Do not end your turn and do not ask the user anything: "
        "they have been told it runs on its own, and any stop looks to them like it wants them to say carry on. %s "
        "If you are waiting for a background job or a subagent, wait inside the turn: "
        "python3 %s/waitfor.py --file <file it will write> (or --process <part of its command>), Bash timeout 600000; "
        "call it again if it says still waiting. The guard lifts when `python3 %s/runguard.py finish --dir \"%s\"` "
        "succeeds after the report is built. Only if the user's own latest message asked you to stop or pause, run "
        "`python3 %s/runguard.py pause --dir \"%s\" --reason \"<their words>\"` and then end the turn."
        % (e["skill"], R, where, nxt, S, S, R, S, R))


def hook(_a):
    try:
        inp = json.load(sys.stdin)
    except ValueError:
        return
    sid, tp = inp.get("session_id") or "", inp.get("transcript_path") or ""
    if not sid or not os.path.isdir(REG):
        return
    for f in sorted(os.listdir(REG)):
        if not f.endswith(".json"):
            continue
        p = os.path.join(REG, f)
        e = load(p)
        if not e:
            continue
        if e.get("session"):
            if e["session"] != sid:
                continue
        elif token_in(tp, "RUNGUARD %s ON" % e["id"]):
            e["session"] = sid
        else:
            continue
        R = e["dir"]
        if not os.path.isdir(R):
            os.remove(p)
            continue
        now = time.time()
        if now - e["started_ts"] > MAX_AGE_H * 3600:
            os.remove(p)
            note(R, "guard let go: run older than %d hours" % MAX_AGE_H)
            print(json.dumps({"systemMessage": "Run guard let go of the %s run in %s: it is over %d hours old."
                                               % (e["skill"], R, MAX_AGE_H)}))
            return
        blocks = [b for b in e.get("blocks", []) if now - b < 6 * 3600]
        last = latest_change(R)
        stuck = [b for b in blocks if b > last]
        if len(stuck) >= MAX_STUCK_BLOCKS:
            os.remove(p)
            note(R, "guard let go: the session tried to stop %d times in a row with nothing new written; "
                    "it looks stuck, not busy" % len(stuck))
            print(json.dumps({"systemMessage": "Run guard let go of the %s run in %s: it tried to stop %d times in a "
                                               "row without doing any new work, so it looks stuck. See RUN.md and "
                                               "RUN-GUARD.txt there." % (e["skill"], R, len(stuck))}))
            return
        blocks.append(now)
        e["blocks"] = blocks[-50:]
        save(p, e)
        print(json.dumps({"decision": "block", "reason": reason(e, missing_reports(e))}))
        return


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("--dir", required=True)
    s.add_argument("--skill", required=True, help="site-refine")
    s.add_argument("--report", action="append", help="report file(s) relative to --dir (default by skill)")
    s.add_argument("--session", help="session id (default: this session's)")
    s.add_argument("--restart", action="store_true", help="count the run as starting now")
    s.set_defaults(fn=start)
    s = sub.add_parser("finish")
    s.add_argument("--dir", required=True)
    s.set_defaults(fn=finish)
    s = sub.add_parser("pause")
    s.add_argument("--dir", required=True)
    s.add_argument("--reason", required=True)
    s.set_defaults(fn=pause)
    sub.add_parser("status").set_defaults(fn=status)
    sub.add_parser("hook").set_defaults(fn=hook)
    a = ap.parse_args()
    if a.cmd == "hook":
        try:
            hook(a)
        except Exception as ex:  # a broken guard must never trap a session
            print(json.dumps({"systemMessage": "Run guard error (ignored): %s" % ex}))
        return
    a.fn(a)


if __name__ == "__main__":
    main()
