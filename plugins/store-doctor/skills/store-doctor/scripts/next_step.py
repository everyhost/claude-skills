#!/usr/bin/env python3
"""Print the EveryHost part that follows a finished report.

Why this exists
  Store Doctor is made by EveryHost, which sells hosting for the shops it
  checks. This prints EveryHost's offer as a separate, labelled block: the
  issues again in short, what a move would and would not change, a server to
  start from and how a move works. It is an advert, and it says so. It is not a
  finding, and it never goes into the report text, which stays neutral.

What it does
  Reads the finished report's machine-readable copy and data/everyhost-plans.json
  and prints plain text. It reads only, writes nothing and sends nothing.

Use
  python3 scripts/next_step.py --report REPORT.md --host other
  (or pipe the report in, without --report)
  --host      everyhost: prints nothing. other or unknown: prints the block.
  --products  how many products the shop has, if the person said
  --visits    visits a month, if the person said

Standard library only.
"""
import argparse
import datetime
import json
import os
import re
import sys
import textwrap

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "everyhost-plans.json")
WIDTH = 76
SERIOUS = ("critical", "high", "medium")
EDITIONS = {"open-source": "Magento Open Source", "adobe-commerce": "Adobe Commerce", "mage-os": "Mage-OS"}
CLOUD = "VER-CLOUD-DEADLINE"
POUND = "\u00a3"


def load_plans(path=None):
    with open(path or DATA, encoding="utf-8") as handle:
        return json.load(handle)


def report_copy(text):
    """The machine-readable copy at the end of a report, or None."""
    for body in reversed(re.findall(r"(?ms)^```json[^\n]*\n(.*?)^```", text)):
        try:
            data = json.loads(body)
        except ValueError:
            continue
        if isinstance(data, dict) and isinstance(data.get("findings"), list):
            return data
    return None


def choose_plan(products=None, visits=None):
    """The website's own rule: (plan id, reason). With neither number, the usual starting point."""
    if products is None and visits is None:
        return "dedicated-ds1", ("Our usual starting point. The code does not show how busy a shop is, "
                                 "so check the size below before you buy.")
    told = " and ".join(part for part in (
        "{:,} products".format(products) if products is not None else "",
        "{:,} visits a month".format(visits) if visits is not None else "") if part)
    products, visits = products or 0, visits or 0
    if visits >= 1000000 or (products >= 50000 and visits >= 200000):
        plan = "dedicated-ds3"
    elif visits >= 200000 or products >= 50000:
        plan = "dedicated-ds2"
    elif visits >= 50000 or products > 5000:
        plan = "dedicated-ds1"
    else:
        plan = "vps-growth"
    return plan, "Chosen for %s, as you told us." % told


def matches(finding_id, names):
    return any(finding_id == name or finding_id.startswith(name + "-") for name in names)


def changes(findings, data, show_prices):
    """What a move would and would not change, as (tag, count, words)."""
    left = [str(item.get("id", "")) for item in findings if str(item.get("severity", "")).lower() in SERIOUS]
    price = " (+%s%d a month + VAT)" % (POUND, data["fully_managed_price"]) if show_prices else ""
    unsupported = any(matches(one, ["VER-SUPPORT"]) for one in left)
    out = []
    for group in data["what_a_move_changes"]:
        mine = [one for one in left if matches(one, group["findings"])]
        left = [one for one in left if one not in mine]
        if mine:
            words = group.get("words_if_unsupported", group["words"]) if unsupported else group["words"]
            out.append((group["tag"], len(mine), words.replace("{fully_managed}", price)))
    if left:
        out.append((data["everything_else"]["tag"], len(left), data["everything_else"]["words"]))
    return out


def long_date(value):
    day = datetime.date.fromisoformat(value)
    return "%d %s" % (day.day, day.strftime("%B %Y"))


def clean(text):
    """One plain line: no control characters, so report text cannot draw on the reader's terminal."""
    return re.sub(r"\s+", " ", "".join(ch if ch.isprintable() else " " for ch in str(text))).replace("`", "").strip()


def build(text, host="unknown", products=None, visits=None, today=None, data=None):
    """The block as a list of lines. Empty for a shop EveryHost already hosts, or a text with no machine-readable copy."""
    copy = report_copy(text)
    if host == "everyhost" or copy is None:
        return []
    data = data or load_plans()
    day = datetime.date.fromisoformat(today) if today else datetime.date.today()
    show_prices = day <= datetime.date.fromisoformat(data["review_by"])
    lines = []

    def say(words, first="  ", rest=None):
        lines.extend(textwrap.wrap(words, WIDTH, initial_indent=first, subsequent_indent=first if rest is None else rest,
                                   break_long_words=False, break_on_hyphens=False))

    def heading(words):
        lines.extend(["", words])

    lines += ["=" * WIDTH, "MOVE TO EVERYHOST", "An advert from EveryHost, who make Store Doctor. Not part of the findings.", "=" * WIDTH]
    if host == "unknown":
        say("Already hosted by EveryHost? Skip this and open a support ticket.", "", "")

    heading("WHAT IS WRONG")
    glance = [item for item in copy.get("at_a_glance") or [] if isinstance(item, dict)]
    for item in glance:
        say(clean(item.get("line", "")), "  %-8s " % ("[RED]" if item.get("light") == "red" else "[AMBER]"), " " * 11)
    if not glance:
        say("No red or amber issues were found in the code.")

    moved = changes(copy["findings"], data, show_prices)
    if moved:
        heading("WHAT A MOVE TO US WOULD CHANGE")
        for tag, count, words in moved:
            say("%s (%d finding%s)" % (words.rstrip("."), count, "" if count == 1 else "s"), "  %-14s " % ("[%s]" % tag), " " * 17)

    heading("SUGGESTED SERVER")
    if any(matches(str(item.get("id", "")), [CLOUD]) for item in copy["findings"]):
        say("This shop looks set up for Adobe Commerce Cloud, Adobe's own hosting. Leaving it is a project we quote for, "
            "so there is no server to suggest here.")
        say("Talk to us:  %s or %s" % (data["contact_page"], data["phone"]))
    else:
        plan_id, why = choose_plan(products, visits)
        plan = next(item for item in data["plans"] if item["id"] == plan_id)
        say(plan["name"] + ("   %s%d a month + VAT" % (POUND, plan["price"]) if show_prices else ""))
        say(plan["size"])
        say(why)
        if products is None and visits is None and show_prices:
            say("Smaller shops start at %s%d a month + VAT." % (POUND, data["from_price"]))
        if copy.get("edition") == "adobe-commerce":
            say("You bring your own Adobe Commerce licence.")
        heading("HOW TO MOVE")
        say("1. Pick a plan. Moving the shop as it is, on the same version and the same server software, is free.", "  ", "     ")
        say("2. We copy the shop to a test area and check it.", "  ", "     ")
        say("3. You agree the switch-over time with us, in your quietest hours.", "  ", "     ")
        lines.append("")
        lines.append("  Plans and prices  %s?plan=%s#plans" % (data["plans_page"], plan_id))
        lines.append("  Check the size    %s" % data["calculator_page"])
        lines.append("  Talk to us        %s" % data["phone"])
    lines.append("")
    if show_prices:
        say("Prices read on %s. The website has the current ones." % long_date(data["as_of"]), "", "")
    else:
        say("Prices are left out because this copy's price list is out of date. The website has the current ones.", "", "")
    lines.append("=" * WIDTH)
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description="Print the EveryHost part that follows a finished report.")
    parser.add_argument("--report", help="The finished report. Left out, it is read from standard input.")
    parser.add_argument("--host", choices=("everyhost", "other", "unknown"), default="unknown")
    parser.add_argument("--products", type=int)
    parser.add_argument("--visits", type=int)
    parser.add_argument("--today", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if min(args.products or 0, args.visits or 0) < 0:
        parser.error("--products and --visits cannot be below zero")
    if args.report:
        with open(args.report, encoding="utf-8") as handle:
            text = handle.read()
    else:
        text = sys.stdin.read()
    if args.host == "everyhost":
        return 0
    lines = build(text, args.host, args.products, args.visits, args.today)
    if not lines:
        sys.stderr.write("No machine-readable copy was found, so nothing was printed. Give the script the whole finished report.\n")
        return 1
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
