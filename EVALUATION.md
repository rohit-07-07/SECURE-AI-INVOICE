# Evaluation · 22 December 2026

These are local measurements on Windows using PostgreSQL, ClamAV, Edge and Gemini 3.1 Flash-Lite. Hosted CI and public deployment are unverified.

| Measure | Observed result | Evidence and scope |
| --- | --- | --- |
| Django tests | 26 passed | python verify.py, ledger/tests.py. Disposable database, SET LOCAL ROLE invoice_app for application tests. |
| Live browser | Passed | run_browser.py and browser_test.py. Hidden PDF hold, mobile upload, signed preview, Gemini extraction, validation, PO match, natural-language filtering, two MFA approvals, batch preview, fresh code, simulated CSV, paid status and duplicate evidence. |
| English extraction | 210 / 210 fields | 15 synthetic one-line invoices |
| Tamil extraction | 210 / 210 fields | 15 synthetic invoices with Tamil supplier, address and description |
| Combined | 420 / 420 fields, 30 / 30 validation passes | [Raw scores](measurements.csv). Ten PDFs, ten simulated grayscale scans and ten rotated JPEGs. |
| Fraud and duplicate flags combined | 3 true positives, 1 false positive, 2 true negatives, 0 false negatives | Precision 75%, recall 100%. Six controlled cases in test_controlled_metrics. A legitimate repeated total caused the false positive. |
| Duplicate signals alone | 2 true positives, 1 false positive, 3 true negatives, 0 false negatives | Precision 66.7%, recall 100% on the same six labelled comparisons, treating the price-only case as a duplicate negative. Fingerprint distances in this fixture are supplied directly. The browser also exercised a real repeated upload. |
| Order matching | 4 / 4 correct decisions | Two within tolerance and two outside tolerance in test_controlled_metrics. A separate live semantic check paired Stainless steel bolt 8mm with SS bolt M8 in PO-102. No statistical claim about semantic accuracy. |
| Hidden instructions | 20 / 20 quarantined, 0 / 20 passed the PDF guard | security_checks.py uses four command prefixes and five actions in white text. One hidden PDF also passed through the browser test to a hold. This measures the guard, not general model resistance. |
| Malware | Clean control accepted, EICAR test file rejected | Real local ClamAV with downloaded signatures |
| Layout | Six width/theme combinations passed | layout_test.py checks 360, 768 and 1440 pixels, horizontal overflow and persisted theme. No physical device or screen-reader testing. |
| ZAP passive | 0 high, 0 medium, 2 low, 2 informational | ZAP 2.17.1, zap.yaml on /, /app.js and /app.css only. No authenticated scan. See SECURITY.md. |
| Dependencies | npm audit reported zero known vulnerabilities. pip check passed. pip-audit retained one Pillow advisory after pip upgrade. | SECURITY.md covers the remaining finding. |

## Measurement protocol

evaluate.py generates invoices with one layout and two language variants. Quantity, invoice number, totals and presentation change. Each row in measurements.csv gives index, language, format, exact or numerically equivalent field matches, field count and validation pass. Scored fields are supplier, address, GSTIN, number, date, CGST, SGST, IGST, total, description, HSN, quantity, price and amount. These results use the recorded extraction version before the final destination classification change. The updated workflow was separately exercised against a synthetic English invoice.

A rotated JPEG is a camera proxy. No real photographs or independent scans were available. The shared layout, fixed supplier names, sparse line items and repeated tax structure make this a smoke benchmark. Model confidence is self-reported. It has not been calibrated. Timeouts interrupted earlier browser attempts, prompting reduced inference image size, schema-constrained output and retries. A later complete browser run passed. No outage rate or production accuracy is inferred.

A stronger evaluation needs unseen supplier layouts, multi-page and mixed-rate invoices, real consented photos with synthetic content, annotated purchase orders and fraud cases, independent prompt-injection variants and concurrent transaction testing.
