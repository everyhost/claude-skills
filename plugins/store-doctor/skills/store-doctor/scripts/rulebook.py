#!/usr/bin/env python3
"""Read the dated rulebook and do the date and version arithmetic in code.

Why this exists
  Support dates, "latest patch" numbers and model names go out of date.
  They live in the data folder, each with a "checked on" date. This script
  reads them so that nothing is worked out from memory, and so that stale
  data is always announced.

What it never does
  No network calls. No writes. It reads the data folder and, for "assess",
  the same project files that project_facts.py reads.

Commands
  status                      How old is the rulebook? Is it stale?
  support                     Support and patch position for one version.
  requirements                Adobe's requirements for a line, and makers' dates.
  assess --project PATH       Everything above, for a project folder.
  model-check --model NAME    Is this AI model at the level this skill is designed for?

Every command accepts --today YYYY-MM-DD (used by the tests).
Standard library only.
"""
import argparse
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "..", "data")
MAX_AGE_DAYS = 45
DATA_FILES = ["magento-releases.json", "security-patches.json", "system-requirements.json",
              "mage-os.json", "model-guide.json"]


def load(name, data_dir=None):
    with open(os.path.join(data_dir or DATA_DIR, name), encoding="utf-8") as handle:
        return json.load(handle)


def to_date(text):
    return datetime.date.fromisoformat(text)


def get_today(args):
    return to_date(args.today) if getattr(args, "today", None) else datetime.date.today()


def nice(date):
    return "%d %s %d" % (date.day, date.strftime("%B"), date.year)


def number_tuple(text):
    """'103.6.2' -> (103, 6, 2). Returns None for branch names such as dev-main."""
    text = str(text).strip().lstrip("vV")
    if not text or text.startswith("dev-") or text.endswith("-dev"):
        return None
    head = re.match(r"^\d+(?:\.\d+)*", text)
    if not head:
        return None
    return tuple(int(part) for part in head.group(0).split("."))


def parse_magento_version(text):
    match = re.match(r"^v?(\d+\.\d+\.\d+)(?:-p(\d+))?(?:-(alpha|beta|rc)(\d*))?", str(text).strip(), re.I)
    if not match:
        return None
    return {
        "line": match.group(1),
        "patch": int(match.group(2)) if match.group(2) else 0,
        "pre_release": (match.group(3) or "").lower() or None,
        "text": str(text).strip().lstrip("vV"),
    }


# ---------------------------------------------------------------- status

def freshness(today, data_dir=None):
    files, any_stale = [], False
    for name in DATA_FILES:
        try:
            data = load(name, data_dir)
        except (OSError, ValueError) as error:
            files.append({"file": name, "problem": "could not be read: %s" % error.__class__.__name__, "stale": True})
            any_stale = True
            continue
        as_of = to_date(data["as_of"])
        review_by = to_date(data["review_by"])
        age = (today - as_of).days
        reasons = []
        if today > review_by:
            reasons.append("its review date (%s) has passed" % nice(review_by))
        if age > MAX_AGE_DAYS:
            reasons.append("it is %d days old" % age)
        entry = {"file": name, "checked_on": data["as_of"], "age_days": age,
                 "review_by": data["review_by"], "stale": bool(reasons), "why": reasons}
        if data.get("status"):
            entry["status"] = data["status"]
        files.append(entry)
        any_stale = any_stale or bool(reasons)
    result = {"today": today.isoformat(), "files": files, "any_stale": any_stale}
    try:
        schedule = load("magento-releases.json", data_dir)["schedule"]
        passed = [item for item in schedule.get("planned", []) if to_date(item["date"]) <= today]
        result["adobe_releases_due_since_data_was_checked"] = passed
        if passed:
            result["any_stale"] = True
    except (OSError, ValueError, KeyError):
        pass
    checked = min((f["checked_on"] for f in files if "checked_on" in f), default=None)
    say = []
    if checked:
        say.append("This check uses rulebook data checked on %s." % nice(to_date(checked)))
    if result["any_stale"]:
        say.append(
            "That data is out of date, so nothing here can be called 'latest' or 'up to date'. "
            "Check the publishers' own pages (the links are in the data files) before relying on version or support answers, "
            "and print the data date beside every finding that depends on it."
        )
        if result.get("adobe_releases_due_since_data_was_checked"):
            last = result["adobe_releases_due_since_data_was_checked"][-1]
            say.append("Adobe was due to release on %s, after this data was checked." % nice(to_date(last["date"])))
    else:
        say.append("The data is within its review date. Still say 'as of' that date, never 'latest' without it.")
    result["say"] = say
    return result


# ---------------------------------------------------------------- support

def support_position(edition, version_text, today, cloud=False, data_dir=None):
    out = {"edition": edition, "version": version_text, "today": today.isoformat()}
    if edition == "mage-os":
        return mage_os_position(version_text, today, out, data_dir)
    releases = load("magento-releases.json", data_dir)
    security = load("security-patches.json", data_dir)
    out["data_checked_on"] = releases["as_of"]
    parsed = parse_magento_version(version_text)
    if not parsed:
        out["position"] = "unknown"
        out["say"] = ["The version '%s' could not be read. Report it as it is written and do not guess." % version_text]
        return out
    out["line"], out["patch_number"] = parsed["line"], parsed["patch"]
    lines = {item["line"]: item for item in releases["lines"]}
    newest = max(number_tuple(name) for name in lines)
    say = []

    if parsed["pre_release"]:
        out["position"] = "pre-release"
        say.append("%s is pre-release software. It is not meant for a live shop." % parsed["text"])
        out["say"] = say
        return out

    if parsed["line"] not in lines:
        if number_tuple(parsed["line"]) > newest:
            out["position"] = "newer-than-data"
            say.append(
                "%s is newer than anything in the rulebook (checked on %s). Say it is newer than this skill's data. "
                "Do not call it unsupported." % (parsed["text"], nice(to_date(releases["as_of"])))
            )
        else:
            ended = None
            for old in releases.get("older_lines", []):
                if parsed["line"] in old.get("matches", []) or any(parsed["line"].startswith(p) for p in old.get("matches_prefix", [])):
                    ended = old
            out["position"] = "end-of-life"
            if ended:
                out["support_ended"] = ended["support_ended"]
                say.append("The %s line reached end of life on %s. It receives no security fixes." % (
                    parsed["line"], nice(to_date(ended["support_ended"]))))
            else:
                say.append("The %s line is not in Adobe's list of supported lines. Treat it as end of life and say the rulebook has no date for it." % parsed["line"])
        out["say"] = say
        return out

    line = lines[parsed["line"]]
    regular = to_date(line["regular_support_end"])
    extended = to_date(line["extended_support_end"]) if line.get("extended_support_end") else None
    security_only = to_date(line["security_only_end"]) if line.get("security_only_end") else None
    out["regular_support_end"] = line["regular_support_end"]

    if today <= regular:
        out["position"] = "supported"
        out["days_left"] = (regular - today).days
        say.append("The %s line is in regular support until %s (%d days from %s)." % (
            parsed["line"], nice(regular), out["days_left"], nice(today)))
    elif edition == "open-source":
        out["position"] = "no-security-fixes"
        say.append(
            "Regular support for the %s line ended on %s. Extended support and later security patches are for Adobe Commerce "
            "customers only, so Magento Open Source on this line receives no further security fixes." % (parsed["line"], nice(regular)))
    elif extended and today <= extended:
        out["position"] = "extended-support"
        out["days_left"] = (extended - today).days
        out["extended_support_end"] = line["extended_support_end"]
        say.append("Regular support ended on %s. Adobe Commerce extended support runs until %s (%d days)." % (
            nice(regular), nice(extended), out["days_left"]))
    elif security_only and today <= security_only:
        out["position"] = "security-only"
        out["days_left"] = (security_only - today).days
        out["security_only_end"] = line["security_only_end"]
        say.append("The %s line is in Adobe's security-only period until %s. %s" % (
            parsed["line"], nice(security_only), releases["security_only_period_note"]["text"]))
    else:
        out["position"] = "end-of-life"
        say.append("All support for the %s line has ended." % parsed["line"])

    latest = line["latest_patch_release"]
    out["latest_patch_release_in_data"] = latest["version"]
    if parsed["patch"] < latest["patch_number"]:
        out["patch_releases_behind"] = latest["patch_number"] - parsed["patch"]
        say.append("Installed: %s. Latest numbered patch release in the rulebook: %s (%s). That is %d security release(s) behind." % (
            parsed["text"], latest["version"], nice(to_date(latest["date"])), out["patch_releases_behind"]))
    elif parsed["patch"] > latest["patch_number"]:
        out["patch_releases_behind"] = 0
        out["newer_than_data"] = True
        say.append("Installed: %s, which is newer than the latest release in the rulebook (%s). The rulebook is behind, not the shop." % (
            parsed["text"], latest["version"]))
    else:
        out["patch_releases_behind"] = 0
        say.append("Installed: %s, the latest numbered patch release as of %s." % (parsed["text"], nice(to_date(releases["as_of"]))))

    due = [item for item in releases["schedule"].get("planned", [])
           if to_date(item["date"]) <= today and parsed["line"] in item.get("releases", {})]
    if due:
        out["adobe_release_due_since_data"] = due[-1]["releases"][parsed["line"]]
        say.append("Adobe planned to release %s on %s, after this data was checked. Confirm on Adobe's page before saying what is latest." % (
            due[-1]["releases"][parsed["line"]], nice(to_date(due[-1]["date"]))))

    full = security["fully_patched"]
    if parsed["line"] in full["applies_to_lines"] and not due:
        steps = [step for step in full["steps"] if step["kind"] != "patch_release"]
        out["fixes_a_version_number_cannot_show"] = steps
        if out.get("patch_releases_behind"):
            say.append(
                "Adobe's isolated security patches of %s can only be applied on top of the latest numbered release, "
                "so this shop cannot have them correctly applied yet." % ", ".join(s["month"] for s in steps if s["kind"] == "isolated_patch"))
        else:
            say.append(
                "The version number cannot show whether the isolated security patches (%s) and the separate hotfix for %s are applied. "
                "Say 'not confirmed' unless other evidence settles it. Never say 'fully patched' from the version number alone." % (
                    ", ".join(s["month"] for s in steps if s["kind"] == "isolated_patch"),
                    ", ".join(s["cve"] for s in steps if s["kind"] == "hotfix")))
        note = full["edition_notes"].get(edition)
        if note:
            out["edition_note"] = note

    missing = []
    for cve, table in security.get("first_fixed_patch_number", {}).items():
        if not isinstance(table, dict) or parsed["line"] not in table:
            continue
        if parsed["patch"] < table[parsed["line"]]:
            inferred = parsed["line"] in security["first_fixed_patch_number"].get("inferred_lines", {}).get(cve, [])
            missing.append({"cve": cve, "first_fixed_in_patch": table[parsed["line"]],
                            "basis": "inferred from Adobe's affected list" if inferred else "stated by Adobe"})
    if missing:
        out["known_fixes_missing_from_this_release"] = missing
        say.append("This release predates the fix for %s (unless a separate hotfix was applied, which the version number cannot show)." % (
            ", ".join(item["cve"] for item in missing)))

    gate = security["version_gates"]["js_bundling_checkout_bug"]
    for entry in gate["affected"]:
        if entry["line"] == parsed["line"] and entry["from_patch"] <= parsed["patch"] <= entry["to_patch"]:
            out["js_bundling_checkout_bug_applies"] = True
            say.append("On this release Adobe warns that JavaScript bundling and minification can break checkout. %s" % gate["conflict"])

    if cloud:
        for deadline in releases["cloud_enforcement"]["deadlines"]:
            if parsed["line"] in deadline["lines"]:
                out["cloud_deadline"] = deadline
                say.append("Adobe Commerce on cloud infrastructure: Adobe requires an upgrade or migration by %s." % deadline["upgrade_or_migrate_by"])
    out["say"] = say
    return out


def mage_os_position(version_text, today, out, data_dir=None):
    data = load("mage-os.json", data_dir)
    out["data_checked_on"] = data["as_of"]
    installed, latest = number_tuple(version_text), number_tuple(data["latest"]["version"])
    say = []
    if installed is None:
        out["position"] = "unknown"
        say.append("The Mage-OS version '%s' could not be read." % version_text)
    elif installed == latest:
        out["position"] = "supported"
        say.append("Mage-OS %s is the latest release as of %s, which is the only one Mage-OS supports." % (
            version_text, nice(to_date(data["as_of"]))))
        if data.get("release_rhythm"):
            say.append(data["release_rhythm"]["text"])
    elif installed > latest:
        out["position"] = "newer-than-data"
        say.append("Mage-OS %s is newer than the rulebook (checked on %s). Say so. Do not call it unsupported." % (
            version_text, nice(to_date(data["as_of"]))))
    else:
        out["position"] = "unsupported-by-policy"
        out["latest_in_data"] = data["latest"]["version"]
        newest = next((r for r in data.get("releases", []) if r["version"] == data["latest"]["version"]), None)
        if newest and newest.get("note"):
            out["latest_release_note"] = newest["note"]
        say.append("Mage-OS %s is behind the latest release in the rulebook (%s, as of %s). %s" % (
            version_text, data["latest"]["version"], nice(to_date(data["as_of"])), data["support_rule"]["text"]))
        say.append("The place to upgrade to is the latest release, Mage-OS %s. Name it as the route for everything this shop lacks. "
                   "A release that first carried a fix shows that the fix is missing here. It is not the place to stop." % data["latest"]["version"])
    say.append("On Mage-OS the version number does show the security patch level. Do not apply Adobe's isolated-patch reasoning, and do not suggest Adobe's patch-status tool.")
    missing = mage_os_fixes_missing(installed, data, data_dir) if installed is not None else []
    if missing:
        out["known_fixes_missing_from_this_release"] = missing
        say.append("This Mage-OS release is older than the release the rulebook records as first carrying: %s. "
                   "Each is missing from this code (Verified from the order of the releases). "
                   "Raise each as a known missing fix and pass on any 'after_patching' advice given with it. "
                   "The way to get each one is the latest release, Mage-OS %s, not the release that first carried it." % (
                       "; ".join("%s (first carried by Mage-OS %s)" % (item["what"], item["first_carried_by"]) for item in missing),
                       data["latest"]["version"]))
        if data.get("adobe_patch_findings", {}).get("list_note"):
            say.append(data["adobe_patch_findings"]["list_note"])
    elif data.get("releases_build_on_each_other"):
        say.append("%s (Inferred.) No fix is listed as missing from this release, so raise no finding built on one of Adobe's patches, "
                   "hotfixes or bulletins for this shop. The finding is whether it is on the latest release." % data["releases_build_on_each_other"]["text"])
    rule = data.get("adobe_patch_findings")
    if rule and installed is not None:
        banned = list(rule.get("never", []))
        if not missing:
            banned += list(rule.get("only_when_a_fix_is_listed_as_missing", []))
        out["do_not_raise"] = {"findings": banned, "why": rule.get("why", "")}
        once = data.get("behind_the_latest_release")
        if once:
            folded = list(once.get("not_as", [])) if out.get("position") == "unsupported-by-policy" else list(once.get("never", []))
            folded = [one for one in folded if one not in banned]
            if folded:
                out["do_not_raise"]["findings"] = banned = banned + folded
                out["do_not_raise"]["reasons"] = {one: once.get("why", "") for one in folded}
            if out.get("position") == "unsupported-by-policy":
                out["report_once"] = {"as": once.get("report_as"), "not_as": list(once.get("not_as", [])), "why": once.get("why", "")}
                say.append("Being behind the latest Mage-OS release is one finding: %s. Put how far behind, the dates and the answer to "
                           "'can it wait' inside that one finding and the summary. Do not also raise %s." % (
                               once.get("report_as"), " or ".join(once.get("not_as", []))))
        say.append("Do not raise these findings for this shop: %s." % ", ".join(banned))
    notes = data.get("adobe_upgrade_notes")
    if notes and installed is not None:
        mage_os_upgrade_base(installed, data, notes, out, say)
    out["differences_from_adobe"] = data["differences_from_adobe"]
    out["say"] = say
    return out


def mage_os_upgrade_base(installed, data, notes, out, say):
    """Whether Adobe's upgrade note describes the move from this Mage-OS release to the latest. Decided from 'built_on'."""
    if notes.get("requirements"):
        say.append(notes["requirements"])
    if out.get("position") != "unsupported-by-policy":
        return
    built = {number_tuple(r.get("version", "")): r.get("built_on") for r in data.get("releases", [])}
    here, there = built.get(installed), built.get(number_tuple(data["latest"]["version"]))
    if not here or not there:
        return                                             # a release the rulebook does not list: say nothing rather than guess
    same = here == there
    out["upgrade_base"] = {"this_release_is_built_on": here, "the_latest_is_built_on": there,
                           "adobe_upgrade_note_describes_this_move": not same}
    if not same:
        if notes.get("different_base"):
            say.append(notes["different_base"])
        return
    rule = notes.get("same_base") or {}
    say.append("This release and the latest are both built on Magento Open Source %s. %s" % (there, rule.get("why", "")))
    if installed[0] != number_tuple(data["latest"]["version"])[0]:
        if rule.get("first_number_changes"):
            say.append(rule["first_number_changes"])
        return                                             # the finding may still be honest there, on Mage-OS's own notes
    listed = out.setdefault("do_not_raise", {"findings": [], "why": ""})
    for name in rule.get("do_not_raise", []):
        if name not in listed["findings"]:
            listed["findings"].append(name)
            listed.setdefault("reasons", {})[name] = rule.get("why", "")
            if rule.get("instead"):
                listed.setdefault("instead", {})[name] = rule["instead"]
            say.append("So do not raise %s for this shop. What changes on this move is in Mage-OS's own release notes: where this result "
                       "has 'latest_release_note', pass it on, with its condition, inside the one finding for being behind the latest release." % name)


def mage_os_fixes_missing(installed, data, data_dir=None):
    """Fixes that a later Mage-OS release is recorded as first carrying, so this older one lacks them."""
    security = load("security-patches.json", data_dir)
    by_cve = {item.get("cve"): item for item in security.get("notable_vulnerabilities", [])}
    by_bulletin = {item.get("bulletin"): item for item in security.get("notable_vulnerabilities", [])}
    by_month = {step.get("month"): step for step in security.get("fully_patched", {}).get("steps", []) if step.get("kind") == "isolated_patch"}
    missing = []
    for release in data.get("releases", []):
        version = number_tuple(release.get("version", ""))
        if version is None or version <= installed:
            continue
        for carried in release.get("first_carries", []):
            entry = {"what": carried.get("what"), "first_carried_by": release["version"], "released_on": release.get("date"),
                     "basis": "the installed release is older than the Mage-OS release recorded as first carrying this fix",
                     "get_it_by_upgrading_to": data["latest"]["version"]}
            known = by_cve.get(carried.get("cve")) or by_month.get(carried.get("month")) or {}
            for source in (known, by_bulletin.get(known.get("bulletin"), {})):
                for key in ("cve", "bulletin", "summary", "after_patching"):
                    if source.get(key) and key not in entry:
                        entry[key] = source[key]
            missing.append(entry)
    return missing


# ---------------------------------------------------------------- requirements

def requirements(line, today, data_dir=None):
    data = load("system-requirements.json", data_dir)
    row = data["self_hosted_latest_patch"].get(line)
    out = {"line": line, "data_checked_on": data["as_of"], "scope": data["scope"]}
    if not row:
        out["say"] = ["The rulebook has no requirements table for the %s line. Read Adobe's page: %s" % (
            line, data["sources"]["adobe_requirements"]["url"])]
        return out
    out["adobe_lists"] = row
    expired = []
    for version in row.get("php", []) if isinstance(row.get("php"), list) else []:
        entry = data["makers_support"]["php"].get(version)
        if entry and to_date(entry["security_support_end"]) < today:
            expired.append("PHP %s (the PHP project's security support ended on %s)" % (version, nice(to_date(entry["security_support_end"]))))
        elif entry and (to_date(entry["security_support_end"]) - today).days <= 90:
            expired.append("PHP %s (the PHP project's security support ends on %s)" % (version, nice(to_date(entry["security_support_end"]))))
    out["makers_support_warnings"] = expired
    out["known_contradictions"] = data["known_contradictions"]
    out["say"] = ["These are Adobe's listed versions for %s. A project folder shows what was asked for, not what the server runs." % row["for_release"]]
    return out


# ---------------------------------------------------------------- assess

def live_check(tool, steps):
    """What the rulebook records about the publisher's own checking tool, worded so a report promises no more than that."""
    out = {key: tool[key] for key in ("tool", "availability", "reports", "side_effects") if tool.get(key)}
    say = ["This is for the shop's developer to run on the shop itself. Never run it in a source-code check. "
           "Say what it reports in the rulebook's words and promise nothing more."]
    if any(step.get("kind") == "hotfix" for step in steps):
        hotfix = tool.get("separate_hotfix") or {}
        if hotfix.get("text"):
            out["separate_hotfix"] = {key: hotfix[key] for key in ("shown_by_this_tool", "text", "checked_on", "evidence") if hotfix.get(key)}
            say.append("Do not say this tool lists or confirms the separate hotfix. %s" % hotfix["text"])
            say.append("Do not say the opposite either. 'The tool will not show the hotfix' is as much a guess as 'it will'. "
                       "What is known is that Adobe does not say it covers the hotfix: write that.")
        else:
            say.append("The rulebook does not record whether this tool reports the separate hotfix. Do not say that it does. "
                       "Point the developer to the publisher's own page for the hotfix.")
    out["say"] = say
    return out


def patch_files(facts, words):
    """Ready wording for patch files found in the project, and the faults that can be seen in them.

    The wording is in the data file. Without it (older data) the faults are still passed on, with no wording.
    """
    evidence = facts.get("patch_evidence", {})
    setup = evidence.get("setup") or {}
    if not evidence.get("files") and not setup.get("faults"):
        return None
    out = {"faults": setup.get("faults", []), "say": []}
    if words.get("present"):
        out["say"].append(words["present"])
    broken = [fault["file"] for fault in out["faults"] if fault["fault"] == "not-whole"]
    if broken and words.get("not_whole"):
        out["say"].append(words["not_whole"].format(files=", ".join(broken[:10])))
    for fault in [one for one in out["faults"] if one["fault"] == "listed-under-another-package"][:10]:
        if words.get("listed_under_another_package"):
            out["say"].append(words["listed_under_another_package"].format(
                file=fault["file"], package=fault["listed_under"], listed_in=fault["listed_in"], others=", ".join(fault["changes_files_in"][:5])))
    if out["faults"]:
        wrong_place = any(fault["fault"] == "listed-under-another-package" for fault in out["faults"])
        for key in (("publisher_on_this_method",) if wrong_place else ()) + ("if_a_patch_fails", "finding"):
            if words.get(key):
                out["say"].append(words[key])
        out["stops_when_a_patch_fails"] = setup.get("stops_when_a_patch_fails")
    return out


def assess(project, today, use_git=True, data_dir=None):
    sys.path.insert(0, HERE)
    import project_facts  # noqa: E402  (same folder)

    facts = project_facts.collect(project, use_git=use_git)
    out = {"today": today.isoformat(), "freshness": freshness(today, data_dir)}
    edition = facts.get("edition", {})
    if "error" in facts or edition.get("id", "unknown") == "unknown":
        out["say"] = ["No Magento, Adobe Commerce or Mage-OS product package was found in this folder, so no version rules were applied."]
        return out
    out["edition"] = edition
    if not edition.get("version"):
        out["say"] = ["Only a requested version range was found (%s), with no lock file entry. The installed version is unknown." % edition.get("constraint")]
        return out
    cloud = bool(facts.get("infrastructure_hints", {}).get("looks_like_adobe_cloud_project"))
    position = support_position(edition["id"], edition["version"], today, cloud=cloud, data_dir=data_dir)
    out["support"] = position

    patches = patch_files(facts, load("security-patches.json", data_dir).get("patch_files_in_a_project") or {})
    if patches:
        out["patch_files_in_project"] = patches

    if edition["id"] != "mage-os" and position.get("line"):
        out["requirements"] = requirements(position["line"], today, data_dir)
        out["project_asks_for_php"] = {
            "composer_json_require_php": facts["composer"].get("php_constraint"),
            "composer_json_platform_php": facts["composer"].get("platform_php"),
            "cloud_runtime": facts.get("infrastructure_hints", {}).get("cloud_runtime"),
        }
        security = load("security-patches.json", data_dir)
        steps = position.get("fixes_a_version_number_cannot_show") or []
        files = facts.get("patch_evidence", {}).get("files", [])
        evidence = []
        for step in steps:
            if step["kind"] == "isolated_patch":
                hits = [f["file"] for f in files if f.get("month") == step["month"]]
            else:
                wanted = {step.get("id", "").upper(), step.get("cve", "").upper()}
                hits = [f["file"] for f in files if wanted & set(f.get("identifiers", []))]
            evidence.append({
                "fix": step.get("bulletin"), "what": step.get("month") or step.get("id"),
                "patch_file_in_project": bool(hits), "files": hits[:5],
                "status": "inferred (a file is present; this is not proof it is applied on the live shop)" if hits
                else "unavailable (no matching file found; it could be applied another way, or missing)",
            })
        if evidence:
            out["patch_file_evidence"] = evidence
            out["patch_file_evidence_limit"] = security["fully_patched"]["limits_of_evidence"]
            tool = security["fully_patched"].get("official_check")
            if tool:
                out["checking_the_live_shop"] = live_check(tool, steps)

        bundling = facts.get("config_files", {}).get("config_php", {}).get("shown", {})
        if position.get("js_bundling_checkout_bug_applies"):
            switched_on = [key.split(".")[-1] for key, value in bundling.items()
                           if key.startswith("system.default.dev.js.") and value == "1"]
            where = security.get("where_a_setting_comes_from") or {}
            out["js_bundling"] = {
                "risk_applies_to_this_release": True,
                "settings_switched_on_in_config_php": switched_on,
                "note": (where.get("found_in_config_php") if switched_on else where.get("not_in_config_php"))
                or "Only settings stored in app/etc/config.php are visible here. Other places a setting can be made are not.",
            }
            if where.get("order"):
                out["js_bundling"]["where_a_setting_comes_from"] = where["order"]
                out["js_bundling"]["say"] = [
                    "These settings are switched on in app/etc/config.php for the default scope. Do not write that it depends on the "
                    "database: at that scope the file is used in place of the database. The open questions are the ones in the note." if switched_on else
                    "Nothing is switched on in app/etc/config.php. Say the settings could not be seen, not that they are off."]

    lock_path = os.path.join(os.path.abspath(project), "composer.lock")
    try:
        with open(lock_path, encoding="utf-8") as handle:
            lock = json.load(handle)
        installed = {p["name"]: str(p.get("version", "")) for p in lock.get("packages", []) if isinstance(p, dict) and p.get("name")}
    except (OSError, ValueError):
        installed = {}
    security = load("security-patches.json", data_dir)
    below = []
    for rule in security.get("package_minimums", []):
        have = installed.get(rule["package"])
        if have is None:
            continue
        have_n, need_n = number_tuple(have), number_tuple(rule["minimum"])
        if have_n is None:
            below.append({"package": rule["package"], "installed": have, "minimum": rule["minimum"],
                          "bulletin": rule["bulletin"], "result": "could not compare (not a numbered version)"})
        elif have_n < need_n:
            below.append({"package": rule["package"], "installed": have, "minimum": rule["minimum"],
                          "bulletin": rule["bulletin"], "evidence": rule["evidence"], "result": "below the fixed version"})
    out["packages_below_a_security_minimum"] = below
    if below:
        out["packages_note"] = security.get("package_minimums_note")
    return out


# ---------------------------------------------------------------- model check

HEADER_NOTES = {
    "below": "a smaller AI model than this check is designed for",
    "newer": "newer than this check has been tested with",
    "older": "an older version than this check has been tested with",
    "unlisted": "not a model this check has been tested with",
}
PART_7_NOTES = {
    "below": "It is a smaller model than this check is designed for: the design assumes a stronger one for weighing the evidence and "
             "for reviewing the draft. Every step was still followed, but treat the findings as less certain than the same report "
             "from a stronger model.",
    "newer": "It is newer than the models this check had been tested with on %(date)s. That is a gap in the testing, not a fault found in the model.",
    "older": "It is an older version than the one this check had been tested with on %(date)s.",
    "unlisted": "It is not one of the models this check had been tested with on %(date)s. That is a gap in the testing, not a fault found in the model.",
}


def report_wording(name, notes, guide):
    """The report's two lines about the model: a short one for the header, which a shop's owner reads first, and a fuller one for part 7."""
    date = nice(to_date(guide["as_of"]))
    if not name:
        return {"header": "not identified",
                "part_7": "The AI model that ran this check could not be identified, so it is not known whether this check has been tested with it."}
    header = name
    if notes:
        header += " (%s%s)" % (", and ".join(HEADER_NOTES[note] for note in notes), ": see part 7" if "below" in notes else "")
    part_7 = " ".join(["This check was run by the AI model %s." % name] + [PART_7_NOTES[note] % {"date": date} for note in notes])
    return {"header": header, "part_7": part_7}


REPORT_SAY = ("For the report: put 'for_the_report.header' after 'Model:' in the line under the title, as it stands, and "
              "'for_the_report.part_7' in part 7. Add nothing else about the model to the line under the title: a shop's owner reads "
              "it first. This skill's names for kinds of work, and whether the person was asked anything, stay out of the report.")


def model_check(model_text, data_dir=None):
    guide = load("model-guide.json", data_dir)
    out = {"guide_checked_on": guide["as_of"], "guide_status": guide["status"], "model_as_given": model_text}
    say = []
    if guide["status"] != "qualified":
        say.append("The model guide is provisional: its levels are starting assumptions, not test results. Say so if the person asks which model to use.")
    if not model_text or not model_text.strip():
        out["family"] = None
        say.append("The model running this check could not be identified. Carry on, and say in the report that the model is unknown and so untested with this skill.")
        out["for_the_report"] = report_wording("", [], guide)
        out["say"] = say + [REPORT_SAY]
        return out
    low = model_text.lower()
    family = None
    for entry in guide["families"]:
        if any(word in low for word in entry["match"]):
            family = entry
            break
    if family is None:
        out["family"] = None
        say.append(guide["unknown_model_rule"])
        out["for_the_report"] = report_wording(model_text.strip(), ["unlisted"], guide)
        out["say"] = say + [REPORT_SAY]
        return out
    out["family"], out["family_rank"] = family["id"], family["rank"]
    after = low.split(next(word for word in family["match"] if word in low), 1)[1]
    digits = re.findall(r"\d+", after)[:2]
    version = tuple(int(d) for d in digits if len(d) < 4)
    known = tuple(family["latest_known"]["version"])
    out["version_read"] = list(version) or None
    if version and version > known:
        out["newer_than_guide"] = True
        say.append("This model is newer than the guide (checked on %s). Carry on, and say in the report that it has not yet been tested with this skill." % nice(to_date(guide["as_of"])))
    elif version and version < known:
        out["older_than_guide"] = True
        say.append("This is an older version than the one the guide lists for its family. Carry on, and say so in the report.")
    ranks = {entry["id"]: entry["rank"] for entry in guide["families"]}
    roles = {}
    for name, role in guide["roles"].items():
        need = ranks[role["minimum_family"]]
        roles[name] = {
            "minimum_family": role["minimum_family"],
            "this_model": "meets it" if family["rank"] >= need else "below it",
            "basis": role["basis"],
        }
    out["roles"] = roles
    below = [name for name, role in roles.items() if role["this_model"] == "below it"]
    if below:
        say.append(
            "This model is below the level assumed for: %s. Tell the person before starting, in one or two sentences: the check will still run, "
            "findings may be less reliable, and switching to a stronger model costs more. Ask once whether to carry on or switch. Then respect the answer. "
            "If nobody is there to answer, carry on and say so in your closing message, not in the report." % ", ".join(below))
    cheapest_needed = max(ranks[role["minimum_family"]] for role in guide["roles"].values())
    if family["rank"] > cheapest_needed:
        say.append("This model is above the level assumed for every part of the work. That is fine. If helpers on a cheaper family are available, fact gathering may use them without asking.")
    if family.get("needs_explicit_yes"):
        say.append("Never start a helper on this family yourself. It is used only when the person has chosen it.")
    out["cost_rule"] = guide["cost_rule"]
    notes = (["below"] if below else []) + (["newer"] if out.get("newer_than_guide") else []) + (["older"] if out.get("older_than_guide") else [])
    out["for_the_report"] = report_wording(model_text.strip(), notes, guide)
    say.append("Name the model that actually ran in the report.")
    say.append(REPORT_SAY)
    out["say"] = say
    return out


# ---------------------------------------------------------------- command line

def main(argv=None):
    parser = argparse.ArgumentParser(description="Read the dated rulebook. Read-only, no network.")
    parser.add_argument("--data-dir", help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "support", "requirements", "assess", "model-check"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--today", help="Pretend today is this date (YYYY-MM-DD). For tests.")
        if name == "support":
            cmd.add_argument("--edition", required=True, choices=["open-source", "adobe-commerce", "mage-os"])
            cmd.add_argument("--version", required=True)
            cmd.add_argument("--cloud", action="store_true")
        if name == "requirements":
            cmd.add_argument("--line", required=True)
        if name == "assess":
            cmd.add_argument("--project", required=True)
            cmd.add_argument("--no-git", action="store_true")
        if name == "model-check":
            cmd.add_argument("--model", default="")
    args = parser.parse_args(argv)
    today = get_today(args)
    if args.command == "status":
        result = freshness(today, args.data_dir)
    elif args.command == "support":
        result = support_position(args.edition, args.version, today, cloud=args.cloud, data_dir=args.data_dir)
    elif args.command == "requirements":
        result = requirements(args.line, today, args.data_dir)
    elif args.command == "assess":
        result = assess(args.project, today, use_git=not args.no_git, data_dir=args.data_dir)
    else:
        result = model_check(args.model, args.data_dir)
    json.dump(result, sys.stdout, indent=1, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
