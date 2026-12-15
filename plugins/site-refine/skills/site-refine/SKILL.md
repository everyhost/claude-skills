---
name: site-refine
description: Refine the design, layout, images and wording of a website that is already live and ranking, without a full rebuild, while locking its SEO and AI-cited content and keeping PageSpeed near 100. Use when the user types /site-refine (or /site-refine:site-refine when installed as a plugin), or asks to "tidy up", "refine", "make it look more human", "freshen up", "upgrade the template" or "improve the mobile/desktop layout" of an existing site. Asks for the domain and a few setup questions once, then runs fully on its own - snapshot, rankings and AI-citation check, backup, expert review and a design direction, two proposals with separate desktop and phone changes, repeated self-checks and a final audit - and finishes with a plain-English, picture-led report: what it found, the design direction, before-and-after pictures of every change and why. Never deploys.
argument-hint: "[domain]"
---

# Site refine: improve a live site without losing its SEO

This site already ranks. The job is to make it look and read better, not to rebuild it:
**lighter and more human on desktop, shorter and easier to read on phones and iPads.** Say
"Using site-refine" when you start. Say which brand or design skill you are using
each time you bring one in.

## Run it on its own, start to finish

The user answers the intake questions (Stage 0) and walks away. The next thing they should need
to look at is the finished report.

**Never ask anything mid-run.** No "shall I continue?", "want me to start B?", "OK to build?"
or "carry on?". Starting the run approves every routine step: reading and crawling the live
site, screenshots, Lighthouse, backups, builds, git worktrees (never committed), local
preview servers, subagents and reviewers. When something is unclear, take the safer choice,
add it to "Decisions I made" in RUN.md, and carry on. Those decisions go in the report.

What would normally need the user is handled without stopping:

| If... | Do this, and keep going |
|---|---|
| a sign-in, captcha, "unusual activity" or block page | type nothing; record it as "could not check" with the reason; move on |
| a change would touch a LOCKED item | don't make it; add it to the report as a suggestion |
| an AI image edit would be paid for | only within the budget agreed at intake; past it, or with no budget, write the prompt into the image log (status "prompt only") and use the original photo |
| a tool is missing | it was offered at intake; if still missing, skip that measurement and say so in the report |
| a build fails or a script errors | read the error, fix the cause, try again (up to 3 times); if still stuck, record it and carry on with everything else |
| a proposal still fails after round 4 | stop fixing it and report it honestly |

The only stops are the intake questions at the start and the hand-over at the end.
**Never deploy**, not to production and not to a preview subdomain.

### Never stop before the report (the run guard)

Any stop looks to the user like the run wants them, even "Still running on its own" while it waits.
So the run **never ends its turn between the intake and the hand-over**, and a guard enforces it:

- Stage 0 turns the guard on (`runguard.py start`). From then on, if this session tries to end
  its turn before the report is built and `runguard.py finish` has run, a Stop hook (it comes with
  the plugin, and the README explains it) refuses and tells it to carry on. Don't argue with it: do the next stage.
- **Wait inside the turn, never by ending it:**
  - Under about 9 minutes: run it in the foreground (Bash timeout 600000). Several at once:
    `a & b & wait` in one call.
  - Longer: run it in the background with a marker,
    `(cmd > $R/jobs/NAME.log 2>&1; echo $? > $R/jobs/NAME.done)`, do other work that doesn't
    depend on it, then `python3 $S/waitfor.py --file $R/jobs/NAME.done` (Bash timeout 600000;
    if it says still waiting, call it again).
  - Subagents (reviewers, the report checker): each writes its own file; wait for it with
    `waitfor.py --file`. A job already running with no marker: `waitfor.py --process <part of
    its command>`.
- No Monitor and no per-page notices. Never end a turn with a progress line or a question.
- If the user writes mid-run, answer in a line and keep going. Only if they ask to stop or pause:
  `python3 $S/runguard.py pause --dir $R --reason "<their words>"`, then stop.
- The guard lets go by itself if the session tries to stop 6 times in a row without writing
  anything new (stuck, not busy) or after 36 hours, and tells the user why.
- Keep a task list (update_plan) with one item per stage, and keep RUN.md current, so the user
  can see where it has got to at a glance. Push notification when the report is ready.

RUN.md: one line per stage with the time and result, plus a "Decisions I made" list. If a run
is interrupted, read RUN.md, run `runguard.py start` again (it keeps the original start time)
and carry on from the last finished stage.

## Scripts

All in the `scripts` folder next to this file. Standard library only (Python 3, Node 22+,
Google Chrome). They only read live sites; they never change them. Set
`S` to the full path of that folder (this skill's base directory plus `/scripts`) and
`R=<site folder>/site-refine`.

| Script | What it does |
|---|---|
| `snapshot.py` | Crawls pages slowly (1 a second) and records titles, metas, canonicals, robots, hreflang, headings, schema, links, images, alt text, text blocks and keywords |
| `citability.py` | Predicts which passages AI tools are likely to quote; writes the AI-check list |
| `protect.py` | `build` the locked list; `check` a proposal against it; `locked-text` for one page |
| `screens.mjs` | Screenshots at 390, 820 and 1440 wide; locked text visible; phone audit; page length and words on show; pictures of single sections |
| `sections.py` | Today and After pictures of the part of the page each change touches (from changes.json) |
| `lighthouse.py` | Lighthouse mobile and desktop, median of 3 runs |
| `selfcheck.py` | Runs all the measurements above on every page in scope, in one command |
| `backup.sh` | Backs up the public site, the code and the server copy, with a checksum manifest |
| `gates.py` | The seven pass/fail gates for a proposal; `--round N` records each self-check round |
| `audit.py` | Final check that the whole run is complete, consistent and split by desktop and phone |
| `handover.py` | The plain-English report (HTML and A4 PDF): found, the design, every change in pictures, why |
| `report.py` | Side-by-side screenshots: Before, A and B at every width |
| `serve.py` | Serves a static folder locally with clean URLs, for previews |
| `gemini_image.py` | Edits one of the site's own photos with a Gemini image model and logs it for approval |
| `runguard.py` | Holds the session until the report is ready (`start`, `finish`, `pause`, `status`) |
| `waitfor.py` | Waits inside the turn for a file, a process or a log line, up to 9 minutes a call |

## Stage 0: Intake (the only questions)

1. **Domain.** Use the argument if the user gave one (`/site-refine example.co.uk`), otherwise ask.
2. Ask the rest in one go (AskUserQuestion takes up to four questions: combine where needed),
   with sensible defaults:
   - **Business and code.** If a brand skill for this business is installed, use it for the
     logo, colours, fonts and picture style. If not, take them from the site itself, and say so.
     Where the code is: a local project folder; a server reached over SSH (ask for the host
     and path, or read them from the project's deploy script); or no code (mirror mode:
     proposals are built on a copy of the live HTML as mock-ups, to be moved into the real
     site later).
   - **Search Console export** (zip, folder or Pages.csv), or none. Without it every page is
     treated as ranking, which is the safe choice.
   - **Pages in scope**: default the homepage plus up to 10 key pages (top pages by clicks with
     a Search Console export, otherwise the main navigation pages).
   - **AI images**: how many paid image edits this run may make (default: none, prompts only),
     and any model preference.
   - **Lighthouse**: run `command -v lighthouse` first. If it's missing, include the question
     "install it now?" (`npm install -g lighthouse`, downloads the package from npm). Without
     it, local proposals can't be measured for speed.
3. Working folder: `<project>/site-refine/` if there is a project folder, otherwise
   `~/projects/<domain>/site-refine/`. If the project is a git repo, add `site-refine/` to
   `.git/info/exclude` (local only) so it never gets committed by accident.
4. Write `$R/scope.json`. Every later script reads the domain and page list from it:
   ```json
   {"domain": "example.co.uk", "business": "Example Ltd", "brand_skill": null,
    "code": "git worktree in ~/projects/example-site", "gsc": null, "image_budget": 0,
    "started": "2026-12-14 14:05",
    "pages": {"home": "/", "services": "/services", "contact": "/contact"}}
   ```
   Then turn the guard on: `python3 $S/runguard.py start --dir $R --skill site-refine`.
5. Tell the user once: "That's everything I need. I'll now run on my own until the report is
   ready, usually an hour or two. I won't ask anything else; anything I can't do goes in the
   report. Nothing gets deployed."

## Stage 1: Snapshot

```bash
python3 $S/snapshot.py https://DOMAIN --out $R/baseline/pages.json --max-pages 30 --save-html $R/baseline/html
mkdir -p $R/jobs   # selfcheck is long: background it with a marker, then waitfor.py
(python3 $S/selfcheck.py --root $R --live > $R/jobs/live.log 2>&1; echo $? > $R/jobs/live.done)
```
Check `discovery` (sitemap or followed links) and any warnings. A warning that the content
needs JavaScript matters: search engines and AI tools may not see that text.

**Gate 1:** every page in scope is 200 and in pages.json; Lighthouse summaries, screenshots,
phone audits and page facts exist for each page. If not, fix the cause and re-run.

## Stage 2: Rankings and AI citations

1. **Rankings.** With a Search Console export, list the top pages and queries. Without one,
   use the keywords in pages.json as the on-page view, and say clearly that rankings are
   unconfirmed.
2. **Predict:**
   ```bash
   python3 $S/citability.py --pages $R/baseline/pages.json --out $R/baseline/citability.json \
       --checks-out $R/baseline/ai-citations.json
   ```
   Read the generated queries first. Swap vague ones for what a real buyer would type (keep the
   original list as `ai-citations.generated.json`).
3. **Confirm in the AI tools** (Claude in Chrome, the user's own browser, read-only). For each
   query in ai-citations.json, check Perplexity, ChatGPT, Google (AI Overview) and Gemini.
   Record whether the site is cited, the exact wording used and which page it came from. Go at a
   human pace. Never type a password or sign in for the user. At a captcha, sign-in or block page,
   set `"checked": false` with the reason in `note`, and move on. If an engine shows a sign-in
   wall, mark all its remaining queries the same way at once and stop trying that engine. AI
   answers change from run to run, so this is a snapshot: say so. AI tools usually reword what
   they quote: give the page in `page`, and protect.py locks the closest passage on that page.

**Gate 2:** every query has a result or a recorded reason it could not be checked.

## Stage 3: Lock, report and back up

```bash
python3 $S/protect.py build --pages $R/baseline/pages.json --citability $R/baseline/citability.json \
    --cited $R/baseline/ai-citations.json [--gsc PATH] --out $R/baseline/protect.json
bash $S/backup.sh --url https://DOMAIN --to $R/backup/$(date +%Y-%m-%d) [--project DIR] [--server HOST:/path/]
```
Write `$R/baseline/report.md` in plain English: pages crawled, what ranks (or that rankings
are unconfirmed), the main keywords per page, the AI citations found and predicted, current
scores, the phone audit, and what is now locked.

**Gate 3:** protect.json exists, the backup folder has `BACKUP-OK.txt`, and report.md is
written. No backup, no changes. Proposals may be set up and built while a long backup runs
(worktrees and copies never touch the live site or the original folder), but nothing goes to
the user until Gate 3 passes.

## Stage 4: Expert review, desktop and phone separately

Review the site as each of these experts would, in this order: strategy and brief, content
and wording, UX and usability, art direction and UI, responsive and mobile, photo and
retouching, SEO and AI search, speed and hosting, accessibility and QA, conversion, privacy
and security. If a web design review skill is installed, use it for these and say which.
Use the brand skill, or the site's own branding, for colours, fonts, logo and picture style.

Review desktop (1440) and phones (390, then check iPad at 820) as **two separate passes**,
because people use them differently:
- **Desktop aim: lighter and more human.** Less data on screen, more space, real photos,
  one idea per section, fewer competing boxes, badges and numbers.
- **Phone and iPad aim: cut back and easy to read.** A shorter first screen with the answer and
  the call to action, bigger text, fewer sections to scroll past, long detail folded into
  "read more" (still in the HTML). Use the page facts: screens to scroll and words on show.

Write `$R/review/findings.json`, and `findings.md` as the readable version:
```json
[{"id": "F1", "device": "mobile", "page": "/", "area": "responsive", "impact": "high",
  "found": "The phone home page is 14 screens long; prices only appear on screen 9.",
  "why": "Most phone visitors stop scrolling long before they reach the prices.",
  "evidence": "baseline/screens/home-390-page.json: 14.2 screens, 2,410 words on show"},
 {"id": "F2", "device": "desktop", "page": "/", "area": "art direction", "impact": "medium",
  "found": "...", "why": "...", "evidence": "..."},
 {"id": "K1", "device": "both", "impact": "keep", "found": "Fast everywhere: 99-100 on every page.", "why": "..."}]
```
`device` is `desktop`, `mobile` (phones and iPads) or `both`; use `both` only when it really is
the same problem at every width. `impact` is high, medium, low, or `keep` for what is already
good. Rank by impact. Keep the owner's own structure: their section order, offers, headings
and voice. Make it work better on top of that.

### The ideas round: what would people who know this business add?

Findings make a site tidy; they don't make it look made by people. So, before the design
direction, seven of the review's experts each write **ideas**: things a careful designer, writer
or photographer for this business would add, not only problems to fix. Run three fresh
subagents in parallel so the ideas aren't all yours: (a) art direction and photo, (b) strategy,
content and conversion, (c) UX and responsive. Give each the brief, the brand skill's name (or
the site's own branding) and the Before screenshots (or the earlier proposal's, in a follow-on
run). Ask for at least: strategy 2, content 4, UX 3, art direction 5, responsive 3, photo 4,
conversion 3. The ideas that make a site look made by people are usually about:
- **people**: a real face and name, a short signed note (real photos only, never stock or
  made-up faces);
- **specifics**: real numbers, dates, places, model names, prices and limits, not vague claims;
- **the business's own world**: its own photos, documents, drawings and tools, with captions
  that say what, where and when;
- **layout with rhythm**: varied section shapes, photo-led sections, a pull quote or a big
  number where it earns its place;
- **a signature element**: one visual idea taken from the business itself (a route line, a
  measuring rule, a stamp), repeated with care across the site;
- **craft details**: balanced headline wrapping, tabular figures, proper quote marks,
  consistent captions;
- **an honest voice**: trade-offs and limits said plainly, answers in the owner's own words;
- **proof a visitor can check**: named partners with permission, certificates, a date, a
  place, a phone number with a name next to it.

Merge their ideas into `$R/review/ideas.json` (at least 25):
```json
[{"id": "I1", "desk": "art direction", "device": "both", "page": "/", "section": "heading:How it works",
  "idea": "Draw the four steps as one route with stops along it, instead of four boxes.",
  "signal": "signature", "effort": "medium", "risk": "low", "needs": "nothing new",
  "picked": true, "why": "Ties the process to what the business actually does; reused on the services page."}]
```
`desk` is the expert who had the idea and `signal` which of the eight kinds above it is.
`needs` is "nothing new", "new words (approval)", "a photo to shoot" or "the owner's
numbers". Then pick, as the art director: **one signature element** and the 10-15 strongest
ideas that fit, cost little speed and leave locked text alone, at least half of them visible
on a page's first two screens. Every idea keeps `picked` and a one-line `why`, picked or not:
the report lists them all. Never invent numbers, quotes, customers or results. An idea that
needs them, or a photo that doesn't exist, is not built: it goes to the report as a decision
for the user.

### Commit to a design direction before building

The findings say what is wrong; this says what it should look like. Think as the art director
(commit to a direction first) and the photo editor, with the brand skill (or the site's own
branding) for colours, fonts and where the business's pictures are. Look at the Before screenshots, not just
the numbers. Write `$R/review/design.json`; both proposals follow it and the report opens with it:
```json
{"today": "How the site looks today in 2-4 plain sentences: what works, what feels like a template.",
 "direction": ["Show the work: a real photo in every second section.",
               "Mix the layouts: photo bands, photo beside text, fewer card grids.",
               "Calm and precise: dark, lots of space, the brand colour only for actions."],
 "desktop": "What desktop pages will feel like.", "mobile": "What phone and iPad pages will feel like.",
 "colours": [{"name": "Brand teal", "hex": "#14B8A6", "use": "buttons and links"}],
 "fonts": "Headings and body, from the brand skill.", "photo_style": "Real work on real sites, natural light.",
 "signature": "The route line: the process steps drawn as one route with stops along it (idea I1).",
 "pictures": [{"page": "/", "where": "About section", "file": "public/images/workshop.jpg", "source": "the maker's press kit",
               "kind": "supplier", "proposals": ["a-polish", "b-lift"], "note": ""}],
 "showcase": [{"proposal": "b-lift", "change": "B10"}]}
```
`direction` is the art director's three lines. `signature` is the one signature element from the ideas
round, in a sentence. `pictures` is the picture plan: every photo added or moved,
where it goes and where it comes from. `kind` is `real` (the business's own photo), `supplier`
(a maker's or partner's photo the business may use), `ai-enhanced` (needs the user's OK, within the
image budget) or `needed` (no suitable photo exists yet: say what to shoot). `file` is a path
in the project, the run folder or absolute. Real photos come first: look in the folders the
brand skill lists (or the site's own images) before deciding a picture is needed. `showcase` (optional) picks the one or two
changes that show the idea best; they lead the report. Use `[]` for an empty picture list.

## Stage 5: Two proposals, each with a desktop plan and a phone plan

- **A: Polish.** Same structure and sections. Fix what the review found, tidy spacing and type,
  better images, clearer calls to action. Low risk, but people must be able to see it: each key
  page gets at least one change a visitor would notice, not only fixes behind the scenes.
- **B: Lift.** Follows design.json in full and looks clearly different in the pictures: real
  photos in most sections, mixed layouts (photo bands, photo beside text, picture cards instead
  of grids of text cards), pull quotes, a stronger hero; on phones, full-width photos and
  shorter pages. Same section order, headings, offers and words as today (LOCKED), so the
  rankings are safe; what changes is how each section is laid out and pictured. Extra photos
  are fine: the speed budget limits code, not pictures, as long as the speed checks pass.
  B builds the signature element and the picked ideas; each change built from an idea names it
  (`"idea": "I3"`). A may take the low-risk ones.

Each proposal has **separate desktop changes and phone changes**, aimed as in Stage 4. Desktop
changes apply from 1024px up; phone and iPad changes below that. It is still one page with two
layouts: the split is done with CSS breakpoints and `<details>`, never different content.

Where to build:
- git project: `git worktree add $R/proposals/a-polish -b site-refine/a-polish` (and b-lift), then
  `ln -s <project>/node_modules` into each. Do not commit; the user decides later.
- folder without git: copy it with `rsync -a --exclude node_modules` into `$R/proposals/<name>/`.
- mirror mode: copy `$R/backup/<date>/public/<domain>/` into `$R/proposals/<name>/`.

Serve each one locally with **preview_start** (add entries to `.claude/launch.json`): the
project's own preview command for code projects (for example `npx vite preview --port 4174`), or
`python3 $S/serve.py <folder> --port 4174` (with `$S` written out in full) for a
static build folder or a mirror-mode copy (it handles clean URLs like `/about` -> `about.html`).
Use `--gzip` with serve.py, or local phone scores come out lower than live. Build or copy the
unchanged current site into `$R/current/` (not under proposals/), serve it **exactly the same
way** as the proposals, and measure it once so speed is compared like for like:
`python3 $S/selfcheck.py --root $R --local-baseline --base http://localhost:4173`. If you
change how anything is served, measure the current site again.

Record every change in `$R/proposals/<name>/changes.json` as you make it, and keep CHANGES.md
as the readable version:
```json
{"name": "A: Polish", "idea": "Same sections and words; a calmer desktop and shorter phone pages.",
 "changes": [
  {"id": "A1", "device": "mobile", "pages": ["/"], "section": "#pricing", "what": "Prices moved up to the second screen on phones; the long service detail folds into read more.",
   "why": "Phone visitors see the price before they give up scrolling.", "fixes": ["F1"], "risk": "low"},
  {"id": "A2", "device": "desktop", "pages": ["/"], "section": "#about", "what": "...", "why": "...", "fixes": ["F2"], "risk": "low"},
  {"id": "A3", "device": "both", "pages": ["/", "/services"], "visible": false, "what": "Unused stylesheet rules removed.", "why": "...", "fixes": ["F9"]}],
 "not_done": [{"finding": "F7", "why": "It would change the H1, which is locked. Listed as a suggestion."}]}
```
Every change names the finding it fixes. Every high-impact finding is either fixed or in
`not_done` with the reason. Each proposal has at least one desktop and one phone change.

**Every change people can see gets a picture**, so give it a `section`: the part of the page it
changes, best as `"heading:Words from its heading"` (the section around that heading: headings
are locked, so the same words find it on today's page too), or a CSS selector such as `#about`.
sections.py photographs that part today and after. Also:
`before_section` when today's selector differs (for a new part, the part it sits next to, or
`null` if there is nothing to compare); `shot_page` when the change is on many pages (which one
to picture); `"visible": false` for changes nobody can see (stylesheet, image sizes, alt text,
loading order); `"same_as": "A1"` in B for a change identical to one in A.

### Design rules (human, not "AI tiles")
- No endless grids of equal cards. Mix the layouts: full-width image sections, split image and
  text, alternating sides, a strong hero with a real photo, pull quotes, one clear call to action
  per section.
- Real brand and product photos first. Keep the brand colours, fonts and logo.
- **Desktop:** use the width, with side-by-side image and text, comparison tables and supporting
  stats where they help. Make it feel human and uncluttered: one idea per section, generous space.
  Don't overload it with data.
- **Phone (iPhone and iPad):** lighter still, easy to read and scroll. Lead with the answer and
  the call to action. Put longer detail in `<details>` accordions or "read more" sections that
  keep the text in the HTML. The phone page should end up shorter to scroll and show fewer
  words up front than Before (gate 7 checks this).
- **One page, two layouts.** Never load different content for phones, and never use
  `display:none` (or Tailwind `hidden`) to hide locked text. Google ranks the phone version.
- Tap targets at least 44px. Main call to action visible without scrolling. Body text at least 16px.
- Prefer CSS for effects and animation. No new JavaScript frameworks or sliders.

### Images
- Start from the site's own image files. AI enhancement is allowed for lighting, cleaner backgrounds,
  crops and lifestyle settings. Never change what a product looks like, and never invent
  features, people or results. Pick a current image model that can edit photos and write the prompt
  with a must-keep list. `gemini_image.py` logs every result in `$R/images/ai-log.json` for the user
  to approve. Stay within the intake budget; beyond it, or with no API key, add the prompt to the
  log with `"status": "prompt only"` and use the original photo.
- Keep originals untouched in `$R/images/originals/`. Never overwrite or delete a source image.
- Export AVIF with a WebP fallback via `<picture>` and `srcset` at sensible widths
  (using `avifenc`, `cwebp` or `ffmpeg`, whichever is installed). Always set width and height. Keep the original
  filename as the `<img src>` fallback so ranking images keep their names.
- The hero (LCP) image gets `fetchpriority="high"` and is not lazy-loaded. Everything below the
  fold gets `loading="lazy"` and `decoding="async"` (gate 3 fails a new picture that isn't lazy).
  That is what lets B add photos without slowing the first screen.
- Keep existing filenames and alt text. New images get descriptive filenames and alt text.

## Follow-on run: build on an earlier proposal

When the user asks for more on top of a finished run ("keep the changes, go further"), don't start
again. Make a new run folder `$R2` (a fresh folder; never write into a business's own folder
from another business's thread), and:
1. Link the earlier run's `baseline/`, `backup/` and unchanged build read-only; copy scope.json
   (set `"proposals"` to the new one), `review/` and the brief. Check the live site still
   matches the baseline (locked text and page list); if it changed, take a new snapshot.
2. Copy the proposal to build on (usually B) to `$R2/proposals/c-<word>/` without its `dist`,
   `check`, `.git` and `.env*` files, with `node_modules` cloned (`cp -Rc`) or linked. After a
   clone, delete any link inside it that points back at the original (`find node_modules -maxdepth 3
   -type l` and look for absolute targets): one earlier run had `node_modules/node_modules` pointing at
   itself, the build then loaded React twice and every prerendered page came out blank.
3. Run the ideas round on that proposal's screenshots, write design.json again (same colours and
   brand, the new signature and picked ideas), then build C. Its changes.json has
   `"built_on": "b-lift"`, a `"kept"` line summing up what it keeps, and only the new changes.
4. Stage 6 to 8 as usual: Today is still the live site's unchanged build, so every picture shows
   today against the new proposal. The report says what C keeps from the earlier proposal.

## Stage 6: Self-check rounds (at least two per proposal)

Each proposal goes through **at least two and at most four** full check rounds. One round:

1. Measure everything again, on every page in scope (about 1-2 minutes a page, so background it
   with a marker and wait with `waitfor.py --file $R/jobs/P-rN.done`):
   ```bash
   (python3 $S/selfcheck.py --root $R --proposal P --base http://localhost:PORT [--lighthouse-runs 1] \
       > $R/jobs/P-rN.log 2>&1; echo $? > $R/jobs/P-rN.done)
   ```
   Then take the Today and After pictures of every change (fast; today's site is the unchanged
   copy on port 4173):
   ```bash
   python3 $S/sections.py --root $R --proposal P --before http://localhost:4173 --after http://localhost:PORT --block-external
   ```
   A PROBLEM line means a change has no picture: fix its `section` selector (or mark it
   `"visible": false` if nobody can see it) and re-take just that one with `--only A7`.
2. **Fresh-eyes review**: start a new subagent every round (never reuse one). It sees only the
   brief, design.json, the brand skill name, the Before and proposal screenshots, the Today and
   After pictures in `check/sections/` and changes.json, not your reasoning. It judges each
   picture pair (is After clearly better, and does it follow the direction?) as well as the
   pages. Tell it to be a strict reviewer: start from NEEDS WORK, pass only what the pictures
   prove, and name three things on the page a template wouldn't produce. It judges desktop and
   phone separately and writes `$R/proposals/P/check/review-rN.md`, ending in `VERDICT: PASS` or `VERDICT: NEEDS WORK`.
3. `python3 $S/gates.py --root $R --proposal P --round N`. This records the round in
   `check/rounds.json`.
4. Fix everything the gates and the reviewer found, rebuild, then start the next round.

Rules:
- Even if round 1 passes, run round 2 with a new reviewer to confirm it. Finish when the latest
  round passes and it is round 2 or later.
- Earlier rounds may use `--lighthouse-runs 1` to save time. The last round always uses the
  default 3 runs (the audit checks this).
- Check both proposals in parallel where the machine allows (different ports), but measure
  speed only while nothing is building, or the scores are skewed.
- After round 4, stop fixing and report what still fails, honestly.
- Never loosen a gate, edit its evidence or reuse an old screenshot to make it pass.

## Stage 7: Final audit

1. Write `$R/handover/summary.json`:
   ```json
   {"headline": "Two or three plain sentences: what we found and what we recommend.",
    "recommend": "a-polish", "recommend_why": "Why this one, in a sentence or two.",
    "decisions": ["Treated every page as ranking: there was no Search Console export."],
    "suggested_locked_changes": [{"page": "/", "field": "title", "now": "...", "suggest": "...", "why": "..."}],
    "not_checked": ["Perplexity asked for a sign-in, so its 20 citation checks were not done."]}
   ```
   `recommend` is a proposal folder name or `neither`. Copy "Decisions I made" from RUN.md.
2. `python3 $S/audit.py --root $R` checks the run is complete and consistent: evidence from
   every stage, every page measured, the backup verified, findings and changes split by desktop
   and phone and linked, every high-impact finding handled, at least two rounds per proposal
   with 3 Lighthouse runs in the last, AI images within budget, the ideas round and a signature
   element, design.json written, and Today
   and After pictures for every change people can see.
3. Build the report (Stage 8, step 1). Then start a fresh subagent as the **report checker**: give
   it the report's text and the `$R` folder, and ask it to check every claim and number in the
   report against the files, list anything wrong, missing or unsupported, and end with
   `VERDICT: PASS` or `VERDICT: NEEDS WORK`. It writes `$R/check/audit-review.md`.
4. Fix what either found and run both again (up to twice more). Anything still open goes in
   `not_checked` so the report says so.

## Stage 8: Hand-over

1. Build the documents:
   ```bash
   python3 $S/handover.py --root $R --out $R/handover/report.html --pdf --accent "#BRANDHEX" [--logo LOGO]
   python3 $S/report.py --root $R --page home --out $R/handover/compare.html
   ```
   `report.html` and `report.pdf` are the main document, in this order: **In short** (the
   recommendation, what we need from the user, one or two Today and After pictures that show the
   idea, the main numbers); **1 What we found** (the site today, what it's found for, AI answers,
   findings split into desktop, phones and iPads, and every screen size); **2 The design** (how
   it looks today, the direction, colours, type, photo style, the picture plan with thumbnails,
   the signature element, every idea the team came up with (picked or not, and why), and the lead
   page at a glance: today and each proposal as rows of small screens); **3 What we
   propose** (each proposal's desktop and phone changes: every change people can see as Today and
   After pictures of that part of the page, with the reason and the finding it fixes; the rest in
   a short table; what was not done and why); **4 What stays protected**; **5 How it checked
   itself** (every round, every gate, the audit); **6 Decisions for you** (AI images, suggested
   locked changes, decisions made, what couldn't be checked). Use the brand colour and logo from
   the brand skill. `compare.html` has the full side-by-side screenshots. In summary.json, refer
   to these section numbers.
2. Open report.html in the browser pane and read it through as the user would: plain English,
   nothing missing, numbers matching the evidence, and every picture pair showing the part of
   the page its words describe (if not, fix the selector and re-take it with `sections.py --only`).
   Fix and rebuild if not.
3. Send report.pdf and compare.html with SendUserFile, and a push notification if available.
4. Lift the guard: `python3 $S/runguard.py finish --dir $R` (it refuses if the report isn't
   built). Only then write the closing message.
5. In chat, in 6-8 lines: the recommendation, the biggest change for desktop and for phones,
   the scores before and after, what needs their decision, and where the report is.
6. **Stop and wait for the user's go-ahead.** Never deploy. If they pick A or B, the next step is
   their call (usually: move the changes into the real site, then show the diff and screenshots
   again before any deploy).

## Lessons from earlier runs

- **Tidy isn't human.** A report that pictured every change still showed nothing that set the
  site apart as made by people: the review only fixed problems. Hence the ideas round, the
  signature element, the reviewer's "name three things a template wouldn't produce", and
  follow-on runs.
- **A report without pictures of the changes doesn't show the design.** An early report showed
  only the top of the home page, which hadn't changed, so Before and After looked the same,
  and every real change was a line in a table. The expert review was used only to find
  problems, never to set a direction, and the old 110% page-weight limit stopped B adding
  photos. Hence design.json, sections.py, the picture-led report and the split weight rule.
- **Waiting by ending the turn doesn't work.** Even with "Still running on
  its own, nothing needed from you", the user sees a stopped session and types "carry on" again and
  again. Hence the run guard and waitfor.py: the turn never ends before the hand-over.
- **False alarms the scripts already handle:** Cloudflare hides email addresses on the live
  site (`[email protected]`, `/cdn-cgi/` links), so they differ from the local build; hidden
  spam-trap form fields are not tap targets. Don't spend time on these.
- **Build dates:** a sitemap's lastmod changes on every build. That is not a URL change.
- **Measure a fix before writing it up.** Check the screenshot or page facts changed by the
  amount you claim; if a fix didn't work, undo it and say so in CHANGES.md.
- **Compare like with like.** Local scores against the local current site, live against live.
  Measure speed only while nothing is building.
- **Long runs lose their memory.** Keep RUN.md current after every stage: it is how the run
  picks up again after the conversation is summarised.
- **Don't wait in small steps.** One background job per stage with a done marker, then one
  `waitfor.py` call, not a progress ping per page.

## LOCKED: never change without the user's explicit yes

- URLs, slugs, canonicals and redirects.
- Title, meta description and H1, and the wording of H2s on pages that rank.
- Any text listed as AI-cited or ranking: keep it word for word, and keep it in the HTML on
  phone and desktop.
- Schema, hreflang, robots tags, alt text on existing images, and internal links. Links can
  be added, never removed.
- No text is removed. You may add text, rearrange the layout around it, or fold it into an
  accordion on phones.

When the user approves a locked change, add it to `approved_changes` in protect.json, for example:
`{"page": "/", "field": "title", "match": "new wording", "approved_by": "site owner", "date": "2026-12-14"}`.
The check then counts it as approved instead of failing.

## Speed budget (must match or beat the baseline)

- Lighthouse 95+ on mobile and 100 on desktop for Performance, Accessibility, Best Practices
  and SEO.
- LCP under 2.5s on mobile, CLS under 0.1. INP under 200ms: lab runs can't measure INP, so
  Total Blocking Time under 200ms stands in for it. Use Search Console field data when there is any.
- Subset fonts, use `font-display: swap`, and preload only the main font.
- Hero image under about 150KB. Code, fonts and other files no more than 10% above baseline.
  Extra pictures may take the whole page up to 160% of today's weight, but only while every
  speed check above still passes and the new pictures further down are lazy-loaded. Beyond
  that, the user must agree.

## Ground rules

- Plain English, in the spelling and currency the site already uses.
- Never print, commit or paste passwords, API keys or tokens.
- Don't delete files or data without asking. Backups are never overwritten.
- Use the business's brand skill for anything with its name on it.
- Show the diff plus 390-wide and 1440-wide screenshots before anything ships.

Credits: see CREDITS.md.
