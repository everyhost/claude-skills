<p align="center">
  <img src="assets/everyhost-claude-skills-banner.jpg" width="100%" alt="EveryHost on GitHub. Claude Code skills. Free to use. Open source under the MIT licence. A hand-drawn night scene of two people refitting a shopfront while a third carries boxes in.">
</p>

# EveryHost Claude Code skills

Skills are add-ons for [Claude Code](https://code.claude.com/docs), Anthropic's coding assistant. Each one teaches Claude a job step by step. This repository is a Claude Code plugin marketplace called `everyhost-skills`: add it once, then install the skills you want.

There is more about these skills at [everyhost.co.uk/claude-skills](https://everyhost.co.uk/claude-skills).

## Skills

| Skill | What it does |
|---|---|
| [site-refine](plugins/site-refine/skills/site-refine/SKILL.md) | Refines the design, layout, images and wording of a website that is already live, without a rebuild, while protecting the pages that rank. It never deploys. |
| [store-doctor](plugins/store-doctor/skills/store-doctor/SKILL.md) | A read-only check-up of a Magento Open Source, Adobe Commerce or Mage-OS shop's code. The serious issues come first, marked red or amber, with evidence for each. It never changes anything. |
| [shop-window](plugins/shop-window/skills/shop-window/SKILL.md) | For Magento shops only. A read-only check of the shop from its public web address, the way a visitor's browser sees it: HTTPS, caching, speed, search engines, AI search, accessibility basics and the phone layout. Red and amber issues first, with evidence for each. It never logs in or changes anything. |

## Install

You need [Claude Code](https://code.claude.com/docs). Pick one of these three ways, and install the skills you want.

### 1. One command in your terminal

Needs Claude Code v2.1.292 or later. Check with `claude --version` and update with `claude update`.

```bash
claude plugin install site-refine --marketplace everyhost/claude-skills
claude plugin install store-doctor --marketplace everyhost/claude-skills
claude plugin install shop-window --marketplace everyhost/claude-skills
```

Each command adds the `everyhost-skills` marketplace, if it isn't there yet, and installs that plugin in one go.

### 2. From inside Claude Code

```text
/plugin marketplace add everyhost/claude-skills
/plugin install site-refine@everyhost-skills
/plugin install store-doctor@everyhost-skills
/plugin install shop-window@everyhost-skills
```

### 3. Copy the skill by hand

```bash
git clone https://github.com/everyhost/claude-skills.git
cp -r claude-skills/plugins/site-refine/skills/site-refine ~/.claude/skills/
cp -r claude-skills/plugins/store-doctor/skills/store-doctor ~/.claude/skills/
cp -r claude-skills/plugins/shop-window/skills/shop-window ~/.claude/skills/
```

Store Doctor and Shop Window need nothing else. Each has three optional helpers in its `agents/` folder (`plugins/store-doctor/agents/`, `plugins/shop-window/agents/`): copy them to `~/.claude/agents/` if you want them, but the skills work without them.

For site-refine, this copies the skill only, without the run guard hook that the plugin adds (see [The run guard](#the-run-guard)). To add the hook yourself, put this in the `hooks` section of `~/.claude/settings.json`:

```json
"Stop": [
  {
    "hooks": [
      {
        "type": "command",
        "command": "python3 -I \"$HOME\"/.claude/skills/site-refine/scripts/runguard.py hook",
        "timeout": 15
      }
    ]
  }
]
```

## Running it

Installed as a plugin, the command is `/site-refine:site-refine`: the plugin's name, a colon, then the skill's name. Plain `/site-refine` also works, as long as you have no other skill or command with that name. Copied by hand, it is `/site-refine`.

You can also ask in plain words, for example "refine the design of example.com", and Claude should pick the skill up by itself.

Store Doctor works the same way: `/store-doctor:store-doctor` as a plugin, `/store-doctor` copied by hand, or in plain words, for example "check the shop in ~/projects/myshop".

So does Shop Window: `/shop-window:shop-window` as a plugin, `/shop-window` copied by hand, or in plain words, for example "check the storefront of https://shop.example/".

## What site-refine does

You give it a domain and answer a few setup questions once. Answering them approves the routine steps of the run, so it carries on through these stages without asking again:

- **Stage 0, intake:** the domain, the pages in scope, a Search Console export if you have one, how many paid AI image edits it may make (none by default) and whether to install Lighthouse.
- **Stage 1, snapshot:** reads the site (up to 30 pages) and records titles, headings, structured data, links, alt text and text, then takes screenshots of the pages in scope at phone (390), iPad (820) and desktop (1440) widths and measures their Lighthouse speed scores.
- **Stage 2, rankings and AI citations:** works out which pages rank and which passages AI tools quote, then checks ChatGPT, Perplexity, Google and Gemini in your own browser.
- **Stage 3, lock and back up:** locks everything that ranks or is quoted, and backs up the live site, your project files and, if you give it access, the server copy.
- **Stage 4, expert review and design direction:** reviews desktop and phones separately, collects ideas for what would make the site look made by people rather than a template, then settles on a design direction and a picture plan before anything is built.
- **Stage 5, two proposals:** builds "Polish" and "Lift" on your own computer, each with a desktop plan and a phone plan. Lift follows the design direction in full, with the same sections, headings and words as today.
- **Stage 6, self-checks:** at least two rounds per proposal, each against seven gates and with a fresh reviewer, plus a Today and After picture of each part of the page a change touches.
- **Stage 7, final audit:** checks that the run is complete and consistent.
- **Stage 8, hand-over:** a plain-English report (HTML and PDF), led by pictures: what it found, the design direction, every change people can see as Today and After pictures with the reason for it, plus a side-by-side comparison page.

It never deploys and never changes the live site. Putting a proposal live is your decision and your job.

When a run is finished you can ask for more on top of a proposal, for example "keep those changes and go further". It then builds a third proposal on that one instead of starting again.

The skill aims to keep PageSpeed (Lighthouse) scores near 100. Those numbers are targets, not promises: scores vary from run to run and depend on your site, hosting and network.

A full run takes a while and uses a fair amount of your Claude usage.

## The run guard

The plugin adds one [hook](https://code.claude.com/docs/en/hooks-guide.md), a small script that Claude Code runs by itself. Each time a session tries to end its turn, the hook checks whether that session started a site-refine run that hasn't finished. If not, it does nothing. If so, it tells Claude to carry on with the next stage, so a long run doesn't stop halfway and wait for you to type "carry on".

- It only holds the session that started the run.
- It lets go by itself if that session tries to stop 6 times in a row with nothing new written (it is stuck, not busy), or once the run is 36 hours old, and writes the reason in `RUN-GUARD.txt` in the run folder.
- Esc still interrupts as normal. Asking Claude to stop or pause works too.
- It keeps its records in `~/.claude/run-guard/`.
- To turn it off, disable the plugin: `claude plugin disable site-refine@everyhost-skills`.

## What site-refine needs

- Claude Code. Built and tested in the Claude desktop app on macOS. Some steps use desktop app features where they are there (the browser pane, sending files to you, push notifications), and the AI-citation check uses [Claude in Chrome](https://code.claude.com/docs/en/chrome.md).
- Python 3, Node 22 or later, Google Chrome, git, rsync and shasum. Chrome is looked for in its macOS location; elsewhere, set `CHROME_PATH`.
- The Lighthouse command-line tool (`npm install -g lighthouse`). The skill offers to install it at the start. Without it, proposals on your computer can't be measured for speed.
- Optional: wget (to copy the live site for the backup), SSH access to your server (to back up the server copy), cwebp (smaller pictures in the report, and the whole-page strips in its design section), and avifenc or ffmpeg (for image formats).
- Optional: a Google Gemini API key in `GEMINI_API_KEY`, for AI edits of the site's own photos. Each edit costs money, and a run makes no more than the number you agree at the start.

## What site-refine sends where

- **The website you name:** read politely, about one request a second, and copied for the backup.
- **Google PageSpeed Insights:** only if Lighthouse isn't installed. It sends the page addresses.
- **Google Gemini:** only if you allow paid image edits. It sends the photo and the instructions.
- **ChatGPT, Perplexity, Google and Gemini:** through your own Chrome, it searches for your brand and topics to see whether the site is quoted. Those searches show in your own accounts' history.

Everything else stays on your computer.

## What site-refine changes on your computer

- It works in `<your project>/site-refine/`, or `~/projects/<domain>/site-refine/` if there is no project folder, and adds that folder to the project's `.git/info/exclude` so it never gets committed by accident.
- In a git project, it makes two git worktrees on branches `site-refine/a-polish` and `site-refine/b-lift`. It never commits.
- It adds preview entries to the project's `.claude/launch.json`.
- Backups are saved in the run folder without encryption. They can include your project's `.env` files and server config files with passwords in them, so keep that folder private.

## What Store Doctor does

Point it at a copy of a shop's project folder on your computer (the folder with `composer.json`). It reads the code and writes a report on:

- edition, version and support dates
- security patches, including the fixes a version number cannot show
- Composer packages
- extensions and custom code
- configuration files
- theme and front end
- upgrade readiness

The report starts with a short list of the issues that need attention, each marked red (serious) or amber (worth a look). There is no score and no green. Below the list, every finding gives its evidence (the file and line), says whether it is verified, inferred or could not be checked, what it means for the business and what to do. Before you see the report, Claude rereads it against the evidence and a script checks it against its own findings.

You get the report in the conversation, and it is saved with a branded web page and PDF copy, in a folder you choose outside the project. If you don't choose one, it uses your Documents folder.

### The part from EveryHost at the end

After the report, Store Doctor shows a separate part from EveryHost, who make it. It is an advert and says so. It lists the main issues again, says what moving to EveryHost would and would not fix, suggests a server with its price and explains how a move works.

- It is printed after the check is finished. It is never in the report or the PDF, and it has no effect on the findings.
- At the start Store Doctor asks whether EveryHost already hosts the shop and roughly how big it is, and carries on without waiting. If EveryHost hosts the shop, this part is left out.
- It comes from a price list inside the skill. Nothing about your shop is sent to EveryHost.
- If you don't want to see it, say so and it is left out.

Its support dates, patches and requirements come from a dated rulebook in the skill. Every entry links to the page it came from, and every report says how old the rulebook is. When the rulebook is past its review date, the report says so.

It checks the code, not the live shop. It cannot see the server, the database or patches applied outside the code, and the report says so. It is not a malware scan, a penetration test or a PCI DSS assessment.

### What it never does

- It never changes, creates or deletes anything in the project.
- It never opens the files that hold passwords and keys. A helper script reports their shape only, never their values.
- It never runs the shop's own code.
- It never gives a score, and its findings never recommend a hosting company, agency or product, EveryHost included.

### What Store Doctor needs

- Claude Code, or another tool that supports Agent Skills. Built and tested in Claude Code on macOS.
- Python 3.9 or later for its helper scripts. They use the standard library only, so there is nothing to install.
- Optional: Google Chrome, Chromium, Microsoft Edge or Brave, for the PDF. Without one, it makes the web page copy, which you can print to PDF yourself.

### What Store Doctor sends where

- Its helper scripts make no network calls.
- What Claude reads is sent to your AI provider, as in any Claude Code session. The scripts leave out passwords and keys before they print anything.
- The web page and PDF copies load nothing from the internet. Their only link is to everyhost.co.uk.

### What Store Doctor changes on your computer

- Nothing in the shop's project folder.
- The report and its two copies, in the folder you choose or your Documents folder. Say so if you want no files. The PDF helper refuses a folder inside the project.
- To make the PDF it starts your browser in the background with a new, empty profile, and removes that profile afterwards.

## What Shop Window does

Give it a shop's public web address. It looks at about a dozen ordinary pages the way a visitor's browser does, measures speed, and writes a report on:

- what the shop runs on: Magento 1 or 2, and the front end (Luma, Hyvä, Breeze or a separate front end)
- HTTPS, the certificate, security headers and the session cookie
- the page cache and compression
- speed and Core Web Vitals, from real visitors where Google has them
- search engine basics: noindex, robots.txt, titles, canonical links, the sitemap and product data
- AI search: whether the robots that ChatGPT, Claude, Perplexity and others use to find and quote pages are allowed in, and any text on the pages aimed at AI tools
- accessibility basics and the layout on a phone

The report has the same shape as Store Doctor's: a short list of red and amber issues first, no score and no green, then every finding with its evidence, whether it is verified, inferred or could not be seen from outside, what it means for the business and what to do. Claude rereads it against the evidence and a script checks its shape before you see it.

Speed thresholds and the names of AI robots come from dated storefront rules in the skill. Each one links to its publisher's page, and every report says how old they are.

It sees only what any visitor sees. It cannot see the shop's version, its security patches, its server, its admin area or its code, and the report says so. It is not a security scan, a penetration test, a PCI DSS assessment or an accessibility audit. For the code, use Store Doctor.

### The part from EveryHost after a Shop Window report

After the report, Shop Window shows the same kind of separate part from EveryHost as Store Doctor does. It is an advert and says so. It lists the main issues again, says what moving to EveryHost would and would not fix, suggests a server with its price and explains how a move works.

- It is printed after the check is finished. It is never in the report, and it has no effect on the findings.
- At the start Shop Window asks whether EveryHost already hosts the shop and roughly how big it is, and carries on without waiting. If EveryHost hosts the shop, this part is left out.
- It comes from a price list inside the skill. Nothing about the shop is sent to EveryHost.
- If you don't want to see it, say so and it is left out.

### What it never does

- It never logs in, submits a form, adds to a basket or opens admin, checkout, account, API, backup, log or config addresses, even if asked.
- It makes at most 24 requests, at least a second apart, under its own honest name (`ShopWindow`). It keeps out of pages that robots.txt asks robots to keep out of, and if the shop turns it away, it stops.
- It never keeps a cookie's value or anyone's personal details.
- It never gives a score, and its findings never recommend a hosting company, agency or product. That includes EveryHost.

### What Shop Window needs

- Claude Code, or another tool that supports Agent Skills. Built and tested in Claude Code on macOS.
- Python 3.9 or later for its helper scripts. They use the standard library only.
- Network access to the shop.
- For the speed test and the phone pictures: [Lighthouse](https://github.com/GoogleChrome/lighthouse) and Google Chrome on your computer. Without them, it can use Google's PageSpeed Insights instead, but only if you say yes, because that sends the page's address to Google. With neither, the report marks speed as not measured.

### What Shop Window sends where

- Its requests go to the shop you name, and nowhere else, unless you agree to PageSpeed Insights.
- Lighthouse opens the shop's home page and one product page in Chrome, as a visitor would, loading whatever those pages ask for.
- What Claude reads is sent to your AI provider, as in any Claude Code session.

### What Shop Window changes on your computer

- It makes one scratch folder in your system's temporary folder for the evidence: what it saw, the speed results and the pictures. The report tells you where it is.
- Nothing else. It saves the report as a file only if you ask.

## Adding a new skill

1. Make a folder `plugins/<name>/` with `.claude-plugin/plugin.json` (its `name` the same as the folder) and the skill in `skills/<name>/SKILL.md`.
2. Add an entry to `.claude-plugin/marketplace.json` with the same `name` and `"source": "./plugins/<name>"`.
3. Check it: `claude plugin validate .`
4. Test it from a local copy: `claude plugin marketplace add ./` then `claude plugin install <name>@everyhost-skills`.
5. Add it to the table above.

The [plugin marketplace guide](https://code.claude.com/docs/en/plugin-marketplaces) has the full rules.

## Contact

EveryHost is managed Magento 2 hosting by UK engineers. Questions about these skills: [everyhost.co.uk/contact-us](https://everyhost.co.uk/contact-us).

## Licence

Free to use under the [MIT licence](LICENSE). Provided as is, without warranty of any kind. Check what it proposes before you put anything live.

The Store Doctor, Shop Window and EveryHost names and logos are not covered by the MIT licence. Magento and Adobe Commerce are trade marks of Adobe, and Mage-OS is a project of the Mage-OS Association. These skills are not affiliated with or endorsed by either; the names are used only to say what Store Doctor and Shop Window work with. See [plugins/store-doctor/NOTICE.md](plugins/store-doctor/NOTICE.md) and [plugins/shop-window/NOTICE.md](plugins/shop-window/NOTICE.md).
