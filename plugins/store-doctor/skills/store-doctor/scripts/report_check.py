#!/usr/bin/env python3
"""Check the shape of a finished report before anyone sees it.

Why this exists
  A report can be right in every finding and still go out broken: a finding
  is mentioned that was never written up, a slot from the template is left
  unfilled, or the machine-readable copy says something the text does not.
  These slips are easy to make and hard to see in your own writing. A script
  sees them every time, so the reviewer's attention can go on whether the
  findings are true.

What it checks (the "Shape" lines of references/review.md)
  - all eight parts are there, once each and in order
  - the issue list at the top is short and plain (eight lines at most, no
    IDs or code), Red before Amber, and agrees with the findings through the
    machine-readable copy: every Critical, High and Medium finding covered
    by one line, each line's colour set by its most serious finding, and a
    true count of all the findings
  - the fixed wording in part 6 and the single attribution line in part 8
  - every finding has every field, a Status and a Severity from the lists,
    and the field names are in bold as the format shows
  - every finding ID mentioned anywhere has its own entry in part 4
  - the machine-readable copy parses and agrees with the written findings,
    label for label: where a Status line gives two labels, the copy gives both
  - no text in the machine-readable copy has been cut off part of the way through
  - no slot left unfilled, and nothing that points outside the report
  - on a Mage-OS report, no finding the rulebook says not to raise
  - which shop the text is about (the 'about' block of the result), and,
    when --project is given, that it is the shop in that project folder

What it does not check
  Whether any finding is true, whether the evidence supports it, whether the
  severity is right, whether a secret has slipped in, or how it reads.
  A clean result here does not make a report ready.

What it never does
  No network calls. No writes. It reads the report text it is given, this
  skill's report format guide and topic guides and, for a Mage-OS report,
  the rulebook. With --project it also reads that project's two Composer
  files, and nothing else there, to learn its edition and version.

Use
  python3 scripts/report_check.py --project PROJECT --report PATH
  python3 scripts/report_check.py --project PROJECT < the report text on standard input
  --project may be left out. The 'about' block then still says which shop
  the text describes, but nothing compares it with a folder.

Standard library only.
"""
import argparse
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REFERENCES = os.path.join(HERE, "..", "references")

STATUS_WORDS = ["verified", "inferred", "unavailable"]                   # firmest first
SEVERITY_WORDS = ["critical", "high", "medium", "low", "information"]
HTML_TAGS = {"br", "b", "i", "u", "em", "strong", "sub", "sup", "details", "summary", "kbd", "code", "pre", "p", "div", "span"}
FIELD = r"\*\*%s(?::\*\*|\*\*:)"                                         # '**Status:**' or '**Status**:'
PLAIN_FIELD = r"^(\s*(?:[-*+]\s+)?)(%s):(?=\s|$)"                         # 'Status:' at the start of a line, with no bold marks
CUT_AT_LEAST = 60                                                        # shorter texts often share a length by chance
CUT_TOGETHER = 3                                                         # this many different texts stopping at the longest length
GLANCE_COUNT = r"^Part 4 explains each issue and what to do: (\d+) red, (\d+) amber, (\d+) low-priority and (\d+) notes?\.?$"
GLANCE_MOST_LINES = 8
GLANCE_MOST_WORDS = 25
DOUBT_WORDS = r"\b(may|might|could|cannot|can't|not known|unknown|not confirmed|possibly|appears?|seems?|likely)\b"
SLOT_MARKS = r"\b(\w+_PLACEHOLDER\w*|PLACEHOLDER_\w+|TBD|TBC|XXX+)\b"      # never right in a finished report
SLOT_HINTS = r"\b(PLACEHOLDER|TODO|FIXME)\b"                             # may be quoted from the project's own code
HEADER_SAYS_TOO_MUCH = (r"\b(diagnostician|reviewer role|collector role|could not be asked|(?:was|were) not (?:available|asked)"
                        r"|not available to (?:be asked|choose|decide))\b")   # how the check was run, in the line an owner reads first
DELIVERY_TROUBLE = [
    r"\breport\b[^.\n]{0,80}\b(?:could not|cannot|can't|was not|wasn't|not) (?:be )?saved\b",
    r"\b(?:could not|cannot|can't|unable to|not able to|failed to) (?:save|write)\b[^.\n]{0,60}\b(?:report|file)\b",
    r"\b(?:shape|report) check\b[^.\n]{0,60}\b(?:was not|wasn't|could not be|not) run\b",
]
OUTSIDE_POINTERS = [
    (r"\b(working|draft) copy\b", "a working or draft copy"),
    (r"\b(in|see|from) (the|my) (reply|response|chat|conversation|next message|previous message)\b", "the reply or the conversation"),
    (r"\b(see|listed in|given in|recorded in) the (reviewer|review|run|working)? ?(note|notes|record) (above|below|at the end)\b", "a note or record elsewhere"),
    (r"\b(attached|separate) (file|note|document|sheet)\b", "an attached or separate document"),
]


# ------------------------------------------------------------ the format guide

def read_text(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def fenced_blocks(text):
    """Return (language, body) for each fenced block in a guide."""
    return [(m.group(1).strip().lower(), m.group(2)) for m in re.finditer(r"(?ms)^```([^\n]*)\n(.*?)^```", text)]


def load_format(references=None):
    """Read what a report must look like from the guides, so this script and the guides cannot drift apart."""
    references = references or REFERENCES
    guide = read_text(os.path.join(references, "report-format.md"))
    shape = {"parts": [], "title_prefix": None, "fields": [], "json_keys": [], "finding_keys": [],
             "editions": [], "part6": None, "part8": None, "prefixes": set(), "slots": set(),
             "glance": None, "lights": {}, "glance_none": None}
    for language, body in fenced_blocks(guide):
        shape["slots"].update(squash(slot).lower() for slot in re.findall(r"<([^<>]{2,400})>", body))
        parts = re.findall(r"(?m)^## (\d+)\. (.+?)\s*$", body)
        if language == "markdown" and len(parts) >= 2 and not shape["parts"]:
            shape["parts"] = ["## %s. %s" % part for part in parts]
            glance = re.search(r"(?m)^(## (?!\d)[^<\n]+?)\s*$", body)
            shape["glance"] = glance.group(1) if glance else None
            for mark, light, levels in re.findall(r"(?m)^- (\S+) \*\*(\w+):\*\* <[^<>]*? for one or more ([^<>]+?) findings>", body):
                shape["lights"][light.lower()] = {"mark": mark, "word": light,
                                                   "levels": [word for word in SEVERITY_WORDS if re.search(r"\b%s\b" % word, levels.lower())]}
            title = re.search(r"(?m)^# ([^<\n]+?)\s*<", body)
            shape["title_prefix"] = "# " + title.group(1).strip() if title else None
        fields = re.findall(r"(?m)^- \*\*([^*:]+):\*\*", body)
        if language == "markdown" and fields and not shape["fields"]:
            shape["fields"] = fields
        if language == "json" and not shape["json_keys"]:
            try:
                template = json.loads(body)
            except ValueError:
                continue
            shape["json_keys"] = list(template.keys())
            shape["finding_keys"] = list(template.get("findings", [{}])[0].keys())
            shape["editions"] = [word.strip() for word in str(template.get("edition", "")).strip("<>").split("|") if word.strip()]
    for label, key in (("Fixed wording for part 6", "part6"), ("Attribution line for part 8", "part8"),
                       ("Fixed wording when there is nothing to list", "glance_none")):
        found = re.search(r"\*\*%s\.\*\*[^\n]*\n\s*\n> (.+)" % re.escape(label), guide)
        shape[key] = found.group(1).strip() if found else None
    topics = os.path.join(references, "topics")
    try:
        names = sorted(os.listdir(topics))
    except OSError:
        names = []
    for name in names:
        if name.endswith(".md"):
            shape["prefixes"].update(re.findall(r"`([A-Z]{2,5})-[A-Z0-9][A-Z0-9-]*`", read_text(os.path.join(topics, name))))
    return shape


# ------------------------------------------------------------ reading a report

def squash(text):
    return re.sub(r"\s+", " ", text.replace("\u00a0", " ")).strip()


def split_lines(text):
    """Return a list of (number, line, in_code_block) for the report."""
    out, inside = [], False
    for number, line in enumerate(text.splitlines(), 1):
        fence = line.strip().startswith("```")
        out.append((number, line, inside or fence))
        if fence:
            inside = not inside
    return out


def without_inline_code(line):
    return re.sub(r"`[^`\n]*`", " ", line)


class Report:
    def __init__(self, text, shape):
        self.text, self.shape = text, shape
        self.lines = split_lines(text)
        self.id_pattern = None
        if shape["prefixes"]:
            self.id_pattern = re.compile(r"\b(?:%s)-[A-Z0-9]+(?:-[A-Z0-9]+)*\b" % "|".join(sorted(shape["prefixes"])))
        self.part_starts = {}
        for number, line, in_code in self.lines:
            if not in_code and line.rstrip() in shape["parts"]:
                self.part_starts.setdefault(line.rstrip(), []).append(number)

    def part_of(self, number):
        """Which part a line is in, as 'part 4', or 'before part 1'."""
        best = None
        for index, heading in enumerate(self.shape["parts"], 1):
            for start in self.part_starts.get(heading, [])[:1]:
                if start <= number and (best is None or start > best[0]):
                    best = (start, index)
        return "part %d" % best[1] if best else "before part 1"

    def part_lines(self, index):
        """Lines of one part, without its heading."""
        if index > len(self.shape["parts"]):
            return []
        heading = self.shape["parts"][index - 1]
        starts = self.part_starts.get(heading)
        if not starts:
            return []
        later = [s for h in self.shape["parts"] for s in self.part_starts.get(h, [])[:1] if s > starts[0]]
        end = min(later) if later else len(self.lines) + 1
        return [item for item in self.lines if starts[0] < item[0] < end]

    def ids_in(self, text):
        return self.id_pattern.findall(text) if self.id_pattern else []


def first_word_in(text, words):
    found = re.search(r"\b(%s)\b" % "|".join(words), text.lower())
    return found.group(1) if found else None


def release_number(text):
    """The release number in a version as written, such as '1.2.3-p4' in 'v1.2.3-p4 (from the lock file)'."""
    found = re.search(r"\d+(?:\.\d+)+(?:-p\d+)?", str(text or "").lower())
    return found.group(0) if found else str(text or "").strip().lower().lstrip("v")


# ------------------------------------------------------------ the checks

def cut_off_texts(findings, entries):
    """Texts in the json block that stop part of the way through. Returns (certain, worth a look), each as 'ID field' names.

    Two signs are certain. Several different texts stop at exactly the same length, and none is longer: something cut
    them at that length. Or a text stops in the middle of a word that part 4 writes out in full. An ending that only
    looks odd, such as code marks that open and never close, is passed on for a person to judge.
    """
    def plain(text):
        return re.sub(r"\s+", " ", re.sub(r"[*`]", "", text)).strip()

    texts = []
    for item in findings:
        if isinstance(item, dict):
            for key, value in item.items():
                if isinstance(value, str) and key not in ("id", "status", "severity"):
                    texts.append((str(item.get("id", "")) or "a finding with no ID", key, value))
    cut = []
    for key in [None] + sorted({key for _one, key, _text in texts}):     # first one limit for every text, then a limit for each field
        group = [entry for entry in texts if key is None or entry[1] == key]
        longest = max([len(text) for _one, _key, text in group] or [0])
        at_limit = [entry for entry in group if len(entry[2]) == longest]
        if longest >= CUT_AT_LEAST and len({text for _one, _key, text in at_limit}) >= CUT_TOGETHER:
            cut += [entry for entry in at_limit if entry not in cut]
    for entry in texts:
        one, key, text = entry
        short, whole = plain(text), entries.get(one)
        if entry in cut or not whole or len(short) < 20 or not short[-1].isalnum():
            continue
        written = plain(" ".join([whole["heading"]] + whole["body"]))
        places = [found.end() for found in re.finditer(re.escape(short), written)]
        if places and all(end < len(written) and written[end].isalnum() for end in places):
            cut.append(entry)
    unsure = [entry for entry in texts if entry not in cut and (
        entry[2].count("`") % 2 or re.search(r"(\.\.\.|\u2026|[,(\[{])\s*$", entry[2]))]
    return ["%s %s" % entry[:2] for entry in cut], ["%s %s" % entry[:2] for entry in unsure]


def plain_headline(text):
    """A headline as a reader sees it: no ID in front, no markdown marks, no full stop at the end."""
    text = re.sub(r"[*_`]", "", text)
    return squash(text).rstrip(" .").casefold()


def check_glance(report, shape, order, entries, glance_at, copy, problem, worth_a_look):
    """The issue list: a few short, plain lines at the top. The machine-readable copy says which findings each line covers,
    so the colours and the coverage can be checked against part 4."""
    name = shape["glance"][3:]
    first_part = report.part_starts.get(shape["parts"][0], [None])[0] if shape["parts"] else None
    if not glance_at:
        problem("glance-missing", "top of the report", "There is no '%s' list." % name,
                "Put the list straight after the line under the title, as the report format shows.")
        return
    if len(glance_at) > 1:
        problem("glance-repeated", "lines %s" % ", ".join(str(n) for n in glance_at), "'%s' appears more than once." % name,
                "Keep one list, before part 1.")
    start = glance_at[0]
    if first_part is not None and start > first_part:
        problem("glance-order", "line %d" % start, "The issue list comes after part 1.", "Move it to just after the line under the title.")
    later = [s for heading in shape["parts"] for s in report.part_starts.get(heading, [])[:1] if s > start]
    end = min(later) if later else len(report.lines) + 1
    body = [(n, line) for n, line, code in report.lines if start < n < end and line.strip() and not code]
    rank = list(shape["lights"])
    light_words = "|".join(info["word"] for info in shape["lights"].values())
    pattern = re.compile(r"^\s*[-*+]\s+(?:\S+\s+)?\**(%s)\**:\**\s*(.+?)\s*$" % light_words, re.I)
    level_light = {level: light for light, info in shape["lights"].items() for level in info["levels"]}
    items, count, none_line, extra = [], None, None, []
    for number, line in body:
        found = pattern.match(line)
        if found:
            items.append({"line": number, "light": found.group(1).lower(), "text": found.group(2)})
        elif re.match(GLANCE_COUNT, squash(line)):
            count = (number,) + tuple(int(value) for value in re.match(GLANCE_COUNT, squash(line)).groups())
        elif shape["glance_none"] and squash(re.sub(r"^\s*>\s?", "", line)) == squash(shape["glance_none"]):
            none_line = number
        else:
            extra.append((number, line))
    if extra:
        problem("glance-extra-text", "the issue list, line %d" % extra[0][0],
                "The issue list holds a line that is not a Red or Amber line or the closing count: '%s'." % squash(extra[0][1])[:80],
                "Keep the list to its Red and Amber lines and the closing count. Anything else belongs in part 1.")
    if len(items) > GLANCE_MOST_LINES:
        problem("glance-too-many", "the issue list", "The list has %d lines. It may have %d at most." % (len(items), GLANCE_MOST_LINES),
                "Group findings that share a cause or a fix into one line. The detail stays in part 4.")
    for item in items:
        where = "the issue list, line %d" % item["line"]
        words = len(plain_headline(item["text"]).split())
        if words > GLANCE_MOST_WORDS:
            problem("glance-line-too-long", where, "This line has %d words. A line may have %d at most." % (words, GLANCE_MOST_WORDS),
                    "Say it in one short sentence. The detail is in part 4.")
        if report.ids_in(item["text"]) or "`" in item["text"]:
            problem("glance-jargon", where, "This line holds %s." % ("a finding ID" if report.ids_in(item["text"]) else "code"),
                    "Keep IDs, file names and code for part 4. Say what it means for the shop.")
    colours = [item["light"] for item in items]
    if any(rank.index(a) > rank.index(b) for a, b in zip(colours, colours[1:]) if a in rank and b in rank):
        problem("glance-colour-order", "the issue list", "An Amber line comes before a Red one.", "List the Red lines first, then the Amber ones.")
    wanted = [entry for entry in order if entry["ids"] and level_light.get(entry.get("severity"))]
    groups = copy.get("at_a_glance") if isinstance(copy, dict) else None
    if isinstance(copy, dict) and "at_a_glance" in copy and not isinstance(groups, list):
        problem("glance-copy", "part 7", "'at_a_glance' in the json block is not a list.", "Give one entry for each line of the issue list.")
    if isinstance(groups, list):
        if len(groups) != len(items):
            problem("glance-copy-count", "part 7", "The issue list has %d line%s and 'at_a_glance' has %d entr%s." % (
                len(items), "" if len(items) == 1 else "s", len(groups), "y" if len(groups) == 1 else "ies"),
                    "Give one entry for each line, in the same order.")
        covered = {}
        for item, group in zip(items, groups):
            where = "the issue list, line %d" % item["line"]
            if not isinstance(group, dict):
                problem("glance-copy", "part 7", "An entry in 'at_a_glance' is not an object.", "Give each entry a light, a line and its findings.")
                continue
            if str(group.get("light", "")).lower() != item["light"]:
                problem("glance-copy-differs", where, "This line is %s, but its entry in 'at_a_glance' says '%s'." % (
                    item["light"].capitalize(), group.get("light")), "Make the two agree.")
            if plain_headline(str(group.get("line", ""))) != plain_headline(item["text"]):
                problem("glance-copy-differs", where, "The words of this line differ from its entry in 'at_a_glance'.",
                        "Copy the line's words into the json block as written.")
            values = group.get("findings") if isinstance(group.get("findings"), list) else []
            ids = [one for value in values for one in (report.ids_in(str(value)) or [str(value)])]
            if not ids:
                problem("glance-no-findings", where, "Its entry in 'at_a_glance' names no findings.", "List the IDs of the findings this line covers.")
            serious = []
            for one in ids:
                if one in covered:
                    problem("glance-repeated-finding", where, "%s is covered by more than one line." % one, "Put each finding under one line.")
                covered.setdefault(one, item)
                entry = entries.get(one)
                if entry is None:
                    problem("glance-unknown-finding", where, "%s, named in 'at_a_glance', has no entry in part 4." % one,
                            "Name only findings that are written up in part 4.")
                elif level_light.get(entry.get("severity")) is None:
                    problem("glance-not-red-or-amber", where, "%s is rated %s, so no line covers it." % (
                        one, (entry.get("severity") or "unrated").capitalize()),
                            "Take it out of 'at_a_glance'. Low and Information findings are counted in the closing line instead.")
                else:
                    serious.append((one, entry))
            if serious:
                worst_id, worst = min(serious, key=lambda pair: rank.index(level_light[pair[1]["severity"]]))
                expected = level_light[worst["severity"]]
                if item["light"] != expected:
                    problem("glance-colour", where, "This line is %s, but the most serious finding it covers, %s, is rated %s." % (
                        item["light"].capitalize(), worst_id, worst["severity"].capitalize()),
                            "Use %s for a line whose most serious finding is %s." % (shape["lights"][expected]["word"], " or ".join(
                                level.capitalize() for level in shape["lights"][expected]["levels"])))
                if all("verified" not in (entry.get("status_words") or ["verified"]) for _one, entry in serious) \
                        and not re.search(DOUBT_WORDS, item["text"], re.I):
                    worth_a_look("glance-firmer", where, "Every finding this line covers is Inferred or Unavailable, but the line has no "
                                 "word of doubt such as 'may', 'could' or 'could not be checked'.")
        missing = [entry["ids"][0] for entry in wanted if entry["ids"][0] not in covered]
        if missing:
            problem("glance-missing-finding", "the issue list",
                    "%d finding%s rated Critical, High or Medium %s not covered by any line: %s." % (
                        len(missing), "" if len(missing) == 1 else "s", "is" if len(missing) == 1 else "are",
                        ", ".join(missing[:6]) + (", and more" if len(missing) > 6 else "")),
                    "Add each one to the 'at_a_glance' entry of the line that covers it, or add a line for it.")
    expected = tuple(sum(1 for entry in order if entry.get("severity") in levels) for levels in (
        shape["lights"].get("red", {}).get("levels", []), shape["lights"].get("amber", {}).get("levels", []), ["low"], ["information"]))
    if count is None and order:
        problem("glance-count-missing", "the issue list", "The list has no closing line counting the findings in part 4.",
                "Add the line 'Part 4 explains each issue and what to do: %d red, %d amber, %d low-priority and %d note%s.'" % (
                    expected + ("" if expected[3] == 1 else "s",)))
    elif count is not None and count[1:] != expected:
        problem("glance-count", "the issue list, line %d" % count[0],
                "The closing line counts %d red, %d amber, %d low-priority and %d notes, but part 4 holds %d, %d, %d and %d." % (
                    count[1:] + expected), "Correct the numbers.")
    if not wanted and not none_line and not items:
        problem("glance-none-missing", "the issue list", "Nothing is rated Critical, High or Medium, and the fixed line for an empty list is missing.",
                "Use the fixed wording for an empty list from the report format, as written.")
    if wanted and none_line:
        problem("glance-none-wrong", "the issue list, line %d" % none_line,
                "The list says nothing is red or amber, but part 4 holds %d finding%s rated Critical, High or Medium." % (len(wanted), "" if len(wanted) == 1 else "s"),
                "Take that line out and list the findings.")


def check(text, references=None, data_dir=None, today=None, project=None):
    shape = load_format(references)
    problems, look, could_not = [], [], []

    def problem(name, where, what, fix):
        problems.append({"check": name, "where": where, "what": what, "fix": fix})

    def worth_a_look(name, where, what):
        for item in look:
            if item["check"] == name and item["what"] == what:
                item["times"] = item.get("times", 1) + 1
                if item["times"] <= 6:
                    item["where"] += "; " + where
                return
        look.append({"check": name, "where": where, "what": what})

    for key, label in (("parts", "the eight part headings"), ("fields", "the finding fields"),
                       ("json_keys", "the machine-readable template"), ("part6", "the fixed wording for part 6"),
                       ("part8", "the attribution line"), ("prefixes", "the finding ID prefixes"),
                       ("glance", "the heading of the issue list"), ("lights", "the Red and Amber lines"),
                       ("glance_none", "the fixed wording for an empty issue list")):
        if not shape[key]:
            could_not.append("Could not read %s from the guides, so that check was skipped." % label)

    report = Report(text, shape)
    glance_at = [n for n, line, code in report.lines if shape["glance"] and not code and line.rstrip() == shape["glance"]]

    # 1. The parts
    if shape["title_prefix"] and not any(line.startswith(shape["title_prefix"]) for _n, line, code in report.lines if not code):
        problem("title", "top of the report", "No title line starting '%s'." % shape["title_prefix"],
                "Start the report with the title line from the report format.")
    seen = []
    for heading in shape["parts"]:
        starts = report.part_starts.get(heading, [])
        if not starts:
            problem("part-missing", heading, "This part heading is missing, or is worded differently.",
                    "Use the eight headings exactly as the report format gives them.")
        else:
            seen.append(starts[0])
            if len(starts) > 1:
                problem("part-repeated", "lines %s" % ", ".join(str(s) for s in starts), "'%s' appears more than once." % heading,
                        "Keep one copy of each part.")
    if seen != sorted(seen):
        problem("part-order", "whole report", "The parts are not in order.", "Put the eight parts in the order the report format gives.")

    # 2. Fixed wording
    if shape["part6"] and report.part_starts.get(shape["parts"][5] if len(shape["parts"]) > 5 else ""):
        body = squash(" ".join(re.sub(r"^\s*>\s?", "", line) for _n, line, _c in report.part_lines(6)))
        if squash(shape["part6"]) not in body:
            problem("part-6-wording", "part 6", "The fixed wording is missing or has been changed.",
                    "Use the wording for part 6 from the report format, as written.")
    if shape["part8"] and report.part_starts.get(shape["parts"][7] if len(shape["parts"]) > 7 else ""):
        lines = [squash(re.sub(r"^\s*>\s?", "", line)) for _n, line, _c in report.part_lines(8)]
        lines = [line for line in lines if line]
        if lines.count(squash(shape["part8"])) != 1:
            problem("attribution", "part 8", "The attribution line is missing, changed or repeated.",
                    "Part 8 holds the one attribution line from the report format.")
        extra = [line for line in lines if line != squash(shape["part8"])]
        if extra:
            problem("attribution-extra", "part 8", "Part 8 carries more than the attribution line: '%s'." % extra[0][:80],
                    "Remove it. No contact details, offers or links.")

    # 3. The findings
    entries, order = {}, []
    current = None
    for number, line, in_code in report.part_lines(4):
        if not in_code and line.startswith("### "):
            ids = report.ids_in(line)
            current = {"line": number, "heading": line[4:].strip(), "ids": ids, "body": []}
            order.append(current)
            if not ids:
                problem("entry-without-id", "part 4, line %d" % number, "The entry '%s' has no finding ID." % current["heading"][:70],
                        "Head each finding '### <ID>: <headline>', with the ID from its topic guide.")
            if len(ids) > 1:
                worth_a_look("entry-with-several-ids", "part 4, line %d" % number,
                             "One entry carries %d IDs (%s). The format is one finding to an entry." % (len(ids), ", ".join(ids)))
            for one in ids:
                if one in entries:
                    problem("entry-repeated", "part 4, line %d" % number, "%s has more than one entry." % one, "Keep one entry for each ID.")
                entries.setdefault(one, current)
        elif current is not None:
            current["body"].append(line)
    if report.part_starts.get(shape["parts"][3] if len(shape["parts"]) > 3 else "") and not order:
        worth_a_look("no-findings", "part 4", "Part 4 holds no finding entries.")
    not_bold = []
    for entry in order:
        body = "\n".join(entry["body"])
        missing = [field for field in shape["fields"] if not re.search(FIELD % re.escape(field), body)]
        plain = [field for field in missing if re.search(PLAIN_FIELD % re.escape(field), body, re.M)]
        if plain:
            not_bold.append((entry, plain))
            missing = [field for field in missing if field not in plain]
            for field in plain:                                          # read the entry as it was meant, so one fault is reported once
                body = re.sub(PLAIN_FIELD % re.escape(field), r"\1**\2:**", body, count=1, flags=re.M)
        if missing:
            problem("fields-missing", "part 4, line %d" % entry["line"],
                    "%s lacks: %s." % (entry["ids"][0] if entry["ids"] else "This entry", ", ".join(missing)),
                    "Fill in every field. Where one truly does not apply, write 'Not applicable' and why.")
        status = re.search(FIELD % "Status" + r"(.*)", body)
        severity = re.search(FIELD % "Severity" + r"(.*)", body)
        # A label is written with a capital. 'Unavailable. It can be verified on the server.' carries one label, not two.
        entry["status_words"] = [word for word in STATUS_WORDS if status and re.search(r"\b%s\b" % word.capitalize(), status.group(1))]
        if not entry["status_words"]:
            entry["status_words"] = [word for word in STATUS_WORDS if status and re.search(r"\b%s\b" % word, status.group(1).lower())]
        if status and entry["status_words"]:
            # A label that shows up elsewhere in the entry, less firm than anything on the Status line, is doubt in the wrong place.
            rest = body[:status.start()] + body[status.end():]
            least = max(STATUS_WORDS.index(word) for word in entry["status_words"])
            stray = [word for word in STATUS_WORDS[least + 1:] if re.search(r"\b%s\b" % word.capitalize(), without_inline_code(rest))]
            if stray:
                worth_a_look("status-doubt-elsewhere", "part 4, line %d" % entry["line"],
                             "%s has the Status %s, but the entry also says %s further down. If part of the finding is less firm, "
                             "say so in the Status line." % (entry["ids"][0] if entry["ids"] else "This entry",
                                                             " and ".join(word.capitalize() for word in entry["status_words"]),
                                                             " and ".join(word.capitalize() for word in stray)))
        entry["severity"] = first_word_in(severity.group(1), SEVERITY_WORDS) if severity else None
        if status and not entry["status_words"]:
            problem("status-not-a-label", "part 4, line %d" % entry["line"], "The Status is not Verified, Inferred or Unavailable.",
                    "Use one of the three labels.")
        if severity and not entry["severity"]:
            problem("severity-not-a-level", "part 4, line %d" % entry["line"], "The Severity is not one of the five levels.",
                    "Use Critical, High, Medium, Low or Information.")
    if not_bold:
        first, fields = not_bold[0]
        problem("bold-marks-missing", "part 4, line %d" % first["line"],
                "The field names are there but their bold marks are not, in %d of %d entries. The first is %s: %s." % (
                    len(not_bold), len(order), first["ids"][0] if first["ids"] else "the entry on that line", ", ".join(fields)),
                "Write each field name in bold, as in '- **%s:** ...'. If the text you checked earlier had the marks, hand over that text." % fields[0])

    # 4. Every ID mentioned has an entry
    if report.id_pattern:
        first_mention = {}
        for number, line, in_code in report.lines:
            if in_code:
                continue          # the machine-readable copy has its own check below
            for one in report.ids_in(line):
                first_mention.setdefault(one, number)
        for one, number in sorted(first_mention.items(), key=lambda item: item[1]):
            if one not in entries:
                problem("id-without-entry", "%s, line %d" % (report.part_of(number), number),
                        "%s is mentioned but has no entry in part 4." % one,
                        "Write the finding up in part 4, or take the ID out and say the point in words.")

    # 5. The machine-readable copy
    blocks = [m.group(1) for m in re.finditer(r"(?ms)^```json[^\n]*\n(.*?)^```", text)]
    copy, parsed = None, []
    for body in blocks:
        try:
            parsed.append(json.loads(body))
        except ValueError as error:
            parsed.append(error)
    copies = [item for item in parsed if isinstance(item, dict) and "findings" in item]
    if not blocks:
        problem("copy-missing", "part 7", "There is no fenced json block.", "Add the machine-readable copy at the end of part 7.")
    elif copies:
        copy = copies[-1]
        if len(copies) > 1:
            worth_a_look("copy-repeated", "part 7", "There are %d machine-readable copies. The last one was checked." % len(copies))
    elif isinstance(parsed[-1], ValueError):
        problem("copy-does-not-parse", "part 7", "The json block is not valid JSON (%s)." % str(parsed[-1])[:80],
                "Fix it so that a program can load it.")
    else:
        problem("copy-missing", "part 7", "No json block holds a 'findings' list.", "Add the machine-readable copy at the end of part 7.")
    if isinstance(copy, dict):
        for key in shape["json_keys"]:
            if key not in copy:
                problem("copy-key-missing", "part 7", "The json block has no '%s'." % key, "Use every key in the report format's template.")

        def unfilled(node, path):
            if isinstance(node, dict):
                for key, value in node.items():
                    unfilled(value, path + [str(key)])
            elif isinstance(node, list):
                for index, value in enumerate(node):
                    unfilled(value, path + [str(index)])
            elif isinstance(node, str) and re.match(r"^\s*<[^<>]*>\s*$", node):
                problem("copy-slot-unfilled", "part 7", "'%s' in the json block still holds the template's slot." % ".".join(path),
                        "Fill it in.")
        unfilled(copy, [])
        if shape["editions"] and copy.get("edition") not in shape["editions"] and "edition" in copy:
            problem("copy-edition", "part 7", "The edition in the json block is not one of: %s." % ", ".join(shape["editions"]),
                    "Use one of the listed values.")
        listed = copy.get("findings") if isinstance(copy.get("findings"), list) else []
        in_copy = {}
        for item in listed:
            if not isinstance(item, dict):
                continue
            for key in shape["finding_keys"]:
                if key not in item:
                    problem("copy-finding-key-missing", "part 7", "A finding in the json block has no '%s'." % key,
                            "Give every finding every key in the template.")
            for one in report.ids_in(str(item.get("id", ""))) or [str(item.get("id", ""))]:
                in_copy[one] = item
        cut, unsure = cut_off_texts(listed, entries)
        if cut:
            problem("copy-text-cut-off", "part 7", "%d of the texts in the json block stop part of the way through: %s." % (
                len(cut), "; ".join(cut[:6]) + ("; and more" if len(cut) > 6 else "")),
                    "Write each one out in full. If it is too long, write a shorter sentence. Do not cut texts at a set number of characters.")
        for where in unsure:
            worth_a_look("copy-text-may-be-cut-off", "part 7", "%s in the json block ends as if it was cut off. Read its last words." % where)
        for one in in_copy:
            if one not in entries:
                problem("copy-finding-without-entry", "part 7", "%s is in the json block but has no entry in part 4." % (one or "A finding with no ID"),
                        "Make the json block and part 4 list the same findings.")
        for one in entries:
            if one not in in_copy:
                problem("entry-not-in-copy", "part 7", "%s has an entry in part 4 but is not in the json block." % one,
                        "Make the json block and part 4 list the same findings.")
        if order and len(listed) != len(order):
            problem("copy-count", "part 7", "Part 4 has %d entries and the json block has %d findings." % (len(order), len(listed)),
                    "Make the counts agree.")
        for one, item in in_copy.items():
            entry = entries.get(one)
            if not entry or len(entry["ids"]) != 1:
                continue
            status, severity = str(item.get("status", "")).lower(), str(item.get("severity", "")).lower()
            labels = [word for word in re.split(r"[^a-z]+", status) if word]
            if not labels or any(word not in STATUS_WORDS for word in labels) or len(set(labels)) != len(labels):
                problem("copy-status", "part 7", "%s has the status '%s' in the json block." % (one, item.get("status")),
                        "Use verified, inferred or unavailable, or two of them with a comma where the Status line gives two.")
            elif entry["status_words"] and set(labels) != set(entry["status_words"]):
                problem("copy-status-differs", "part 7", "%s is '%s' in the json block but its Status line says %s." % (
                    one, status, " and ".join(entry["status_words"])),
                        "Give the same labels in both places. Here the json block should say '%s'." % ", ".join(entry["status_words"]))
            if severity not in SEVERITY_WORDS:
                problem("copy-severity", "part 7", "%s has the severity '%s' in the json block." % (one, item.get("severity")),
                        "Use critical, high, medium, low or information.")
            elif entry["severity"] and severity != entry["severity"]:
                problem("copy-severity-differs", "part 7", "%s is '%s' in the json block but its entry says %s." % (
                    one, severity, entry["severity"]), "Make the two agree.")

    # 5b. The issue list at the top, checked against part 4 through the copy
    if shape["glance"] and shape["lights"]:
        check_glance(report, shape, order, entries, glance_at, copy, problem, worth_a_look)

    # 6. Slots left unfilled, and pointers outside the report
    prose = "\n".join("" if in_code else without_inline_code(line) for _n, line, in_code in report.lines)
    for slot in re.finditer(r"<([A-Za-z][^<>]{1,400})>", prose):
        inner = slot.group(1).strip()
        number = prose.count("\n", 0, slot.start()) + 1
        where = "%s, line %d" % (report.part_of(number), number)
        if squash(inner).lower() in shape["slots"]:
            problem("slot-unfilled", where, "'<%s>' is a slot from the report template that was never filled." % squash(inner)[:60], "Fill it in.")
            continue
        word = inner.strip("/").split()[0].lower() if inner.strip("/").split() else ""
        if "\n" in inner or word in HTML_TAGS or re.match(r"^(https?:|mailto:)", inner) or "@" in inner:
            continue
        worth_a_look("angle-brackets", where,
                     "'<%s>' is in angle brackets. If it is a gap, fill it. If it is a stand-in inside a command, leave it and put the command in code marks. Do not replace it with a personal folder path." % inner[:60])
    for number, line, in_code in report.lines:
        if in_code:
            continue
        plain = without_inline_code(line)
        for slot in re.finditer(SLOT_MARKS, plain):
            problem("slot-unfilled", "%s, line %d" % (report.part_of(number), number),
                    "'%s' marks something left to do." % slot.group(1), "Finish it or remove it.")
        for slot in re.finditer(SLOT_HINTS, plain):
            worth_a_look("left-to-do-word", "%s, line %d" % (report.part_of(number), number),
                         "'%s' is here. Fine if it is quoted from the project's own files. If it marks a gap in this report, finish it." % slot.group(1))
        bare = report.id_pattern.sub(" ", plain) if report.id_pattern else plain
        for slot in re.finditer(r"(?<![A-Za-z0-9_-])[A-Z]{3,}(?:-[A-Z]{3,})+(?![A-Za-z0-9_-])", bare):
            worth_a_look("unexplained-capitals", "%s, line %d" % (report.part_of(number), number),
                         "'%s' looks like a slot that was never filled, or a finding ID that no guide names." % slot.group(0))
        for pattern, meaning in OUTSIDE_POINTERS:
            found = re.search(pattern, plain, re.I)
            if found:
                worth_a_look("points-outside", "%s, line %d" % (report.part_of(number), number),
                             "'%s' may send the reader to %s. Nothing comes with the report but the report." % (found.group(0), meaning))
        for pattern in DELIVERY_TROUBLE:
            found = re.search(pattern, plain, re.I)
            if found:
                worth_a_look("delivery-trouble", "%s, line %d" % (report.part_of(number), number),
                             "'%s' may be about how this report was saved or checked. That belongs in your message to the person, "
                             "not in the report. Leave it if it is about the shop's own files." % found.group(0)[:80])
                break
        if report.part_of(number) == "before part 1" and not (glance_at and number > glance_at[0]):
            found = re.search(HEADER_SAYS_TOO_MUCH, plain, re.I)
            if found:
                worth_a_look("header-says-too-much", "top of the report, line %d" % number,
                             "'%s' is in the line under the title, which the shop's owner reads first. Use the header line the model "
                             "check gives. What the person was asked, and this skill's own words for kinds of work, belong in your "
                             "message or in part 7." % found.group(0)[:60])

    # 7. Mage-OS: findings the rulebook says not to raise
    if isinstance(copy, dict) and copy.get("edition") == "mage-os":
        number = re.search(r"\d+\.\d+\.\d+", str(copy.get("version", "")))
        banned = {}
        if not number:
            could_not.append("The json block gives no Mage-OS release number, so the Mage-OS findings were not checked against the rulebook.")
        else:
            try:
                if HERE not in sys.path:
                    sys.path.insert(0, HERE)
                import rulebook  # noqa: E402  (same folder)
                position = rulebook.support_position("mage-os", number.group(0), today or datetime.date.today(), data_dir=data_dir)
                banned = position.get("do_not_raise", {})
            except Exception as error:  # the rulebook is a helper here: never let it stop the shape checks
                could_not.append("Could not ask the rulebook about Mage-OS findings (%s)." % type(error).__name__)
        for one in banned.get("findings", []):
            if one in entries:
                problem("not-for-mage-os", "part 4, line %d" % entries[one]["line"],
                        "%s is raised, but the rulebook says not to raise it for this Mage-OS release. %s" % (
                            one, banned.get("reasons", {}).get(one) or banned.get("why", "")),
                        banned.get("instead", {}).get(one)
                        or ("Fold what it says into the finding the rulebook names for it, or remove it." if one in banned.get("reasons", {})
                            else "Remove the finding and anything in the summary that rests on it."))

    # 8. Which shop this text is about
    about = {}
    title = next((line for _n, line, code in report.lines if not code and shape["title_prefix"] and line.startswith(shape["title_prefix"])), None)
    if title:
        about["title"] = squash(title.lstrip("# "))[:120]
    if isinstance(copy, dict):
        for key in ("project", "edition", "version", "checked_on"):
            if isinstance(copy.get(key), (str, int, float)) and not re.match(r"^\s*<[^<>]*>\s*$", str(copy[key])):
                about[key] = str(copy[key])[:80]
    if project:
        found = None
        try:
            if HERE not in sys.path:
                sys.path.insert(0, HERE)
            import project_facts  # noqa: E402  (same folder)
            found = project_facts.edition_of(project)
        except Exception as error:  # a helper here too: never let it stop the shape checks
            could_not.append("Could not read the project folder to compare it with the report (%s)." % type(error).__name__)
        if found is not None:
            if found.get("id", "unknown") == "unknown" or not found.get("version"):
                could_not.append("The project folder given shows no installed edition and version, so the report could not be compared with it.")
            elif not isinstance(copy, dict) or "edition" not in about or "version" not in about:
                could_not.append("The report's json block gives no edition and version, so it could not be compared with the project folder.")
            else:
                about["project_folder_holds"] = "%s %s" % (found["id"], found["version"])
                same = about["edition"] == found["id"] and release_number(about["version"]) == release_number(found["version"])
                about["is_about_the_project_folder"] = same
                if not same:
                    problem("not-this-shop", "part 7",
                            "The json block says this report is about %s %s, but the project folder holds %s %s." % (
                                about["edition"], about["version"], found["id"], found["version"]),
                            "This text is not the report for this project. If it came from a file, the file may have been replaced by "
                            "another one of the same name. Take your own report text, give it a file name of its own and check it again. "
                            "If it is this shop and only the way the version is written differs, write it in the json block as the lock file gives it.")

    say = ["This checks the shape of the report only. It does not check whether any finding is true."]
    if about.get("edition") and about.get("version"):
        say.append("This text is a report on %s %s%s. If that is not the shop you checked, it is not your report." % (
            about["edition"], about["version"], " (project '%s')" % about["project"] if about.get("project") else ""))
    if problems:
        say.append("Fix each problem, then run this check again. Do not deliver the report until it finds none.")
    else:
        say.append("No shape problems found.")
    if look:
        say.append("Read each 'worth a look' item and decide. These are hints and some will be fine as they are.")
    return {
        "checked": "%d lines, %d findings in part 4" % (len(report.lines), len(order)),
        "about": about,
        "result": "problems-found" if problems else "no-problems-found",
        "problems": problems,
        "worth_a_look": look,
        "could_not_check": could_not,
        "not_checked_here": "Truth of the findings, evidence, severity, dates, secrets, advice and wording. See the review checklist.",
        "say": say,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check the shape of a finished report. Read-only, no network.")
    parser.add_argument("--report", help="Path of the report text. Leave out to read standard input.")
    parser.add_argument("--project", help="The project folder the report is about. The check then confirms the report describes that shop.")
    parser.add_argument("--references", help=argparse.SUPPRESS)
    parser.add_argument("--data-dir", help=argparse.SUPPRESS)
    parser.add_argument("--today", help="Pretend today is this date (YYYY-MM-DD). For tests.")
    args = parser.parse_args(argv)
    try:
        text = read_text(args.report) if args.report and args.report != "-" else sys.stdin.read()
    except (OSError, UnicodeDecodeError) as error:
        json.dump({"result": "could-not-read", "say": ["The report could not be read (%s)." % type(error).__name__]}, sys.stdout, indent=1)
        sys.stdout.write("\n")
        return 2
    if not text.strip():
        json.dump({"result": "could-not-read", "say": ["No report text was given. Pass --report PATH or pipe the text in."]}, sys.stdout, indent=1)
        sys.stdout.write("\n")
        return 2
    today = datetime.datetime.strptime(args.today, "%Y-%m-%d").date() if args.today else None
    json.dump(check(text, args.references, args.data_dir, today, args.project), sys.stdout, indent=1, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
