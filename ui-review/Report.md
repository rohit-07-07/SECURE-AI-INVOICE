# Folio visual refresh

The local branch `ui-checkpoint` at `580f141b5240e3544d29478f4cca4a28948c9260` records the starting workspace, including existing edits to README.md, browser_test.py and run_browser.py. Those edits remain untouched. No push or deployment was performed.

## Files changed

- `app.jsx` adds decorative SVG icons, a sign-in illustration and presentation attributes for the existing workspace, status indicators, live updates and selected invoice. Existing buttons, handlers, permission conditions and network requests remain in place.
- `app.css` updates the two themes, spacing, login panel, desktop sidebar, compact header, register, upload form, copilot, invoice fields, payment and warning styling. Keyboard focus, reduced motion and forced colors have explicit styles. Text remains alongside icons and status colors.
- `static/app.js` and `static/app.css` are ignored frontend build outputs.
- `ui-review/` contains this report, [the comparison PDF](Comparison.pdf), [a clickable gallery](index.html), 24 matching full-page PNGs plus three workflow screenshots. The original root screenshot files were restored after testing.

## Verification

| Check | Final result |
|---|---|
| npm.cmd run build | Passed. esbuild needed permission to read the parent directory. |
| Prettier check on both frontend files and git diff --check | Passed |
| verify.py | 42 passed in 26.370 seconds on the final run |
| run_browser.py --offline | Passed with fixed responses. The first run caught lost capitalization on the Supplier label. Restored field capitalization and retested without changing tests. |
| run_browser.py | Passed with live AI on retry with network access. The sandboxed attempt returned a provider connection error. |
| run_browser.py --level3 | Passed, including mail, isolation, live updates, signed preview, destination block and integrity check |
| layout_test.py | Passed at 360, 768 and 1440 px with both themes, including saved theme and horizontal overflow checks |
| Additional Edge screenshots | Login and supplier register fit all six width and theme combinations before and after |
| security_checks.py | 20/20 quarantine cases passed and EICAR rejected |
| verify_https.py | HTTPS preview, denial, secure cookies and redirect passed |
| validate_compose.py | Both Compose files passed validation |
| pip check | No broken requirements |

The invoice workflow exercised upload, quarantine, extraction, validation, order matching, filtering, two approvals, simulated CSV export, duplicate detection, callback verification and early release denial. The checks cover the automated scenarios across Levels 1–3. They do not establish full accessibility conformance or compatibility with every device. Browser checks used Edge.

[Invoice review](review.png) · [Payment preview](payment.png) · [Duplicate warning](fraud.png)
