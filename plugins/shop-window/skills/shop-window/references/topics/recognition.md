# What the shop runs on

Prefix: `REC`. Evidence: `look.py` → `recognition`, `blocked`, `pages.*.body_classes`.

## Checks

| ID | What it means | Status | Severity |
|---|---|---|---|
| `REC-MAGENTO2` | The pages show Magento 2, with the front end where it can be told (Luma or Blank, a Luma-style theme, Hyvä, Breeze, or a separate headless front end). | Verified with two or more signs, Inferred with one | Information |
| `REC-MAGENTO1` | The pages load Magento 1 files. Adobe ended Magento 1 support in June 2020. | Verified for the files, Inferred for what runs the shop | High |
| `REC-UNCLEAR` | Magento could not be confirmed. A headless front end can hide it completely. | Unavailable | Information |
| `REC-BLOCKED` | The shop turned away an ordinary request (401, 403, 406, 429 or a server error), so most checks could not be made. | Unavailable | Information |

If `rules.py assess` says `stop` because the pages show another platform (Shopify, WooCommerce and the like), stop. Say plainly that Shop Window is built for Magento Open Source, Adobe Commerce and Mage-OS shops, and write no report.

## How to judge

- **Signs of Magento 2** are files under `/static/.../frontend/<vendor>/<theme>/<locale>/`, `text/x-magento-init` script blocks, `data-mage-init`, Magento's page-type classes on the body (`cms-index-index`, `catalog-category-view`, `catalog-product-view`), Magento's cookies (`mage-cache-sessid`, `form_key`, `private_content_version` and others) and `X-Magento-*` headers. Two or more is Verified.
- **Edition.** Modules that only Adobe Commerce has (gift cards, reward points, B2B company accounts, Live Search and the others in look.py's list) are a sign of Adobe Commerce: write it as Inferred. Without them, the edition is "not visible from the storefront". Mage-OS looks the same as Magento Open Source from outside: never say which of the two it is.
- **Release line and patch level.** The storefront does not show them. Never guess one from the theme, the look of the pages or a copyright year. Say in part 3 that a check of the code or of the server is needed, and leave it there.

## Traps

- A `<meta name="generator">` tag can say anything. Quote it as the shop's own claim, never as evidence of a version.
- A Magento 2 shop can still link to an old Magento 1 file left on the server. If Magento 2 signs are strong, the Magento 1 sign is a stray file: mention it, do not raise `REC-MAGENTO1`.
- A 403 or 429 is often a bot filter, not a broken shop. Do not call the shop down.
