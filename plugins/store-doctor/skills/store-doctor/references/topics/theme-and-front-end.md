# Topic: theme and front end

The front end is what shoppers see. From a project folder the useful questions are: what is it built on, how much has been customised, and what will that cost at upgrade time. Speed and appearance cannot be judged from code alone.

## Where the evidence comes from

- `themes.in_app_design`, `packages.third_party_themes`, `packages.hyva_packages` in `project_facts.py`.
- Files under `app/design/`, safe to open.

## Checks

| ID | Look at | How to judge | Usual severity |
|---|---|---|---|
| `THM-STACK` | Theme parents and theme packages | Name the front-end family: the platform's built-in themes, Hyvä (a `parent` of a Hyvä theme, Hyvä packages, a `web/tailwind` folder), or a separate ("headless") front end where the folder has little or no theme. This decides which later advice applies. | Information |
| `THM-PARENT-MISSING` | A theme whose `parent` names a theme that is neither in `app/design` nor in the lock file | The theme cannot work without its parent. Usually a package was removed. | High |
| `THM-OVERRIDE-COUNT` | `template_overrides` per theme | Each overridden template is a copy of the original that will not receive the original's fixes. A large number raises upgrade cost. Give the count. Do not call a number "too many" without saying why. | Information, or Low when large |
| `THM-CHECKOUT-OVERRIDES` | Overridden templates or script files under checkout, payment or customer-account folders of a theme | These are the copies most likely to miss a security or checkout fix after an upgrade. List them. | Medium |
| `THM-UNSAFE-OUTPUT` | Read a sample of overridden templates | Values printed into the page without escaping, especially anything from the web address or a form. Quote file and line. | High when the value comes from a visitor |
| `THM-INLINE-THIRD-PARTY` | Templates that load scripts from other websites | Each is a third party able to run code on the shop's pages, including checkout. List the host names. | Medium on checkout pages. Low elsewhere. |

## Traps

- **Front-end families differ.** Advice written for one (for example about script bundling) is wrong for another. Name the family first and keep advice inside it.
- **Do not judge speed, layout or accessibility here.** Those need the page in a browser, which is not part of this version. List them under what was not checked.
- **A theme with no overrides is fine.** Absence of customisation is not a finding.
- **A project with no theme at all** may be headless or may rely on a packaged theme. Check the lock file before saying anything is missing.
