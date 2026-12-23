# Report and finding formats

Use these formats exactly. The structure is fixed so that reports can be compared with each other and loaded into ticket systems.

## Contents

1. The finding format
2. Severity levels and their reasons
3. Evidence labels
4. The report structure
5. The machine-readable copy
6. Writing style

## 1. The finding format

Every finding uses the same fields, in this order.

```markdown
### <ID>: <plain-English headline>

- **Status:** Verified | Inferred | Unavailable
- **Severity:** Critical | High | Medium | Low | Information. <one line: why this level>
- **Seen from:** Source code
- **Evidence:** <file and line, or the script and field it came from, with secrets removed>
- **Rule and authority:** <what good looks like, who says so, link, date the rule was checked>
- **What is wrong:** <technical impact, in a sentence or two>
- **What it means for the business:** <plain English, no invented numbers>
- **What to do:** <the action, the exact command where there is one, and what you should see afterwards>
- **Do this first:** <what must happen before the action, and what could go wrong>
- **Before you change anything:** <backup and how to go back>
- **Effort:** Small | Medium | Large. <basis>
```

Rules for filling it in:

- **ID** comes from the topic guide (for example the check's ID in its table). Do not invent a new ID for something a guide already names. For something no guide names, use the topic's prefix plus `-OTHER-` and a short word.
- **Evidence** must let someone else find the same thing in under a minute. "composer.lock, package `<name>`, version `<x>`" is evidence. "The project appears outdated" is not.
- **Rule and authority** comes from the rulebook's `sources` where the finding depends on dated facts. Give the link and the date the data was checked. Where the rule is ordinary good practice rather than a publisher's statement, say "good practice" and do not dress it up as a vendor rule.
- **Unavailable** findings still get written when the gap matters. Their "What to do" says how to get the missing evidence (for example, which read-only command the shop's developer can run on the server).
- **Information** findings carry no action. Use them sparingly, for context the reader needs.
- Leave no field out. If a field truly does not apply, write "Not applicable" and why.

## 2. Severity levels and their reasons

Severity describes what the finding means **if the live shop matches this code**. Say that once in the report's summary.

| Level | Use it when | Examples of the reason line |
|---|---|---|
| **Critical** | There is direct evidence of exposure that needs action now: secrets readable by people who should not have them, code that lets a visitor read or change data without logging in, or a fix missing for a flaw the publisher says is being exploited. | "Database password is stored in version control." |
| **High** | No security fixes are available for what is installed, a known serious fix is missing, or a fault could stop orders. | "This line no longer receives security fixes for this edition." |
| **Medium** | It raises risk or cost, but something else must also go wrong before it hurts. | "Package is pinned to a moving branch, so two installs can differ." |
| **Low** | Housekeeping that makes future work harder. | "Custom module has no automated tests." |
| **Information** | Context only. | "Front end is built on <theme family>." |

Do not raise severity to get attention, and do not lower it to be polite. When evidence is only Inferred, keep the severity that would apply if it is true and let the Status label carry the doubt.

That rule covers Inferred, not Unavailable. "A fix is missing" means the evidence shows it is missing, for example the installed release came out before the fix. Not finding something in the folder shows nothing either way: label it Unavailable, rate it as its topic guide says, and never make it Critical.

## 3. Evidence labels

| Label | Meaning | Wording to use |
|---|---|---|
| **Verified** | You saw it directly in a file, or a script read it from a file. | "The lock file shows...", "The module's settings file contains..." |
| **Inferred** | Reasoned from what was seen. True unless something outside the folder says otherwise. | "This suggests...", "If the live shop matches this code..." |
| **Unavailable** | Cannot be known from here. | "Could not be checked from the project folder." |

A finding whose headline is Verified but whose consequence is Inferred says both: Verified for what is in the file, Inferred for what follows. Say both in the Status line itself, not further down the entry, so the doubt is where a reader looks for it.

## 4. The report structure

A short list of issues, then eight parts, always in this order, always with these headings.

```markdown
# Store check: <project folder name>

<Date of the check> · Source-code check · Rulebook data checked on <date> · Model: <the header wording from the model check>

## Issues at a glance
- 🔴 **Red:** <one short, plain sentence for one or more Critical or High findings>
- 🟠 **Amber:** <one short, plain sentence for one or more Medium findings>

Part 4 explains each issue and what to do: <number> red, <number> amber, <number> low-priority and <number> notes.

## 1. Summary for the owner
<The three to five things that matter most, in plain English, most important first.
One or two sentences each. Say once that this is a check of the code, not of the live shop.
The summary is never firmer than the findings under it: if a finding is Inferred or
Unavailable, its summary sentence carries the same doubt.>

## 2. What was checked, and what was not
| Area | Checked? | How | Notes |
<One row per topic, plus rows for the things a project folder cannot show.
Use "Yes", "Partly" or "No". Say why for "Partly" and "No".>

## 3. Support status
<Edition, version, support position with dates, numbered patch releases behind,
fixes a version number cannot show, what the project asks for against the publisher's
requirements and against the makers' own dates. State the data date.>

## 4. Findings
<Ranked by severity, then by how firmly they are known. Each in the finding format.
Every finding ID used anywhere in the report has its own entry here.>

## 5. How the findings connect
<Where one finding explains or blocks another. Short. Omit the body, not the heading,
if there are no connections: write "No connections to report.">

## 6. What this report is not
<Fixed wording below.>

## 7. Evidence and machine-readable copy
<Commands run, with dates. Files read by hand. The note on the model from the model check.
The review record, in one or two finished sentences: who reviewed it (a separate helper or
a second pass), how many rounds, and what changed. Then the JSON block from section 5 of
this guide.>

## 8. About this report
<One attribution line, below.>
```

**The line under the title.** A shop's owner reads it before anything else, so it holds four plain facts and nothing more. For the model, `rulebook.py model-check` gives the words in `for_the_report`: put `header` after "Model:" as it stands, and put `part_7` in part 7, where there is room to explain. The header says which model ran and, in a few words, whether this check was designed for it or tested with it. It does not say what the person was asked or what they answered, and it does not use this skill's own names for kinds of work: those mean nothing to an owner, and a line that needs explaining is in the wrong place.

**Issues at a glance.** Many owners read only the top of a report, so it opens with the main issues in a few short lines that can be taken in at a glance. The detail stays in part 4 for anyone who reads on.

- **Group** findings that share a cause or a fix into one line. Write each line as one plain sentence about what could go wrong for the shop, in words an owner would use. Leave out IDs, file names, code and setting names: those are in part 4.
- **Short.** Eight lines at most, and no more than 25 words in a line. Red lines first, the most serious first, then Amber.
- **Red** if the line covers at least one finding rated Critical or High: act on it, or plan the work, now. **Amber** if every finding it covers is rated Medium: it is on the edge, and something else must also go wrong before it hurts.
- **Every** Critical, High and Medium finding is covered by exactly one line. Low and Information findings are not listed. The closing line counts all the findings by colour: red is Critical and High, amber is Medium, low-priority is Low, and notes are Information. Leave the closing line out only when part 4 is empty.
- **Never firmer than the findings.** If every finding a line covers is Inferred or Unavailable, the line carries the same doubt, with words such as "may", "could" or "could not be checked".
- **Record what each line covers** in the machine-readable copy, under `at_a_glance` (section 5). `scripts/report_check.py` uses it to check that every serious finding is covered and that every colour is right.
- There is no green. A check of the code cannot show that a shop is fine, and a list of passes would read as a clean bill of health.
- The words "Red" and "Amber" carry the meaning, and the coloured dots only help. Someone with a black-and-white printout, or who cannot tell red from amber, still reads the word.
- The colours are not a score. Do not add a colour for the whole shop, a count of reds as a grade, or a sentence about how healthy the shop is.

An example of the right size, for a shop with nine findings:

> - 🔴 **Red:** Strangers could read customers' orders through two add-ons, and one of them can also log in as a customer.
> - 🟠 **Amber:** The project allows unfinished package versions and does not block packages with known security holes.
> - 🟠 **Amber:** Whether the latest security patch is on the live shop could not be checked.
>
> Part 4 explains each issue and what to do: 3 red, 4 amber, 1 low-priority and 1 note.

**Fixed wording when there is nothing to list.** If no finding is Critical, High or Medium, the list is this one line, as written:

> No red or amber issues were found in the code. This does not mean the live shop is safe: part 2 says what could not be checked.

**Fixed wording for part 6.** Use it as written:

> This is a read-only review of a project folder. It is not a malware scan, not a penetration test and not a PCI DSS assessment. It cannot see the live shop, its database or its server. For those, use the publisher's own security scanning service where one is offered for your edition, a specialist scanner, and a qualified assessor.

**Attribution line for part 8.** One line, no more:

> Produced with Store Doctor, an open check by EveryHost. Not affiliated with or endorsed by Adobe.

Do not add contact details, offers or links to services anywhere in the report. EveryHost's own offer comes from `scripts/next_step.py`. It is shown after the report, never in it.

**The branded copies.** `pdf/make_pdf.py` turns the checked text into an HTML page and a PDF. It puts the Store Doctor and EveryHost logos on the first page, a line saying the findings are not an audit or a certificate from EveryHost, a footer with EveryHost's website on every page, and a closing line with a link to the website. That is the publisher's name on its own tool. It sits around the report and never changes a word of it, so the rule above still applies to everything you write: the report text names no services and carries no links to them.

## 5. The machine-readable copy

At the end of part 7, add one fenced `json` block so that findings can be loaded into a ticket system:

```json
{
  "report": "store-check",
  "format_version": 3,
  "project": "<folder name>",
  "checked_on": "<YYYY-MM-DD>",
  "seen_from": "source-code",
  "rulebook_checked_on": "<YYYY-MM-DD>",
  "rulebook_stale": false,
  "model": "<model that ran>",
  "edition": "<open-source | adobe-commerce | mage-os | unknown>",
  "version": "<as found>",
  "at_a_glance": [
    {
      "light": "<red | amber>",
      "line": "<the words after Red: or Amber:, as written in the issue list>",
      "findings": ["<the IDs of the findings this line covers>"]
    }
  ],
  "findings": [
    {
      "id": "<ID>",
      "title": "<headline>",
      "status": "<verified | inferred | unavailable, or two of them with a comma when the Status line gives two>",
      "severity": "<critical | high | medium | low | information>",
      "evidence": "<where>",
      "action": "<one line>"
    }
  ]
}
```

It must agree with the written findings: same IDs, same labels, same count. Where a finding's Status line gives two labels, the copy gives both, firmest first, as `"verified, inferred"`. A ticket made from the copy should read neither firmer nor weaker than the report it came from, and dropping one of the labels does one or the other. Write every text in the copy out in full. If one is too long, write a shorter sentence: do not cut it at a set number of characters, because a ticket that stops in the middle of a file name sends its reader to the wrong place. Format version 2 allows the two labels. Version 1 allowed one. Version 3 adds `at_a_glance`: one entry for each line of the issue list, in the same order, with its colour, its words and the IDs of the findings it covers. When there is nothing to list it is an empty list, `[]`. No secrets, no customer data. `scripts/report_check.py` checks the agreement for you.

## 6. Writing style

- Write the summary for someone who owns the shop and does not write code. Explain a term the first time it appears, or avoid it.
- Write "What is wrong" and "What to do" for the developer who will act on it.
- Short sentences. No filler, no reassurance, no alarm.
- Dates in full (day, month and year), because "next spring" reads differently next year.
- Quote file paths and package names exactly. Never quote a secret, a customer's details or the admin address.
- If the rulebook is stale, put the data date beside every finding that depends on it.
