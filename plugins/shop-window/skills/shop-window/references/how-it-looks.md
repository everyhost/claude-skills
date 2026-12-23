# How Shop Window looks at a shop

Shop Window sees a shop the way a visitor's browser does, and no further. This page says exactly what that means, so that the person running it can tell a shop's owner, and so that you can apply it in cases the hub does not spell out.

## What is fetched

`scripts/look.py` makes at most 24 requests, at least one second apart, with its own honest name in the user agent (`ShopWindow/1.1.0`, with a link to the project):

1. `robots.txt`, first, so that the shop's own rules are known before any other page is picked. look.json keeps its User-agent, Allow, Disallow and Crawl-delay lines (`robots_txt.rule_lines`), so a finding can quote the exact rule.
2. The home page, twice. The second visit shows whether the page cache answers. The home page is also where Magento is confirmed first: if it shows another platform's signs (Shopify, WooCommerce, BigCommerce, PrestaShop, Wix, Squarespace) and none of Magento's, look.py also opens the first page in the shop's menu, because a separate front page (a WordPress site, say) can sit in front of a Magento shop. If that page shows no Magento either, look.py stops there and asks for nothing else.
3. The first page in the shop's menu and one product page, twice each, picked from the home page's own links. The menu page is called a category page only if it shows a category's signs (Magento's category body class or a list of products); otherwise look.json files it under `menu`. The product page is picked from the category page's products, then the menu page's, then the home page's, so a menu page that lists only sub-categories does not leave the check without one. If no product page can be found, look.json says so and the product checks are not made. A page that robots.txt asks robots to keep out of is never picked.
4. Up to three more pages the person names with `--page`.
5. The plain http address, once, without following it, to see whether it moves visitors to https.
6. The sitemap named in robots.txt, or `/sitemap.xml`.
7. `/llms.txt`.
8. One static file the home page loads from the shop's own site (a stylesheet in Magento's `/static/` folder if there is one, otherwise the first stylesheet or script file), to read how long browsers may keep it. If the home page names none, look.json says so under `static_file.note`.

Redirects are followed only on the same site, and each one counts towards the limit.

`scripts/speed.py` opens the home page and a product page in Chrome through Lighthouse, the way a first-time visitor would, loading what the page itself asks for: its pictures, scripts and styles, and anything they call from other sites. Run as the hub shows, that is six loads of the home page (three phone, three desktop) and three of the product page (phone), so tell the person about them as well as look.py's requests. speed.py then cuts the whole-page pictures into screen-high pieces with Chrome on this computer, from the saved pictures alone: nothing more is fetched for them. With the person's agreement it asks Google's PageSpeed Insights to do the same, which sends the page's public address to Google.

## What is never fetched

Nothing a visitor's browser does not ask for on its own. look.py refuses, even when named or redirected to:

- admin, backend, setup and installer addresses
- checkout, basket, account, wishlist and newsletter addresses
- the REST, GraphQL and SOAP APIs, and Magento's version address
- backups, logs, config files, archives and hidden files (anything starting with a dot)

It never logs in, submits a form, adds to a basket or runs the shop's scripts. It never guesses addresses to see what is there. A check that probes a shop for weaknesses is a different kind of tool, needs the owner's written permission, and is not this one.

## Whose shop

Shop Window is for shops the person owns or looks after, or has been asked to check. It makes the same kind of requests as a visitor browsing a few pages, but say who it is for in step 2 of the hub and, if it is plainly someone else's shop and nobody has asked for the check, say what the person can and cannot learn this way before going ahead.

Addresses on a private network (localhost, 10.x, 192.168.x and the like) are refused: Shop Window looks at public shops only.

## When the shop turns the check away

A 401, 403, 406 or 429 answer, or a server error, usually means a firewall or bot filter. Do not try again with another user agent, from another address or by any other route. Write the checks that needed the pages as Unavailable (`REC-BLOCKED`) and say that the owner can allow the check through or run it from another network.

## What it keeps

look.py keeps headers, the shape of each cookie (its name and flags, never its value), and facts about each page (title, headings, counts). It does not keep page text beyond short quotes of anything addressed to AI tools. speed.py keeps Lighthouse's report and pictures in the scratch folder you give it. Nothing is written anywhere else, and nothing about the shop is sent anywhere except to Google's PageSpeed Insights when the person has agreed.
