# Security

## What the skill fetches

Only a shop's public pages, the way a visitor's browser would. `scripts/look.py` makes at most 24 requests, at least one second apart, under its own name (`ShopWindow/1.1.0` in the user agent):

- `robots.txt`, the home page, one category page and one product page (each twice, to see whether the page cache answers), and up to three more pages the person names
- the plain http address, once, without following it
- the sitemap, `/llms.txt` and one stylesheet

`scripts/speed.py` then opens the home page and one product page in Chrome through Lighthouse, as a first-time visitor's browser would: six loads of the home page (three phone, three desktop) and three of the product page, each fetching the pictures, scripts and styles the page asks for. It then cuts the saved whole-page pictures into screen-high pieces with Chrome, from the saved pictures alone, with every web address blocked.

The full list, and why, is in `skills/shop-window/references/how-it-looks.md`.

## What it never does

- It never logs in, submits a form or adds to a basket. look.py never runs the shop's scripts; Lighthouse runs them only as any visitor's browser does when it opens a page.
- It never asks for an admin, setup, checkout, basket, account, API, version, backup, log, config or hidden address, even if one is named or a page redirects to it. The list is at the top of `scripts/look.py`.
- It never guesses addresses to see what is there, and it does not try again another way when a shop turns it away.
- It never looks at addresses on a private network. (The automatic tests use a hidden switch to reach their own test shops on 127.0.0.1.)
- It never keeps a cookie's value, only its name and flags.
- It never changes anything on the shop or the server.

## What it sends where

- **The shop:** look.py's requests and Lighthouse's page loads above, nothing more.
- **Google PageSpeed Insights:** only if Lighthouse is not installed and the person agrees. It sends the public address of the page being measured.
- **Your AI provider:** what Claude reads, as in any Claude Code session. That is the shop's public pages and the scripts' output.
- **EveryHost:** nothing. The EveryHost part after the report (`scripts/next_step.py`) is printed from a price list inside the skill, and nothing you say about the shop's host or size leaves the conversation.

## What it writes on your computer

A scratch folder that the check makes for itself, holding the facts it gathered, Lighthouse's report and pictures of the pages, and those pictures cut into pieces. Nothing else. `scripts/speed.py` runs Lighthouse with a new, empty browser profile, which is removed afterwards.

## Limits you should know about

- An AI model follows the instructions. It is not a sandbox. The request limit and the never-fetch list are enforced in `look.py`; the rest are instructions. Use your tool's own permission settings as the real guard.
- The pattern that spots text aimed at AI tools is a net, not a guarantee.
- The report is not a security scan, a penetration test, a PCI DSS assessment or an accessibility audit. It cannot see the shop's code, server, admin area or database.

## Whose shop

Use Shop Window on shops you own or look after, or have been asked to check. Its requests are the same kind a visitor makes while browsing a few pages, but a shop's owner may still not expect them.

## Reporting a problem

Please tell EveryHost through the contact form at https://everyhost.co.uk/contact-us and say it is about Shop Window. Please leave out passwords, keys and customer data.
