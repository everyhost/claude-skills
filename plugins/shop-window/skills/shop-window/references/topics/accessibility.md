# Accessibility basics

Prefix: `ACC`. Evidence: `look.py` → `pages.*.lang`, `images_without_alt`, `form_fields_unlabelled`, `viewport`; `speed.py` → `failing_audits` in the accessibility category.

## Checks

| ID | What it means | Severity |
|---|---|---|
| `ACC-LANG` | A page does not say which language it is in (WCAG 2.2, 3.1.1). | Low |
| `ACC-ALT` | Pictures with no text description at all (WCAG 2.2, 1.1.1). An empty description is fine for decoration and is not counted. | Low |
| `ACC-LABELS` | Form fields, such as the search box, with no label (WCAG 2.2, 4.1.2). | Low |
| `ACC-ZOOM` | The page stops visitors zooming on phones (WCAG 2.2, 1.4.4). | Low |
| `ACC-LIGHTHOUSE` | Lighthouse's own accessibility audits failed (for example colour contrast or tap target size). | Low |

## How to judge

These are basics a machine can see on three pages. They are not an accessibility audit, and the report says so in part 2 and part 6. Never say the shop "meets WCAG" or "is accessible": a machine check cannot show that.

## Traps

- A count of pictures without descriptions on a category page may all be the same kind of picture from one template. Say so: one template fix may cover them all.
