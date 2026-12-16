# Topic: upgrade readiness

Pulls the other topics together to answer: how hard will the next upgrade be, and what has to happen first? This topic does not perform or schedule an upgrade.

Do it last. It reuses the findings from every other topic.

## Where the evidence comes from

- `support` and `requirements` in `rulebook.py assess`.
- `data/system-requirements.json` (`self_hosted_latest_patch`, `upgrade_notes`, `known_contradictions`).
- `data/magento-releases.json` (`lines`, `schedule`).
- Findings already written under the other topics.

## Checks

| ID | Look at | How to judge | Usual severity |
|---|---|---|---|
| `UPG-WHY-NOW` | `support.position`, days left, any deadline | State the date that makes an upgrade necessary, from the rulebook. If the line is supported for a long time yet, say so: not every shop needs to upgrade now. On a Mage-OS release behind the latest this is the same fact as `VER-SUPPORT`, so it is not raised (`support.do_not_raise`): answer "why now" and "can it wait" inside `VER-SUPPORT` and the summary. | Matches `VER-SUPPORT` |
| `UPG-TARGETS` | Supported lines in the rulebook newer than the installed one | List the realistic targets with their support end dates. Do not pick one for the owner. Say what each choice buys in time. On Mage-OS there is one supported target, the latest release in `support.latest_in_data`: name it, with the data date. | Information |
| `UPG-SOFTWARE-GAP` | What the project asks for (PHP and anything visible in hosting files) against the target line's row in the requirements data. On Mage-OS, against Mage-OS's own list instead (`support.differences_from_adobe`) | List, item by item, what would have to change underneath the shop, in the order it must happen (the publisher says some items must be upgraded before the shop itself). What the server actually runs is Unavailable. Say which publisher's list you used. | Information, or Medium when several items must move |
| `UPG-BIG-JUMP` | `upgrade_notes` for the target line. On Mage-OS, `support.upgrade_base` first | Some releases change much more than usual. Quote the note and name which custom modules touch the affected areas. The note describes the step from the publisher's release before, so it applies only to a shop that has not made that step. On Mage-OS the script works this out (see "Mage-OS and the publisher's notes"). | Medium when custom code touches those areas |
| `UPG-CUSTOM-CODE-RISK` | Findings `EXT-CORE-CLASS-REPLACED`, `THM-CHECKOUT-OVERRIDES`, `EXT-LEGACY-INSTALL-SCRIPTS`, counts of overrides | These are the things that break in upgrades. Summarise them as a list of work, not a score. | Medium |
| `UPG-EXTENSIONS-UNKNOWN` | Third-party extensions | Whether each extension has a release for the target line cannot be known from the folder. Say so, and say that each vendor must be asked or their release notes read. | Unavailable |
| `UPG-BLOCKERS` | Findings such as `PKG-NO-LOCK`, `PKG-UNPINNED`, `CFG-SECRETS-FILE-IN-PROJECT` | Things to put right before any upgrade starts. | As the original finding |
| `UPG-SAFETY-NET` | Ask the person. Nothing in a folder shows it | Is there a tested backup, a way to restore it, and a staging copy to try the upgrade on? If unknown, write it as an open question at the top of the readiness list. | Unavailable |
| `UPG-TOOLING` | Edition | The publisher offers an upgrade-compatibility tool for the paid edition only. Mention it where it applies. Do not suggest it for editions that do not have it. | Information |

## Mage-OS and the publisher's notes

Each Mage-OS release is built on one of the publisher's releases, and several Mage-OS releases in a row are built on the same one. The publisher's upgrade note for a release describes the change from the publisher's release before it. So whether that note says anything about a Mage-OS upgrade depends on whether the upgrade changes the base, and the script decides it from the rulebook:

- `support.upgrade_base` names the base of the installed release and of the latest, and says whether the publisher's note describes this move.
- **Same base:** the note does not describe this move, because the shop made that change when it reached this base. Where Mage-OS's own first number is the same too, the script lists `UPG-BIG-JUMP` in `support.do_not_raise`. What does change is in Mage-OS's own release notes: pass on `support.latest_release_note`, with its condition, inside `VER-SUPPORT`.
- **Same base, but a new first number in Mage-OS's own numbering:** the publisher's note still does not apply. The script does not rule the finding out here, because Mage-OS's own notes for that release might justify it. The rulebook holds no such note, so do not fill the gap: say the developer should read Mage-OS's release notes for it.
- **Different base:** the note does describe code that changes, so `UPG-BIG-JUMP` can be raised from it. Its lines about required software are the publisher's list, not Mage-OS's.

The same holds for the requirements table. It is the publisher's list. Mage-OS publishes its own, and the two differ even for the same code. A Mage-OS report that quotes the publisher's table as what the shop needs is wrong in a way the shop's developer will spot at once, and after that they will trust the rest of the report less.

## How to present it

Give a short ordered list under a heading "Before an upgrade", then one under "During planning". Each line points to the finding it comes from. No effort totals, no day counts, no percentages: the folder does not contain enough to estimate honestly.

## Traps

- **Do not turn this into a recommendation to upgrade for its own sake.** If the line is supported and patched, the honest answer may be "no urgent need; next decision point is <date>".
- **The built-in backup feature is deprecated and normally unused**, so finding no backups in the project proves nothing. Backups are a hosting matter: ask.
- **Requirements differ between the publisher's editions and Mage-OS** even for the same underlying code. Use the row for the edition in front of you and say which list you used. The script says so in `support.say` for every Mage-OS shop.
- **Planned release dates in the rulebook are the publisher's plans.** Say "planned" when quoting one.
- **Keep the condition on a release note.** A note such as `support.latest_release_note` often says that something happens only on shops set up a certain way. Pass the condition on with the consequence: say which shops it applies to and how the developer can tell whether this is one of them. "Everyone will be logged out" and "everyone will be logged out if the shop is set up this way" are different warnings, and the first one is wrong for most readers.
