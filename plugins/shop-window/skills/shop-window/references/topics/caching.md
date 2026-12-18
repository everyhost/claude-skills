# Caching and compression

Prefix: `CACHE`. Evidence: `look.py` → `pages.*.headers`, `pages.*.second_visit_headers`, `pages.*.ttfb_first_s`, `pages.*.ttfb_second_s`, `pages.*.content_encoding`, `static_file`.

## Checks

| ID | What it means | Status | Severity |
|---|---|---|---|
| `CACHE-DEV-MODE` | An `X-Magento-Cache-Debug` header was sent. Adobe's guide says these headers are shown only in developer mode. | Verified for the header, Inferred for the mode | Medium |
| `CACHE-SLOW` | Both visits to a page took longer than Google's 0.8 second guide to start arriving (or the second did and the page was plainly made afresh). | Verified for the timings, Inferred that the page cache is not answering | Medium if the answers show the page was made afresh, or the time is poor (over 1.8 s); Low otherwise |
| `CACHE-NO-COMPRESSION` | A page over 10 KB came back without gzip although the request asked for it. | Verified | Medium |
| `CACHE-STATIC` | A static file (CSS or JavaScript) is marked to be kept for under a week, or not at all. If `static_file.url` is null, no file was fetched: say so in part 2 and do not raise this finding. | Verified | Low |

## How to judge

- The first visit to a page may fill the cache; the second should come from it. That is why look.py visits each page twice.
- Time to first byte includes the distance between where the check ran and the shop. A check run from far away adds time. Say where it ran from if you know, and keep `CACHE-SLOW` Inferred.
- Signs of a cache in front of the shop: `X-Varnish`, `Via: varnish`, `Age` above 0, `X-Cache: HIT`, `cf-cache-status: HIT`, `x-served-by`. Report what was seen in part 3. Magento's own Varnish setup removes most of these headers, so their absence proves nothing.
- Magento sends `Cache-Control: no-store, no-cache` to browsers for HTML pages even when its full page cache is working. Do not treat that header as a fault.
- Whether the second visit got a stored copy: rules.py reads it from the answers and gives it in the `CACHE-SLOW` evidence. A cache header that says hit or miss (`X-LiteSpeed-Cache`, `X-Cache`, `X-Magento-Cache-Debug`) is taken at its word. Otherwise it compares the `Expires` header across the two visits: Magento writes it when it makes the page (dated a year back when it tells browsers not to keep the page), so a stored copy keeps the first visit's `Expires`, while a page made afresh moves on with the `Date` header. A stored copy that is still slow points to the network, a service in front of the shop or the server itself rather than a cache that is off.

## Traps

- Do not suggest turning on developer-only headers to "check the cache". Suggest the shop's developer checks the cache from the server.
- A slow second visit on one page among several fast ones may be a page the cache leaves out on purpose. Say which pages were slow.
