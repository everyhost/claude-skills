# Search engine basics

Prefix: `SEO`. Evidence: `look.py` → `pages.*` (`title`, `meta_description`, `meta_robots`, `x_robots_tag`, `canonical`, `h1_count`, `structured_data`), `robots_can_fetch`, `sitemap`.

## Checks

| ID | What it means | Severity |
|---|---|---|
| `SEO-NOINDEX` | A main page (home, category or product) tells search engines not to list it. | High |
| `SEO-ROBOTS-BLOCK` | robots.txt stops Googlebot reading the home page or a product page. | High |
| `SEO-PRODUCT-DATA` | The product page has no schema.org Product data, or leaves out price, currency or availability. | Medium |
| `SEO-CANONICAL` | A main page has no canonical link (Low), or points it at another site (Medium). | Medium or Low |
| `SEO-TITLES` | A page has no title, or shares one with another page. | Low |
| `SEO-DESCRIPTIONS` | A page has no meta description. | Low |
| `SEO-HEADINGS` | A page has no main heading, or more than one. | Low |
| `SEO-SITEMAP` | No sitemap at the usual address, or it is not listed in robots.txt. | Low |
| `SEO-NO-PRODUCT-PAGE` | No product page could be picked, so the product checks were not made. | Information |

## How to judge

- A staging or test copy is meant to carry noindex. If the address looks like one (staging., dev., test.), say so and ask, rather than raising `SEO-NOINDEX` as High.
- Magento's Luma front end puts product data in the page as microdata, not JSON-LD. Either counts: look at both in `structured_data`.
- Category pages often have no product data of their own. Do not raise `SEO-PRODUCT-DATA` for them.
- This is not a ranking audit. Do not guess at keywords, rankings or traffic.

## Traps

- A canonical link that points from `www.` to the bare domain (or back) is the same site. rules.py ignores that difference; so should you.
- robots.txt rules for paths like `/checkout/` and `/customer/` are good practice. Only rules that shut out pages meant to be found are a problem.
