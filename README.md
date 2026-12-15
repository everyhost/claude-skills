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

## Install

You need [Claude Code](https://code.claude.com/docs). Pick one of these three ways.

### 1. One command in your terminal

Needs Claude Code v2.1.292 or later. Check with `claude --version` and update with `claude update`.

```bash
claude plugin install site-refine --marketplace everyhost/claude-skills
```

This adds the `everyhost-skills` marketplace and installs the plugin in one go.

### 2. From inside Claude Code

```text
/plugin marketplace add everyhost/claude-skills
/plugin install site-refine@everyhost-skills
```

### 3. Copy the skill by hand

```bash
git clone https://github.com/everyhost/claude-skills.git
cp -r claude-skills/plugins/site-refine/skills/site-refine ~/.claude/skills/
```

This copies the skill only, without the run guard hook that the plugin adds (see [The run guard](#the-run-guard)). To add the hook yourself, put this in the `hooks` section of `~/.claude/settings.json`:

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

## What it needs

- Claude Code. Built and tested in the Claude desktop app on macOS. Some steps use desktop app features where they are there (the browser pane, sending files to you, push notifications), and the AI-citation check uses [Claude in Chrome](https://code.claude.com/docs/en/chrome.md).
- Python 3, Node 22 or later, Google Chrome, git, rsync and shasum. Chrome is looked for in its macOS location; elsewhere, set `CHROME_PATH`.
- The Lighthouse command-line tool (`npm install -g lighthouse`). The skill offers to install it at the start. Without it, proposals on your computer can't be measured for speed.
- Optional: wget (to copy the live site for the backup), SSH access to your server (to back up the server copy), cwebp (smaller pictures in the report, and the whole-page strips in its design section), and avifenc or ffmpeg (for image formats).
- Optional: a Google Gemini API key in `GEMINI_API_KEY`, for AI edits of the site's own photos. Each edit costs money, and a run makes no more than the number you agree at the start.

## What it sends where

- **The website you name:** read politely, about one request a second, and copied for the backup.
- **Google PageSpeed Insights:** only if Lighthouse isn't installed. It sends the page addresses.
- **Google Gemini:** only if you allow paid image edits. It sends the photo and the instructions.
- **ChatGPT, Perplexity, Google and Gemini:** through your own Chrome, it searches for your brand and topics to see whether the site is quoted. Those searches show in your own accounts' history.

Everything else stays on your computer.

## What it changes on your computer

- It works in `<your project>/site-refine/`, or `~/projects/<domain>/site-refine/` if there is no project folder, and adds that folder to the project's `.git/info/exclude` so it never gets committed by accident.
- In a git project, it makes two git worktrees on branches `site-refine/a-polish` and `site-refine/b-lift`. It never commits.
- It adds preview entries to the project's `.claude/launch.json`.
- Backups are saved in the run folder without encryption. They can include your project's `.env` files and server config files with passwords in them, so keep that folder private.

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
