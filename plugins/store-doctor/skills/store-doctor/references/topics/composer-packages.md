# Topic: Composer packages

Composer is the tool that fetches the shop's code. Its two files say what the project asks for (`composer.json`) and exactly what was installed (`composer.lock`).

## Where the evidence comes from

- `composer` and `packages` in `project_facts.py`.
- `patch_files_in_project` in `rulebook.py assess`, when the project holds patch files.
- The two files themselves, which are safe to open.
- Optionally Composer's own audit (see `../external-tools.md`). It contacts an outside service, so the conditions in that file apply.

## Checks

| ID | Look at | How to judge | Usual severity |
|---|---|---|---|
| `PKG-NO-LOCK` | `composer.composer_lock` is `missing` | Without a lock file two installs of the same project can differ, and nothing here can be verified. Most other checks become Unavailable. | High |
| `PKG-LOCK-OUT-OF-STEP` | `composer.required_but_not_in_lock` | A package is asked for but absent from the lock file. The lock file was not refreshed after a change. | Medium |
| `PKG-UNPINNED` | `composer.loose_requirements`, and `unpinned` on any extension | A package follows a moving branch instead of a numbered release. Any install can pull in untested code. | Medium. High for anything that touches checkout or payment. |
| `PKG-MIN-STABILITY` | `composer.minimum_stability` is not `stable` and `prefer_stable` is not true | The project accepts unfinished releases of every package. | Medium |
| `PKG-ABANDONED` | `packages.abandoned` | The maintainer has marked the package abandoned. No fixes will come. | Medium. High if it handles payment, login or customer data. |
| `PKG-REPO-CREDENTIALS` | Open `composer.json` and look at `repositories` | An address with a user name and password or token written into it puts a credential in version control. Report the host only. Never quote the credential. | High |
| `PKG-EXTENSION-COUNT` | `packages.third_party_extension_count`, `extension_vendors` | Context for upgrade cost. No number is "too many". | Information |
| `PKG-DEV-TOOLS` | `packages.notable_tools`, `composer.require_dev` | Which checking tools the project already has. Useful for `../external-tools.md`. | Information |
| `PKG-PATCH-SETUP` | `patch_files_in_project.faults` | A patch file that cannot do its job as it stands: its contents are not whole (`not-whole`), or it is listed for one package and changes files in another (`listed-under-another-package`). One finding for all the files with a fault. The script reads the files and gives the wording in `say`. | High when the file is for a security fix. Medium otherwise. |
| `PKG-ADVISORIES` | Composer's audit, if run | Known vulnerabilities in installed packages. Only if the conditions in `../external-tools.md` are met. Otherwise record as not checked. | As the advisory rates it |

## Traps

- **Real projects have hundreds of packages.** Do not list them all in the report. Name the ones a finding is about.
- **A package from the shop platform's own vendor is not "third-party".** The script already separates them.
- **A package being old is not a finding by itself.** Old and abandoned, old and unpinned, or old and named in an advisory is.
- **Whether development packages are installed on the live server** cannot be seen from a folder. Do not raise it as a finding. Mention it under what could not be checked if relevant.
- **No fault found is not "the patches work".** The script reads the patch files and the list of patches. It does not try them, and it cannot see files that are fetched from a web address.
- **A patch fault is about the project, not the live shop.** The team may have applied the same fix another way. Say what is wrong with the file, and leave the live shop to `SEC-LIVE-STATE-UNKNOWN`.
- **Do not run `composer install`, `update` or `require`.** They change files and can run code from the project.
