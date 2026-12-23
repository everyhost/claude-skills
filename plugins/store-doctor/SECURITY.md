# Security

## What the skill reads

A project folder, on the machine where the AI tool is running. The helper scripts read:

- `composer.json` and `composer.lock`
- `app/etc/config.php`
- `app/etc/env.php`, for its structure and a short published allow-list of harmless settings only
- folder and file names under `app/code`, `app/design` and the patch folders, and module settings files
- `.gitignore`, and the names of hosting and tooling files

The allow-list is at the top of `skills/store-doctor/scripts/project_facts.py`.

## What it never does

- No writes, anywhere in the project. The PDF helper (`pdf/make_pdf.py`) writes only the HTML and PDF copies of a checked report, to a folder you name, and refuses a folder inside the project.
- No network calls from the helper scripts. The EveryHost part after the report (`scripts/next_step.py`) is printed from a price list inside the skill. Nothing about the shop is sent to EveryHost, and nothing you say about its host or size leaves the conversation.
- No running of the project's own code. The fact-gathering scripts may start one outside program, `git ls-files`, which reads, and `--no-git` switches that off. The PDF helper starts a Chrome-family browser that is already installed, with a new empty profile, to print the report page; the page loads nothing from outside.
- No printing of values from `env.php`. `auth.json` is never opened.

## Limits you should know about

- An AI model follows the instructions. It is not a sandbox. The promises above are enforced in the scripts, and are instructions everywhere else. Use your tool's own permission settings (for example a read-only mode) as the real guard.
- Whatever the AI tool reads is sent to that tool's provider. That is why the scripts strip secrets before printing.
- The pattern list that spots text aimed at AI tools is a net, not a guarantee.
- The report is not a malware scan, a penetration test or a PCI DSS assessment.

## Reporting a problem

Please tell EveryHost through the contact form at https://everyhost.co.uk/contact-us and say it is about Store Doctor. Please leave out passwords, keys and customer data.
