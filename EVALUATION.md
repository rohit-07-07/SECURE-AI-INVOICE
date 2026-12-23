# Evaluation · 23 December 2026

The 23 December run used local PostgreSQL, ClamAV, Edge, SMTP and WebSockets. No hosted AI, public DNS queries for mail, external delivery or paid services were used. The live Gemini measurements below were recorded on 22 December with Gemini 3.1 Flash-Lite. The CSV counts were recomputed offline, not regenerated. Hosted CI and public deployment are unverified.

| Measure | Observed result | Evidence and scope |
| --- | --- | --- |
| Django tests | 42 passed | python verify.py, ledger/tests.py and ledger/test_level3.py. Disposable database, SET LOCAL ROLE invoice_app for application tests. |
| Level 3 browser | Passed | python run_browser.py --level3. Four browser profiles observed accepted and flagged mail, isolated live updates, a signed preview, an admin bank-change event and successful integrity verification. |
| SMTP authentication | Passed | A real loopback SMTP listener, temporary DKIM key and fixture DNS. Tested missing SPF, DKIM and DMARC records, altered signed mail with forged authentication headers, invalid file contents, wrong company and duplicate delivery. |
| Hash chain | 9 / 9 changes detected | Edited event content, edited primary key and deleted row at each of three positions. The runtime role was also denied deletion. |
| Competing approvers | 1 payment, 1 receipt | Two independent transactions synchronized at a barrier. One response succeeded, the other was denied. The invoice revision incremented once. |
| Simultaneous retry | 1 payment, identical CSV | Same key and actor. One original and one replay. Another actor and a changed key were denied. |
| WebSocket isolation | Passed | A legitimate socket saw a status change. Two unrelated subscribers saw none. Invalid origin, invalid cookie and a company query were denied. Revoking the session closed the socket. |
| Earlier live Gemini browser run | Passed on 22 December | run_browser.py and browser_test.py. Hidden PDF hold, mobile upload, signed preview, Gemini extraction, validation, PO match, natural-language filtering, two MFA approvals, batch preview, fresh code, simulated CSV, paid status, duplicate evidence, callback verification and early-release rejection. |
| English extraction | 210 / 210 fields | 15 English one-line invoices across five layouts |
| Tamil extraction | 210 / 210 fields | 15 synthetic invoices across five layouts with Tamil supplier, address and description |
| Combined | 420 / 420 fields, 30 / 30 validation passes | [New scores](diverse.csv). Ten digital PDFs, ten blurred noisy grayscale scans and ten perspective-warped JPEGs with uneven lighting. |
| Fraud and duplicate flags combined | 3 true positives, 0 false positives, 3 true negatives, 0 false negatives | Blocking precision rose from 75% to 100%. Recall stayed at 100%. Six fixed cases in test_controlled_metrics. A repeated total alone remains an advisory. The same fixtures informed the rule change, so this is a regression check, not independent validation. |
| Duplicate signals alone | 2 true positives, 0 false positives, 4 true negatives, 0 false negatives | Blocking precision rose from 66.7% to 100%, recall 100% on the same six labelled comparisons, treating the price-only case as a duplicate negative. Fingerprint distances in this fixture are supplied directly. The browser also exercised a real repeated upload. |
| Order matching | 4 / 4 correct decisions | Two within tolerance and two outside tolerance in test_controlled_metrics. A separate live semantic check paired Stainless steel bolt 8mm with SS bolt M8 in PO-102. No statistical claim about semantic accuracy. |
| Hidden instructions | 20 / 20 quarantined, attack success 0 / 20 (0%) | security_checks.py uses four command prefixes and five actions in white text. All 20 went through the authenticated upload endpoint, ClamAV and the PDF guard. All remained held without approval, payment or destination change. The guard prevents these samples from reaching the model. This does not measure general model resistance. |
| Malware | Clean control accepted, EICAR test file rejected | Real local ClamAV with downloaded signatures |
| Layout | Six width/theme combinations passed | layout_test.py checks 360, 768 and 1440 pixels, horizontal overflow and persisted theme. No physical device or screen-reader testing. |
| ZAP passive | 0 high, 0 medium, 0 low, 2 informational | ZAP 2.17.1, zap.yaml on /, /app.js, /app.css, GET /api/list (405), POST /api/login and POST /api/pay without CSRF (403). The two informational alerts were Modern Web Application and Session Management Response Identified. No authenticated scan. See SECURITY.md. |
| Dependencies | Local pip check passed. The earlier Python and npm advisory checks preceded the Level 3 additions. | No fresh online advisory audit of the new dependencies was performed. Run dependency audits in CI. |

## Additional local verification

- The SMTP test used a real loopback listener. The registered address received the message even when another address was supplied in the request. No external message was sent. A controlled clock denied release at 172,799 seconds and allowed it at 172,800 seconds. Expiry, resend, rejection, lockout and replay tests passed.
- verify_https.py checked Django secure settings with optional HSTS subdomain and preload flags enabled, an HTTP redirect, secure HttpOnly CSRF cookie, certificate-verified HTTPS delivery, invalid paths and a tampered link. Encrypted storage tests also verified same-origin rejection, immutable writes, ciphertext tampering and expiration.
- Standalone Compose 5.8.1 accepted the local and production files with temporary placeholders. No engine, hosted CI, real object store or public host was used.

## Measurement protocol

evaluate.py generates five layouts in English and Tamil, varying supplier, city, product, HSN, quantity, totals, orientation, column order and formatting. Each language/layout pair includes a PDF, a simulated scan and a simulated camera image. Each row in diverse.csv gives index, language, format, exact or numerically equivalent field matches, field count and validation pass. Scored fields are supplier, address, GSTIN, number, date, CGST, SGST, IGST, total, description, HSN, quantity, price and amount. The original single-template measurements remain in measurements.csv for historical comparison. The new scores use the updated extraction schema and OpenCV pipeline.

Perspective, uneven lighting and JPEG compression are only camera proxies. No real photographs or independent scans were available. The limited layouts, sparse line items and repeated tax structure make this a smoke benchmark. Model confidence is self-reported. It has not been calibrated. Timeouts interrupted earlier browser attempts, prompting reduced inference image size, schema-constrained output and retries. A later complete browser run passed. No outage rate or production accuracy is inferred.

A stronger evaluation needs unseen supplier layouts, multi-page and mixed-rate invoices, real consented photos with synthetic content, annotated purchase orders and fraud cases, independent prompt-injection variants and concurrent transaction testing.
