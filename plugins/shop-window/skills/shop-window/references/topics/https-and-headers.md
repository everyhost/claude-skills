# HTTPS, security headers and cookies

Prefixes: `TLS` and `HDR`. Evidence: `look.py` → `address`, `tls`, `plain_http`, `pages.home.headers`, `pages.*.cookies`, `pages.*.mixed_content`.

## Checks

| ID | What it means | Severity |
|---|---|---|
| `TLS-NOT-HTTPS` | The shop's own address is plain http. | High |
| `TLS-CERT-INVALID` | Browsers would not trust the certificate (expired, wrong name, unknown issuer). | High |
| `TLS-CERT-EXPIRY` | Two days or fewer left: High. Less than a sixth of its life (and under 14 days) left on a certificate of 30 days or longer: Medium, Inferred that renewal has failed. | High or Medium |
| `TLS-HTTP-OPEN` | The plain http address shows the shop instead of redirecting to https. | Medium |
| `TLS-HTTP-TEMPORARY` | The http to https redirect is temporary (302, 303 or 307). | Low |
| `TLS-HSTS` | No Strict-Transport-Security header, or a max-age under one year. | Low |
| `TLS-MIXED` | An https page loads scripts or styles over http (Medium: browsers block them) or pictures (Low). | Medium or Low |
| `HDR-BASICS` | No X-Content-Type-Options: nosniff, or no Referrer-Policy. | Low |
| `HDR-FRAMING` | Neither X-Frame-Options nor a frame-ancestors rule, so other sites can frame the shop. Magento sends X-Frame-Options by default. | Medium |
| `HDR-SOFTWARE` | Server or X-Powered-By shows software version numbers. | Low |
| `HDR-COOKIE` | The session cookie (PHPSESSID) is set without Secure (on https) or HttpOnly. | Medium |

## How to judge

- Read the headers of the home page. Where a header differs between pages, say which.
- Certificate dates come from the connection itself, in `tls`. Short certificates (a few days) are normal for some issuers: judge by `lifetime_days`, as rules.py does.
- Magento's JavaScript needs to read some of its own cookies (`form_key`, `mage-cache-sessid`, `private_content_version` and others). Their lack of HttpOnly is by design: never report it.
- A Content-Security-Policy in report-only mode is normal on Magento's storefront pages. Do not raise a finding for it.

## Traps

- A content delivery network can add or remove headers. If one is in front (for example a `cf-ray`, `x-served-by` or `via` header), say the fix may belong in its settings rather than the shop's.
- Never test anything by sending odd requests. Every check here reads what an ordinary visit already returned.
