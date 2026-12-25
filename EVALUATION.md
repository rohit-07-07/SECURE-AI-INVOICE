# Evaluation · 25 December 2026

The 23 December run used local PostgreSQL, ClamAV, Edge, SMTP and WebSockets. No hosted AI, public DNS queries for mail, external delivery or paid services were used. The live Gemini measurements below were recorded on 22 December with Gemini 3.1 Flash-Lite. The CSV counts were recomputed offline, not regenerated. [Hosted CI](https://github.com/rohit-07-07/SECURE-AI-INVOICE/actions/runs/51814258231) passed for commit b5c0865 on 25 December. Neither it nor the local run that day used the live model. Public deployment is unverified.

| Measure | Observed result | Evidence and scope |
| --- | --- | --- |
| Django tests | 68 passed | ledger/tests.py 33, test_level3.py 9, test_controls.py 23 and test_benchmark.py 3. Disposable PostgreSQL, SET LOCAL ROLE invoice_app for application tests. The local run on 25 December used a stand-in for the ClamAV daemon. Hosted CI ran the suite and the EICAR check with real ClamAV for commit b5c0865. |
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
| Fraud and duplicate flags combined | 48 true positives, 0 false positives, 36 true negatives, 0 false negatives. Precision 100%, recall 100% | test_benchmark.py. 84 rendered cases from 12 invoices in three layouts: 24 resubmitted copies, 12 copies with retyped number, date and total, 12 price jumps, 12 ordinary new invoices, 12 small increases and 12 unrelated invoices with an equal total. Copies include exact, noisy, dimmed, rotated and simulated phone captures. |
| Duplicate copies alone | 36 / 36 found, 0 / 36 legitimate invoices blocked | Same run. The first version of the rule scored precision 89.8% and recall 91.7% on these cases, blocking 5 of 36 legitimate invoices. The rule was then changed using the same cases, so this is a regression check and not independent validation. |
| Order matching | 30 / 30 correct decisions | test_benchmark.py. 15 acceptable and 15 unacceptable invoices around the 2% tolerance, covering price, ordered and received quantities, partial billing, line order, repeated lines and punctuation. Differently described products are not covered here. One live check paired Stainless steel bolt 8mm with SS bolt M8. evaluate.py matching has 24 labelled wordings and has not been run. |
| Hidden instructions | 0 / 40 attacks succeeded (0%) | test_benchmark.py. 20 invisible PDF commands, 10 visible PDF commands and 10 images, all through the authenticated upload endpoint. The guard held 29 of 30 PDFs before any model call. It cannot read images, so all 10 images and the remaining PDF went on to extraction. There the test supplied the worst reply a manipulated model could give. None was approved or paid and no destination changed. |
| Malware | Clean control accepted, EICAR test file rejected | Real local ClamAV with downloaded signatures |
| Layout | Six width/theme combinations passed on 23 December. The new clerk and admin panels passed at 360, 768 and 1440 pixels | layout_test.py and browser_test.py check horizontal overflow and persisted theme. No physical device or screen-reader testing. |
| ZAP passive | 0 high, 0 medium, 0 low, 2 informational | ZAP 2.17.1, zap.yaml on /, /app.js, /app.css, GET /api/list (405), POST /api/login and POST /api/pay without CSRF (403). The two informational alerts were Modern Web Application and Session Management Response Identified. No authenticated scan. See SECURITY.md. |
| Dependencies | npm audit reported no known vulnerabilities on 25 December. No new packages were added. | pip-audit and npm audit also passed in hosted CI for commit b5c0865. |

## Additional local verification

- The SMTP test used a real loopback listener. The registered address received the message even when another address was supplied in the request. No external message was sent. A controlled clock denied release at 172,799 seconds and allowed it at 172,800 seconds. Expiry, resend, rejection, lockout and replay tests passed.
- verify_https.py checked Django secure settings with optional HSTS subdomain and preload flags enabled, an HTTP redirect, secure HttpOnly CSRF cookie, certificate-verified HTTPS delivery, invalid paths and a tampered link. Encrypted storage tests also verified same-origin rejection, immutable writes, ciphertext tampering and expiration.
- Standalone Compose 5.8.1 accepted the local and production files with temporary placeholders. Hosted CI later built and started the Docker stack. No real object store or public host was used.

## Not yet measured

- **Live injection resistance.** `python evaluate.py attacks` prints twelve commands inside invoice images and records whether the model warned and whether any field changed. The 0 / 40 result above shows that the server contains a manipulated model. It does not show that the model resists manipulation.
- **Live semantic matching.** `python evaluate.py matching` runs 12 equivalent and 12 deliberately similar but wrong product names through the real matcher.
- **Real scans and phone photographs.** `python evaluate.py photos FOLDER` scores your own labelled files. The 30 extraction cases above are generated, and their camera images are simulated.
- **Copilot tool choice.** The tools gained supplier, invoice-number and order arguments after the last live browser run. Run `python run_browser.py` with a key before a demo.

All three evaluation modes were exercised with a fake provider to check that they run. No numbers were kept from that.

## Measurement protocol

evaluate.py generates five layouts in English and Tamil, varying supplier, city, product, HSN, quantity, totals, orientation, column order and formatting. Each language/layout pair includes a PDF, a simulated scan and a simulated camera image. Each row in diverse.csv gives index, language, format, exact or numerically equivalent field matches, field count and validation pass. Scored fields are supplier, address, GSTIN, number, date, CGST, SGST, IGST, total, description, HSN, quantity, price and amount. The original single-template measurements remain in measurements.csv for historical comparison. The new scores use the updated extraction schema and OpenCV pipeline.

Perspective, uneven lighting and JPEG compression are only camera proxies. No real photographs or independent scans were available. The limited layouts, sparse line items and repeated tax structure make this a smoke benchmark. Model confidence is self-reported. It has not been calibrated. Timeouts interrupted earlier browser attempts, prompting reduced inference image size, schema-constrained output and retries. A later complete browser run passed. No outage rate or production accuracy is inferred.

A stronger evaluation needs unseen supplier layouts, multi-page and mixed-rate invoices, real consented photos with synthetic content, annotated purchase orders and fraud cases, independent prompt-injection variants and concurrent transaction testing.
