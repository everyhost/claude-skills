# Mobile layout

Prefix: `MOB`. Evidence: `look.py` → `pages.*.viewport`; `speed.py` → the pictures Lighthouse took (`pictures.first_screen`, `pictures.whole_page`) with its phone or desktop emulation.

## Checks

| ID | What it means | Status | Severity |
|---|---|---|---|
| `MOB-VIEWPORT` | A main page has no viewport tag, so phones show a shrunken desktop page. | Verified | High |
| `MOB-LAYOUT` | Something a visitor would see in the pictures: text cut off or too small to read, parts wider than the screen, buttons on top of each other, a pop-up or cookie banner covering most of the first screen. | Inferred | Medium if it stops a visitor seeing or buying, otherwise Low |

## How to look at the pictures

Open each picture and describe only what a visitor would see. A picture is one moment, on one size of screen, in one browser: write what it shows as Inferred and say which picture. Compare phone and desktop: something missing on the phone that is on the desktop is worth a line.

Use the pictures speed.py saved. Pictures taken by simply opening a narrow browser window are not reliable: browsers have a minimum window width, so the page can look cut off when it is not.

Start with the first-screen pictures: they are what a visitor sees before scrolling, and they are a size you can judge. The whole-page pictures are often many screens tall, so opened whole they shrink too far to judge. If your tools can cut a picture into screen-high pieces, look at those. If they cannot, judge the first screen only and say in part 2 that the rest of the page was not looked at.

## Traps

- A cookie banner on a first visit is normal. Raise it only if it hides most of the screen with no clear way to close it.
- A blank or half-drawn picture is usually a slow page, not a broken layout. Check `SPEED-LCP` before raising `MOB-LAYOUT`.
