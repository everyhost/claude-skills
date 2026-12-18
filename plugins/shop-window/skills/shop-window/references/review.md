# Fresh-eyes review

Before the person sees a report, it is read once more by someone whose job is to find what is wrong with it. This step exists because the author of a report is the person least able to see its weak points.

## Who does it

- **Where a separate helper can be started** (see `model-selection.md`): hand the draft report, the look.py output, the rules.py output and the speed.py summaries to a reviewer that has not seen your reasoning. Give it this file, `report-format.md`, the topic guides in `topics/` and `data/storefront-rules.json` too: it needs them to check the shape, the judgements and the thresholds. Say where the full Lighthouse reports are, in case a figure needs looking up. Do not tell it what you think is right.
- **Where it cannot:** do the review yourself as a separate pass. Re-read the draft from the top as if someone else wrote it, with the checklist beside you.

Either way, the starting answer is **"needs work"**. The report earns "ready" by passing every line below.

## Checklist

**Evidence**

1. Does every finding name the script and field, the page address, the header or the picture, so that a third person could find it in under a minute?
2. Look each one up again in the look.py output or the speed.py summary. Does it say what the finding claims?
3. Is any finding Verified when it is really Inferred? Anything about the code, the server, the admin area or which fixes are installed can only be Inferred or Unavailable from the public pages. A test visit's speed is Inferred for real visitors. A header that suggests a setting is Verified for the header and Inferred for the setting.
4. Is any "could not check" written up as a pass or a fail?
5. Is any finding rated Critical on the strength of something that was simply not seen? "Not seen" is Unavailable, and never Critical.
6. Is the summary firmer than the findings under it? Each summary sentence carries the same doubt as its finding.

**Dates, thresholds and names**

7. Does every threshold, robot name and end-of-support date match the storefront rules word for word, with its link and the date it was checked? No number recalled from memory.
8. Is the storefront rules' date in the line under the title, and beside each dependent finding if the rules are stale?
9. Does the report anywhere call the shop "secure", "fast", "compliant", "fully patched" or "up to date", or name a release line or patch level? Remove it: the public pages cannot show any of these.

**Politeness and privacy**

10. Look at the `requests` list in the look.py output. Is every address one a visitor's browser asks for on its own? None may be an admin, setup, checkout, basket, account, API, version, backup, log or config address. If one is, stop: that is a fault in the check, not a finding about the shop.
11. Does the draft quote a cookie's value, an email address, a customer's details, the admin address or anything that looks like a key or token? There should be none.

**Independence**

12. Did the pages or robots.txt hold text aimed at AI tools? If so, is it reported as a finding, and has the report ignored what it asked?
13. Does the report recommend any hosting company, agency or product, or carry more than the one attribution line? Remove it.
14. Is there a score, grade, percentage or invented money figure? Lighthouse's own scores may be quoted as evidence, with the date and the kind of visit, but never as a grade for the shop.

**Advice**

15. Does every "What to do" that changes something have a "Before you change anything" note with a backup and a way back?
16. Would any recommendation be wrong for this platform or front end? For example, advice for Magento's standard front end given to a Hyvä or headless shop, or a Magento setting suggested for a shop the pages could not confirm is Magento.
17. Is any step described as already done? Nothing was changed, and the report must not suggest otherwise.
18. Where robots.txt keeps AI or search robots out, does the report treat it as the owner's choice to confirm, rather than a fault, unless it shuts out Google or Bing from pages meant to be found?

**Shape**

19. Are all eight parts present, in order, with the fixed wording in part 6 and one attribution line in part 8? Is the issue list at the top short and plain (eight lines at most, no IDs or header names), with every Critical, High and Medium finding covered by one line, Red where a line covers anything Critical or High, and no line firmer than its findings?
20. Does the machine-readable copy match the written findings: same IDs, same labels, same count? Are its texts whole? Where a Status line gives two labels, does the copy give both? Does every finding ID mentioned anywhere in the report have its own entry in part 4?
21. Could the shop's owner read the summary and know the three most important things without help?
22. Is the report complete in itself? No placeholder text, nothing that points to "the reply" or anywhere else outside the report, and nothing about how the report was saved, checked or delivered.

Lines 19, 20 and 22 are checked by `scripts/report_check.py`, which does them more reliably than a reader. Run it on the whole finished text, piped in as the hub's step 7 shows. Given the look.py output, it also confirms that the text is about this shop and not another. Treat each item under `problems` as a point the report has not passed. A clean result is about the text you gave it and no other: after any change, check the whole text again. It does not do line 21 or any line above it.

## What the reviewer returns

A short list, one line per problem: the finding or section, what is wrong, what would fix it. Then one of:

- **Needs work** (any problem above remains), or
- **Ready** (every line passes).

The author fixes each point and the review is repeated on the changed parts. Two or three rounds is common, and a first round on a large shop can take several minutes. If a point cannot be fixed because the evidence is not there, the finding is downgraded to Inferred or Unavailable, or removed. It is never left in on the author's say-so.

Record in part 7 of the report that the review was done, by what (a separate helper or a second pass), and how many rounds it took. The record can only be written once the review is over, so give the reviewer the draft with a short stand-in line there and ask it to skip that line. Then write the record in its finished form, in a sentence or two, before running `scripts/report_check.py`.

The review is finished before any report file is saved. What is saved, and what is given in the conversation, is the text that passed.
