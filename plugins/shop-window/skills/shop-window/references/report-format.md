# Report and finding formats

Use these formats exactly. The structure is fixed so that reports can be compared with each other, with Store Doctor's reports on the same shop, and loaded into ticket systems. `scripts/report_check.py` reads this file to learn the shape, so change the headings or fixed wording here and nowhere else.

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
- **Seen from:** Public storefront
- **Evidence:** <the script and field, the page address, the header or the picture it came from>
- **Rule and authority:** <what good looks like, who says so, link, date the rule was checked>
- **What is wrong:** <technical impact, in a sentence or two>
- **What it means for the business:** <plain English, no invented numbers>
- **What to do:** <the action, the exact setting or command where there is one, and what you should see afterwards>
- **Do this first:** <what must happen before the action, and what could go wrong>
- **Before you change anything:** <backup and how to go back>
- **Effort:** Small | Medium | Large. <basis> (for an Information finding with nothing to do: Not applicable)
```

Rules for filling it in:

- **ID** comes from the topic guide, or from the draft that `scripts/rules.py assess` wrote. Do not invent a new ID for something a guide already names. For something no guide names, use the topic's prefix plus `-OTHER-` and a short word, for example `HDR-OTHER-CORS`.
- **Evidence** must let someone else find the same thing in under a minute: "look.py, pages.home.headers: no Strict-Transport-Security header" is evidence. "The shop seems insecure" is not. A cookie's value, a customer's details and anything from behind a login are never evidence: none of them should have been fetched.
- **Rule and authority** comes from the storefront rules where the finding depends on a dated fact (a threshold, a robot's name, an end of support). Give the link and the date the rule was checked. Where the rule is ordinary good practice rather than a publisher's statement, say "good practice" and do not dress it up as a vendor rule.
- **Unavailable** findings still get written when the gap matters. Their "What to do" says how to get the missing evidence (for example, which check the shop's developer or host can run).
- **Information** findings carry no action of their own. Use them sparingly, for context the reader needs. An Information finding that is also Unavailable still says, under "What to do", how to get the missing evidence, if anyone would want it; otherwise write "Not applicable" and why.
- Leave no field out. If a field truly does not apply, write "Not applicable" and why.

## 2. Severity levels and their reasons

Severity describes what the finding means for the shop **as its public pages show it on the day of the check**. Say that once in the report's summary.

| Level | Use it when | Examples of the reason line |
|---|---|---|
| **Critical** | There is direct evidence, on the public pages, of exposure that needs action now: customers' details shown to strangers, or a page that hands out what should be private. A storefront check rarely sees this. | "The order confirmation page shows other customers' names and addresses." |
| **High** | No security fixes are available for what the pages show is installed, or a fault stops visitors buying or finding the shop. | "Search engines are told not to list the product pages." |
| **Medium** | It raises risk or cost, but something else must also go wrong before it hurts. | "Pages are sent without compression, so phones download several times more than needed." |
| **Low** | Housekeeping, or a small gain. | "Some pictures have no text description." |
| **Information** | Context only. | "The shop runs on Magento 2 with a Hyvä front end." |

Do not raise severity to get attention, and do not lower it to be polite. When evidence is only Inferred, keep the severity that would apply if it is true and let the Status label carry the doubt.

That rule covers Inferred, not Unavailable. Not seeing something from outside shows nothing either way: label it Unavailable, rate it as its topic guide says, and never make it Critical.

## 3. Evidence labels

| Label | Meaning | Wording to use |
|---|---|---|
| **Verified** | Seen directly in the shop's answers (a header, the page as sent, robots.txt, the sitemap, the certificate) or measured by a script. | "The home page is sent with...", "robots.txt asks..." |
| **Inferred** | Reasoned from what was seen. True unless something not visible from outside says otherwise. A test visit's speed is Inferred for real visitors. | "This suggests...", "In a test visit on a simulated phone..." |
| **Unavailable** | Cannot be seen from outside the shop. | "Could not be seen from the public pages." |

A finding whose headline is Verified but whose consequence is Inferred says both: Verified for what was seen, Inferred for what follows. Say both in the Status line itself, not further down the entry, so the doubt is where a reader looks for it.

## 4. The report structure

A short list of issues, then eight parts, always in this order, always with these headings.

```markdown
# Storefront check: <the shop's address>

<Date of the check> · Public storefront check · Storefront rules checked on <date> · Model: <the header wording from the model check>

## Issues at a glance
- 🔴 **Red:** <one short, plain sentence for one or more Critical or High findings>
- 🟠 **Amber:** <one short, plain sentence for one or more Medium findings>

Part 4 explains each issue and what to do: <number> red, <number> amber, <number> low-priority and <number> notes.

## 1. Summary for the owner
<The three to five things that matter most, in plain English, most important first.
One or two sentences each. Say once that this is a look at the public pages only, on
one day, and that the code and server were not seen. The summary is never firmer than
the findings under it: if a finding is Inferred or Unavailable, its summary sentence
carries the same doubt.>

## 2. What was checked, and what was not
| Area | Checked? | How | Notes |
<One row per topic, plus rows for the things the public pages cannot show.
Use "Yes", "Partly" or "No". Say why for "Partly" and "No". Name the pages looked at
and the number of requests look.py made. Say too how many times the speed test loaded
each page (Lighthouse's runs), since each load also fetches the page's pictures and scripts.>

## 3. What the shop runs on
<Platform, front end and any edition signs, with how sure each is. The caching layers
and content delivery network seen, if any. The HTTPS certificate's issuer and end date.
Then say plainly that the release line and which security fixes are installed cannot be
seen from outside, and that a check of the code or the server is needed for them.
State the storefront rules' date.>

## 4. Findings
<Ranked by severity, then by how firmly they are known. Each in the finding format.
Every finding ID used anywhere in the report has its own entry here.>

## 5. How the findings connect
<Where one finding explains or blocks another. Short. Omit the body, not the heading,
if there are no connections: write "No connections to report.">

## 6. What this report is not
<Fixed wording below.>

## 7. Evidence and machine-readable copy
<Commands run, with dates and times: the look.py, speed.py and rules.py commands as they were run, with the shop's
address, and `<scratch>` in place of the scratch folder's path. Leave out report_check.py, which checks the report
rather than the shop. The pages looked at. The note on the model from
the model check. The review record, in one or two finished sentences: who reviewed it
(a separate helper or a second pass), how many rounds, and what changed. Write it last,
after the final round; until then a stand-in line is fine, and report_check.py will flag
it if it is left in. Then the JSON
block from section 5 of this guide.>

## 8. About this report
<One attribution line, below.>
```

**The line under the title.** A shop's owner reads it before anything else, so it holds four plain facts and nothing more. For the model, `rules.py model-check` gives the words in `for_the_report`: put `header` after "Model:" as it stands, and put `part_7` in part 7, where there is room to explain. It does not say what the person was asked or what they answered, and it does not use this skill's own names for kinds of work.

**Issues at a glance.** Many owners read only the top of a report, so it opens with the main issues in a few short lines that can be taken in at a glance. The detail stays in part 4 for anyone who reads on.

- **Group** findings that share a cause or a fix into one line. Write each line as one plain sentence about what could go wrong for the shop, in words an owner would use. Leave out IDs, header names and code: those are in part 4.
- **Short.** Eight lines at most, and no more than 25 words in a line. Red lines first, the most serious first, then Amber.
- **Red** if the line covers at least one finding rated Critical or High. **Amber** if every finding it covers is rated Medium.
- **Every** Critical, High and Medium finding is covered by exactly one line. Low and Information findings are not listed. The closing line counts all the findings by colour: red is Critical and High, amber is Medium, low-priority is Low, and notes are Information. Leave the closing line out only when part 4 is empty.
- **Never firmer than the findings.** If every finding a line covers is Inferred or Unavailable, the line carries the same doubt, with words such as "may", "could" or "could not be checked".
- **Record what each line covers** in the machine-readable copy, under `at_a_glance` (section 5).
- There is no green. A look at the public pages cannot show that a shop is fine, and a list of passes would read as a clean bill of health.
- The words "Red" and "Amber" carry the meaning, and the coloured dots only help.
- The colours are not a score. Do not add a colour for the whole shop, a count of reds as a grade, or a sentence about how healthy the shop is.

An example of the right size, for a shop with eight findings:

> - 🔴 **Red:** Google is told not to list the product pages, so customers searching for them will not find the shop.
> - 🟠 **Amber:** Pages are slow to start arriving and are sent uncompressed, which makes the shop slow on phones.
> - 🟠 **Amber:** Some AI search tools are asked to keep out, so they cannot show the shop's products.
>
> Part 4 explains each issue and what to do: 1 red, 3 amber, 3 low-priority and 1 note.

**Fixed wording when there is nothing to list.** If no finding is Critical, High or Medium, this line takes the place of the red and amber lines, as written. The closing count line still follows it whenever part 4 has any findings:

> No red or amber issues were found on the shop's public pages. This does not mean the shop is safe: part 2 says what could not be seen from outside.

**Fixed wording for part 6.** Use it as written:

> This is a read-only look at a shop's public pages, the same pages any visitor can open, on one day. It is not a security scan, not a penetration test, not a PCI DSS assessment and not an accessibility audit. It cannot see the shop's code, its server, its admin area, its database or which security fixes are installed. For those, the shop's code and server need checking by its developer or host, and a specialist scanner and a qualified assessor can do the rest.

**Attribution line for part 8.** One line, no more:

> Produced with Shop Window, an open check by EveryHost. Not affiliated with or endorsed by Adobe.

Do not add contact details, offers or links to services anywhere in the report. EveryHost's own offer comes from `scripts/next_step.py`. It is shown after the report, never in it.

## 5. The machine-readable copy

At the end of part 7, add one fenced `json` block so that findings can be loaded into a ticket system:

```json
{
  "report": "storefront-check",
  "format_version": 1,
  "address": "<the shop's address, as look.py gives it>",
  "checked_on": "<YYYY-MM-DD>",
  "seen_from": "public-storefront",
  "rules_checked_on": "<YYYY-MM-DD>",
  "rules_stale": false,
  "model": "<model that ran>",
  "platform": "<magento-2 | magento-1 | unknown>",
  "front_end": "<as recognised, or unknown>",
  "pages_looked_at": ["<the addresses of the pages looked at>"],
  "requests_made": 0,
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

It must agree with the written findings: same IDs, same labels, same count. Where a finding's Status line gives two labels, the copy gives both, firmest first, as `"verified, inferred"`. Write every text in the copy out in full; if one is too long, write a shorter sentence rather than cutting it. `requests_made` is the number look.py reports. `at_a_glance` has one entry for each line of the issue list, in the same order; when there is nothing to list it is an empty list, `[]`. No secrets, no cookie values, no customer data. `scripts/report_check.py` checks the agreement for you.

## 6. Writing style

- Write the summary for someone who owns the shop and does not write code. Explain a term the first time it appears, or avoid it.
- Write "What is wrong" and "What to do" for the developer who will act on it.
- Short sentences. No filler, no reassurance, no alarm.
- Dates in full (day, month and year).
- Quote addresses, headers and robots.txt lines exactly. Never quote a cookie's value, a customer's details or the admin address.
- If the storefront rules are stale, put their date beside every finding that depends on them.
- Never call the shop "secure", "fast", "compliant", "fully patched" or "up to date". The pages cannot show any of these.
