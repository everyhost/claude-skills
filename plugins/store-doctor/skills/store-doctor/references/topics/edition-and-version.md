# Topic: edition, version and support

Do this topic first. The edition decides which of the other checks apply.

## Where the evidence comes from

- `edition` in the output of `project_facts.py` (read from `composer.lock`).
- `support`, `requirements` and `project_asks_for_php` in the output of `rulebook.py assess`.

Do not work out support dates yourself. The script does the date arithmetic and its `say` lines are written to be used.

## Checks

| ID | Look at | How to judge | Usual severity |
|---|---|---|---|
| `VER-EDITION` | `edition.id`, `edition.version`, `edition.status` | State edition and version. If only `composer.json` names it (status Inferred), say the installed version is unknown. | Information |
| `VER-SUPPORT` | `support.position` | `supported`: no finding beyond stating the end date. `extended-support` or `security-only`: finding, with the date and what that level does not include. `no-security-fixes` or `end-of-life`: finding. `unsupported-by-policy` (Mage-OS): finding, and the only one for being behind (see "Editions change the rules"). | High when no fixes are available. Medium when support is reduced. |
| `VER-BEHIND` | `support.patch_releases_behind` | More than zero means security releases have been skipped. Say how many and the date of the newest one in the rulebook. Not raised for Mage-OS, which has no numbered patch releases to count. | High if several behind or a known fix is missing. Medium if one behind. |
| `VER-NEWER-THAN-DATA` | `support.position` is `newer-than-data`, or `newer_than_data` is true | The project is ahead of the rulebook. Say exactly that. | Information |
| `VER-PRERELEASE` | `support.position` is `pre-release` | Pre-release software in a project meant for a live shop. | High |
| `VER-PHP-ASKED` | `project_asks_for_php` against `requirements.adobe_lists.php` and `requirements.makers_support_warnings` | Report what the project asks for, what the publisher lists for that line, and the PHP project's own dates. These are three separate statements. | Medium if the project allows a PHP version its maker no longer supports. Otherwise Information. |
| `VER-CLOUD-DEADLINE` | `support.cloud_deadline` | Only for Adobe's cloud hosting. State the publisher's deadline. | High if the date is within six months of the check. |

## Editions change the rules

- **Magento Open Source** gets security fixes only while a line is in regular support. Extended support is for the paid edition. The script already applies this. Make sure the report says it in words, because many shop owners assume the paid edition's dates apply to them.
- **Adobe Commerce** has more phases. Name the phase the script reports and what it does and does not include.
- **Mage-OS** supports only its latest release, and its version number does show the patch level. Do not apply the publisher's patch-file reasoning to it. See `security-patches.md`.
- **On Mage-OS, being behind is one finding.** "Not on the latest release", "out of support" and "needs an upgrade" are the same fact there, so it is written once, as `VER-SUPPORT`. Put how far behind, the release dates, the route (the latest release) and the answer to "can it wait?" inside that one finding and its line in the summary. The script lists `VER-BEHIND` and `UPG-WHY-NOW` in `support.do_not_raise` for such a shop, and `support.report_once` says why. Three High findings for one fact make a report look worse than the shop is and bury the things that are separate, such as a fix the script lists as missing.
- **Adobe's fully hosted service** has no project folder of this kind. If the folder is only front-end or integration code, say this check does not apply.

## Traps

- **A supported line is not a patched shop.** `VER-SUPPORT` passing says nothing about `security-patches.md`.
- **Publisher supported and maker supported are different questions.** The publisher can list a PHP or cache version that its own maker has stopped supporting. Report both. Do not merge them into one "supported: yes or no".
- **The PHP line in `composer.json` is a range the code accepts**, not the version the server runs. Label anything about the running version Unavailable.
- **"Newer than my data" is never "unsupported".** If the script says newer, the gap is in this skill's rulebook.
- **Stale rulebook.** If `freshness.any_stale` is true, every finding in this topic carries the data date, and none uses "latest" without it.
