# Speed and Core Web Vitals

Prefix: `SPEED`. Evidence: `speed.py` summaries → `real_visitors`, `lab`, `scores`, `failing_audits`.

## Checks

| ID | What it means | Status | Severity |
|---|---|---|---|
| `SPEED-LCP` | Largest Contentful Paint: how long the main part of the page takes to appear. Google: good at or under 2.5 s, poor over 4 s. | Verified with real-visitor data, Inferred from a test visit | Medium if poor, Low if it needs improvement |
| `SPEED-INP` | Interaction to Next Paint: how quickly the page responds to a tap or click. Google: good at or under 200 ms, poor over 500 ms. Test visits use Total Blocking Time instead (phone: good at or under 200 ms, poor over 600 ms; desktop: 150 and 350). | As above | As above |
| `SPEED-CLS` | Cumulative Layout Shift: how much the page jumps while loading. Google: good at or under 0.1, poor over 0.25. | As above | As above |
| `SPEED-OLD-HTTP` | Every request to the shop in the test visits used HTTP/1.1 or HTTP/1.0, not HTTP/2 or HTTP/3 (speed.py's `own_protocols`, from Lighthouse's network requests). rules.py drafts it. | Verified for the test visits, Inferred for real visitors | Low |
| `SPEED-NOT-MEASURED` | Speed could not be measured (no Lighthouse and PageSpeed Insights not allowed or not reachable). | Unavailable | Information |

The thresholds come from `data/storefront-rules.json` through `scripts/rules.py`. Quote them from there, with their date.

## How to measure

Run speed.py on the home page and on the product page. Phone first: most shop visits are on phones, and Google judges sites on phone figures.

- **Lighthouse on this computer** opens the page in a new, empty Chrome profile and simulates a mid-range phone on a slow mobile connection. Its figures are a test visit, not real visitors.
- **PageSpeed Insights** (only with the person's agreement, because it sends the page's address to Google) also gives real visitors' figures from the Chrome UX Report when Google has enough visits. Real-visitor figures beat test figures: use them whenever they exist, and say whether they cover this page or the whole site.

## Traps

- One test visit varies. speed.py keeps the middle of three runs; say how many runs there were.
- Lighthouse's 0 to 100 scores are not a grade for the shop. Quote them only as evidence, with the date and the kind of visit.
- A slow test visit from far away can still be fast for local customers. Real-visitor data settles it.
- Lighthouse lists many "opportunities". Report the few that explain a failing measure, in "What is wrong", rather than a finding for each.
- The exception is a fact about the server that affects every page even when no measure fails, such as every request using the old HTTP/1.1 or HTTP/1.0 rather than HTTP/2 or HTTP/3. Raise it once, as `SPEED-OLD-HTTP` (Low): Verified for the test visits, Inferred for real visitors, because a firewall or CDN in front of the shop can answer visitors differently.
