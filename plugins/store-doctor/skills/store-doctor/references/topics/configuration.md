# Topic: configuration files

Two files hold a shop's set-up. `app/etc/config.php` is the shared part and belongs in version control. `app/etc/env.php` holds passwords and keys for one particular server and does not.

## Where the evidence comes from

- `config_files` and `version_control` in `project_facts.py`.
- `js_bundling` in `rulebook.py assess`.
- `app/etc/config.php`, which is safe to open. `app/etc/env.php` and `auth.json` are **not** opened: use only what the script reports.

## Checks

| ID | Look at | How to judge | Usual severity |
|---|---|---|---|
| `CFG-SECRETS-FILE-IN-PROJECT` | `env_php.present`, `auth_json.present_in_project`, with `version_control` | Tracked by git (Verified), or present and not ignored (Inferred): the passwords and keys in it are in the project's history and reach everyone with a copy. Present but ignored is normal and is not a finding. | Critical if Verified as tracked. High if Inferred. |
| `CFG-ROTATE-AFTER-EXPOSURE` | Follows from the check above | Removing the file is not enough: the values stay in the history. They need changing. List which kinds are present from `present_or_not` (never the values). | Part of the finding above |
| `CFG-DEPLOY-MODE` | `env_php.shown.MAGE_MODE` | Developer mode shows detailed errors to visitors and is slow. The file may belong to a developer's machine, so the consequence for the live shop is Inferred. | Medium (Inferred) |
| `CFG-ADMIN-PATH-DEFAULT` | `env_php.admin_path_is_default` | The admin area is at the well-known default address. The publisher advises a non-default one. Do not print the address when it is not the default. | Low |
| `CFG-JS-BUNDLING-RISK` | `js_bundling` in the assess output | On the releases the rulebook names, bundling and minifying scripts can stop checkout working. If the settings are on in `config.php`, raise it: at the scope it is set for, that file is used in place of the database, so do not write that it "depends on database settings". What stays open is in `js_bundling.note`. If they are not visible, say they could not be seen, and where else they can be set, from the same note. | High when switched on, on an affected release. Otherwise Information. |
| `CFG-SENSITIVE-DUMPED` | `config_php.holds_dumped_settings`, then skim key names in `config.php` | Settings that look like passwords, keys or tokens written into the shared file. Report the key name, not the value. | High |
| `CFG-SERVICE-NAMED` | `env_php.shown` cache and session entries | Which cache and session stores the file names. Compare with the publisher's list through `requirements` in the assess output. A store the publisher no longer lists is worth a line. Inferred at most. | Low or Information |
| `CFG-MAINTENANCE-FLAG` | `maintenance_flag` | A maintenance flag file kept in the project could switch the shop off on deploy. | Medium if tracked |

## Reading the version-control result

See `../modes/source-code.md`. In short: `git ls-files (verified)` supports Verified. `inferred from .gitignore only` supports Inferred at most, and the finding says what would confirm it (running `git ls-files app/etc/env.php auth.json` in the repository, which only reads).

## Traps

- **Do not open the secrets files to "confirm".** The script's report is the evidence. Opening the file puts its contents where they should not go.
- **Never repeat a value** from these files, including host names, database names and user names. Kinds of thing only: "a database password", "the encryption key".
- **An `env.php` in a project folder may be a local copy** with test passwords. That lowers the consequence, not the finding: the habit of committing it is the problem, and nobody can tell from outside which passwords are real.
- **Settings missing from both files are not "off".** Most settings live in the database, which this check cannot see.
- **A setting that is in `config.php` is not decided by the database.** The publisher's order is: environment variables, then `env.php`, then `config.php`, then the database. So for a value seen in `config.php` the doubt is not "the database may say otherwise". It is whether the live shop runs this file, whether `env.php` or an environment variable sets it differently, and whether one website or store view has a value of its own (the publisher's page gives the order without saying how it works across those). `js_bundling.where_a_setting_comes_from` carries the publisher's wording and the rulebook holds the source. Getting this the wrong way round sends a developer to look in the one place that cannot be the cause.
- **Do not recommend switching on script bundling or minifying** without first checking the `js_bundling` result for the installed release.
