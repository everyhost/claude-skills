# Optional outside tools

Three widely used tools can add depth to a source-code check. They are optional. A report without them is complete, with their areas listed as not checked.

This skill wraps them. It does not copy them and never installs them.

## Conditions that apply to all three

1. **Already installed.** Check with `command -v <tool>`. If it is missing, record "not checked: tool not installed" and move on. Do not install anything.
2. **Tell the person before anything leaves the machine.** Say what will be sent and to whom, and offer to skip it.
3. **Running a tool from the project's own `vendor/bin/` folder runs code that came with the project.** That breaks the rule that the project's code is not run. Use a copy installed outside the project where there is one. Otherwise ask the person first, explain this in one sentence, and skip it if they do not say yes.
4. **Never paste raw output into the report.** Boil it down as described below.
5. **No tool is run with options that change files** (for example automatic fixing).

## Composer's audit

What it does: compares the installed packages with a public list of known vulnerabilities, and lists abandoned packages.

What leaves the machine: the names and versions of the project's packages go to the public package index's advisory service. Nothing else. Say this before running it.

```bash
composer --no-plugins --no-scripts audit --locked --format=json --working-dir "<project>"
```

- `--no-plugins --no-scripts` stops Composer loading code from the project.
- `--locked` reads the lock file, so `vendor/` does not need to exist.
- Exit code 0 means no advisories. 1 means findings. Anything else is an error: report it as not checked.

Boil-down: one finding per affected package (ID `PKG-ADVISORIES`), highest severity first, with the advisory identifier and link, the installed version and the first fixed version. Packages that come only from the publisher's private repository may have no public advisories, so "audit found nothing" is not proof of safety. Say so.

Offline alternative: skip it. `rulebook.py assess` already checks the lock file against the package minimums in the rulebook.

## The Magento coding standard

What it does: checks custom code against the publisher's published coding rules, including some security rules. It is a rule set for the PHP_CodeSniffer tool. It reads and reports.

```bash
phpcs --standard=Magento2 --report=json --extensions=php,phtml "<project>/app/code"
```

If `phpcs` or the `Magento2` standard is only available inside the project (`vendor/bin/phpcs`), condition 3 applies.

Boil-down (ID `EXT-STANDARDS`): group by rule. Report the ten rules with the most errors, security-related rules first, each with a count and up to three example locations. Give totals for errors and warnings. Thousands of style warnings are one Low finding, not a thousand.

## PHPStan

What it does: static analysis. It finds code that cannot work as written (wrong types, missing methods, unreachable branches) without running it.

```bash
phpstan analyse "<project>/app/code" --no-progress --error-format=json --memory-limit=1G
```

It uses the project's own settings file if one exists (`phpstan.neon`). Read that file first: a settings file can load extra code, in which case condition 3 applies even to a copy installed outside the project.

Boil-down (ID `EXT-STANDARDS`): group by message type and by module. Report the ten most frequent problems and any that sit in checkout, payment, login or order code. Note the analysis level used, because a low level finds little.

## Recording what was and was not run

In the coverage table of the report give each tool one row: run or not, and why not ("not installed", "person declined", "would have run project code"). In part 7 list each command run, with the date.
