# Topic: security patch position

The question owners ask is "are we patched?". From a project folder the honest answer has three parts: what the version number proves, what patch files suggest, and what cannot be known.

## Where the evidence comes from

- `support` in `rulebook.py assess`: `patch_releases_behind`, `known_fixes_missing_from_this_release`, `fixes_a_version_number_cannot_show`, `edition_note`.
- `patch_file_evidence` in the same output, and `patch_files_in_project`, which gives the wording to use and any fault seen in the patch files themselves.
- `packages_below_a_security_minimum` in the same output.
- `patch_evidence.files` and `composer.declared_patches` in `project_facts.py`.
- `data/security-patches.json` for the bulletins, links and what to do after patching. Quote from it. Do not recall bulletin details from memory.

## How fixes reach a shop

The publisher delivers security fixes in more than one way, and only one of them changes the version number:

- a **numbered patch release** changes the version number;
- an **isolated security patch** and a **hotfix** arrive as patch files and leave the version number as it was.

So a version number can prove a shop is *missing* fixes. It can never prove a shop has all of them. The rulebook lists which fixes currently fall in the second group.

## Checks

| ID | Look at | How to judge | Usual severity |
|---|---|---|---|
| `SEC-KNOWN-FIX-MISSING` | `support.known_fixes_missing_from_this_release` | The installed release predates a named fix. Verified that the release predates it. A separately applied hotfix would not show, so say that. Give the bulletin link from the data file. | High. Critical if the data file says the flaw is being exploited. |
| `SEC-PATCH-FILES-UNCONFIRMED` | `support.fixes_a_version_number_cannot_show` with `patch_file_evidence` | For each fix: is there a matching patch file in the project? Report the ones with files as Inferred (intended), the ones without as Unavailable (not evidenced). | High when a fix the data file marks as exploited has no file. Medium otherwise. |
| `SEC-CANNOT-APPLY-YET` | `patch_releases_behind` above zero together with patch-file fixes outstanding | Patch files of this kind need the newest numbered release underneath them. Being behind blocks them. | Reported inside `VER-BEHIND` or as its own High finding. |
| `SEC-PACKAGE-MINIMUM` | `packages_below_a_security_minimum` | An add-on package is below the version a bulletin names. Give the bulletin and the condition under which it matters, from `packages_note`. | As the bulletin rates it. Use Medium if unsure. |
| `SEC-AFTER-PATCHING` | The `after_patching` field of a bulletin that already stands behind another finding in this report | Some flaws need more than a patch, for example changing keys and passwords if the shop was exposed while unpatched. Pass this on. It never stands alone: if no finding in the report rests on that bulletin, the bulletin is not relevant to this project. | Information, attached to the related finding. |
| `SEC-LIVE-STATE-UNKNOWN` | Always | What is applied on the live shop cannot be seen from a folder. Say how to find out, from `checking_the_live_shop` in the script output: the publisher's own checking tool where the edition has one, run by the shop's developer, with the side effects that block lists. Say the tool reports only what that block says it reports. See "What a checking tool can be promised to show" below. | Unavailable. Always present. |

## The words that matter

- Never write "fully patched", "up to date" or "secure" on the strength of a version number. If the numbered release is the newest in the rulebook, write: "On the newest numbered patch release as of <data date>. Fixes delivered as patch files: not confirmed."
- When patch files are present, write "the project includes patch files for <which>" and add the first line of `patch_files_in_project.say`: a patch file shows what the team meant to apply, and does not prove it is applied on the live shop. Put that sentence in the finding itself and in the summary if the summary mentions the files. A reader who sees "patch file found" without it will take the fix as done, which is the one thing a project folder cannot show.
- When the same output lists `faults`, raise `PKG-PATCH-SETUP` (see `composer-packages.md`) and say so wherever the report counts that file as present. A fix whose file is cut short, or listed for the wrong package, is further from being in place than its name suggests.
- When they are absent, write "no patch file found for <which>". Absent from the folder is not the same as absent from the shop: some teams apply patches during deployment from another place. Label it Unavailable and say what would settle it. Because nothing shows the fix is missing, this is High at most, however serious the flaw: Critical is for a fix the evidence shows is missing.
- If the person asks for a straight yes or no, give the straight answer the evidence supports: "Not confirmed. Here is what is known and what would confirm it." A confident wrong yes is the worst outcome this skill can produce.

## What a checking tool can be promised to show

A report that says "run this tool and it will tell you" is making a promise on the publisher's behalf. Make it only where the rulebook records that the publisher says so.

- `checking_the_live_shop.reports` is what the publisher says its tool reports. Use those words.
- Where the block has a `separate_hotfix` entry, the publisher's pages do not say the tool covers that hotfix. Say exactly that: the tool is for the monthly patches, and for the hotfix the developer should follow the check on the publisher's own page for it, linked from the data file. Pass on the limits the entry gives, such as a check the publisher offers for one kind of hosting only.
- Never fill the gap with what a tool of that kind would probably do. In testing, three reports in four told the owner the tool would list the hotfix. The publisher's pages do not say so, and an owner who is told "the tool shows nothing missing" may stop looking.
- Do not fill it the other way either. "The tool will not show the hotfix" is also a claim the publisher has not made. The sentence the evidence supports is "the publisher does not say this tool covers the hotfix".

## Mage-OS

Mage-OS folds the publisher's patch files into its ordinary releases, so its version number does show the patch level, and it supports only its latest release. For a Mage-OS project:

- judge by `support.position`;
- raise no finding named in `support.do_not_raise`. The script decides that list, not you. It always holds the patch-file findings, because Mage-OS has no patch files to look for. It also holds `SEC-KNOWN-FIX-MISSING` and `SEC-AFTER-PATCHING` unless the script lists a fix under `support.known_fixes_missing_from_this_release`. That key is simply absent when there is nothing to list;
- when the script does list a fix there, the installed release is older than the release that first carried it. Raise `SEC-KNOWN-FIX-MISSING` for it as you would for any edition, and attach its after-patching advice;
- when it lists none, no patch or hotfix from the publisher is relevant to this project. Build no finding, no summary point and no question for the developer on one. That includes asking whether the live shop once ran an older release: what the live shop runs, or ran, is `SEC-LIVE-STATE-UNKNOWN` and nothing more. `SEC-PACKAGE-MINIMUM` is separate and applies as for any edition, because the script works it out from the packages in the lock file. So is `PKG-PATCH-SETUP`, which is about patch files the team added themselves;
- do not suggest the publisher's patch-checking tool, which Mage-OS does not ship;
- give the latest release as the route for every fix, by its number from `support.latest_in_data`. Each missing fix also carries `get_it_by_upgrading_to`. The release that first carried a fix explains why the fix is missing here. It is not where the shop should go: Mage-OS supports only its latest release, so stopping at an older one leaves the shop unsupported again on the day it arrives.

Mage-OS releases build on each other. The rulebook notes which older release first carried a particular fix. That note tells you when the fix arrived. It does not mean later releases lack it, so never read it as a gap in a newer release, and never write that a later release "probably" or "is inferred to" carry it as a reason to raise something. If the script lists nothing as missing, the patch position of a Mage-OS project comes down to one question, whether it is on the latest release, plus the standing `SEC-LIVE-STATE-UNKNOWN`. The script's `say` lines give the wording.

Why this is so firm: a report that raises a hotfix finding on a Mage-OS shop several releases past the fix reads well and is wrong. It sends the owner to change every key and password for no reason the evidence gives. In testing this happened twice.

Mage-OS also releases often, so "latest" goes out of date quickly. Give the data date with it every time, and tell the reader to confirm on the Mage-OS releases page (the link is in `data/mage-os.json`).

## Traps

- **Do not probe.** This skill never sends test requests to a shop to see whether a flaw is present.
- **Quality patches are not security patches.** A list of applied quality patches says nothing about security fixes.
- **Bulletin details date quickly.** If the rulebook is stale, say so beside each of these findings and point to the publisher's bulletin list.
- **Names given by security firms** (catchy names for flaws) may appear in the data file. Use the bulletin and CVE identifiers as the main reference and the nickname only as an aid.
