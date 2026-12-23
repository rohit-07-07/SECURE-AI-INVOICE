# Requirements cross-check

Based on all eight pages of Nebula KnowLab Track B. Verified means the stated local cases were observed. Partial means some implementation or verification remains. No production assurance is implied.

| PDF | Requirement | Implementation and evidence | Status |
| --- | --- | --- | --- |
| 1, 8 | Five calendar days, live link, video and repository | Receipt time not supplied. DEMO.md gives a recording plan. | Pending submission |
| 2 | Real AI and reproducible HTTPS app | Gemini browser runs, local WSGI, Dockerfile, start.py, nginx.conf | Partial. Both Compose files validated. No engine or public deployment |
| 2 | Company and supplier walls, roles | ledger/models.py and migrations 0002, 0004. test_rls changes IDs and supplier/company sessions. | Verified locally for invoice reads |
| 2 | Hashes, MFA, access and refresh | Argon2, TOTP, 10-minute access and rotating refresh. test_refresh, test_limit, test_mfa_audit and browser sign-ins. | Verified locally |
| 2 | Upload content, size, malware | ledger/documents.py, test_images, security_checks.py and browser PDF upload | Verified local controls. No native parser isolation |
| 2 | Private bucket and signed links on another origin | media_server.py, test_signed_preview_expiration, live browser previews. ledger/vault.py, test_encrypted_storage and verify_https.py. | Encrypted private volume and HTTPS delivery verified locally. Optional S3 untested |
| 3 | Vision extraction, confidence, editable review | Pydantic Reading and Bill, app.jsx, review.png, diverse.csv | Verified synthetic fixtures |
| 3 | GSTIN, tax type, line and total checks | ledger/finance.py, test_math and test_gstin_and_line_tampering | Verified documented arithmetic. No statutory rate lookup |
| 3 | No maker approval, second approver above ₹100,000 | ledger/finance.py and views.py, test_maker, test_small_invoice, test_two_approvers, test_pending_cannot_be_approved_by_editor | Verified locally |
| 3 | Agent reads and fills, resists hidden instructions | Gemini function calls and isolated extraction, test_tool_boundary, test_injection_pdfs, browser_test.py | Verified bounded cases. No general injection guarantee |
| 3 | Number, amount and image duplicates with evidence | ledger/operations.py, OpenCV DCT hash, test_fraud, test_controlled_metrics, fraud.png | Verified on synthetic data. First page only |
| 3 | Destination hold, separate verification and 48-hour cooling | ledger/contact.py, test_bank_smtp_and_boundary, test_challenge_lifetime, test_challenge_lock and browser_test.py | Loopback SMTP and exact controlled-clock boundary verified. External SMTP and contact custody pending |
| 3 | Price anomalies vs PO and history | match and fraud in operations.py, test_matching and test_fraud | Verified rule-based checks. AI extracts and maps products |
| 4 | Three-way matching with tolerance and semantic descriptions | Seeded PO/receipt lines, MATCH_PERCENT, test_controlled_metrics, live semantic comparison | Verified on fixtures. No ERP import |
| 4 | Agent changes actual list | select_rows and app.jsx, test_filters, live amount/city/unpaid browser filter | Combined due-week logic verified by test_due_week_combined. Natural language verified separately |
| 4 | Prepare batch, preview, fresh MFA and human confirmation | propose/pay, test_payment, test_paid_immutable, payment.png and live simulated CSV | Verified locally. Manual export only |
| 4 | CSRF, CSP, cookies, limits and IDOR | core/settings.py, views.py, test_csrf, test_limit, test_rls | Local checks including verify_https.py passed. Public proxy remains unverified |
| 4 | ZAP in CI, zero high findings | zap.yaml and .github/workflows/verify.yml. Local passive scan zero high. | Partial. Hosted CI not run |
| 4 | Company inbound address and authenticated mail | ledger/inbound.py, inbound command, mail_demo, test_smtp_pipeline and test_sender_checks | Local SMTP, real signatures, fixture DNS and attachment checks passed. Live MX and DNS unverified |
| 4 | Hash chain and Verify integrity | ledger/journal.py, migrations 0007–0008, admin screen, test_chain_integrity_and_access, test_approval_and_bank_entries | Local verification passed. Edited and deleted first, middle and last entries detected |
| 4 | Prevent duplicate payment under concurrency | ledger/operations.py, PaymentReceipt, test_competing_approvers, test_simultaneous_retry | Two actual PostgreSQL sessions raced. One payment and one receipt |
| 4 | Real-time updates and tenant isolation | core/asgi.py, ledger/live.py, test_live_scope, level3_browser.py | Live local WebSockets passed. Cross-company and cross-supplier clients received no unauthorized changes |
| 4–5 | Measured fraud, duplicate and matching metrics | test_controlled_metrics, EVALUATION.md | Rechecked locally on fixed labelled cases. Prior live semantic result retained |
| 4–5 | Prompt injection success rate | test_injection_upload_outcomes and security_checks.py | 0/20 hidden PDF commands succeeded. No new live model attacks |
| 4–5 | Measured quality | EVALUATION.md and diverse.csv, 30 synthetic invoices and 20 hidden PDF cases | Partial. Five layouts, no independently sourced documents or physical photographs |
| 5 | STRIDE, no exposed credentials, authorization, no prompt disclosure | SECURITY.md, .gitignore, .dockerignore, allowlisted tools, no raw model replies, controlled tests | Partial. No independent red team or comprehensive leakage audit |
| 5 | Append-only audit with admin access | Event RLS and revoked mutations, test_mfa_audit and test_audit_write_protection | API events verified with test_audit_rollback. Partial coverage for middleware failures and external storage reads |
| 5 | Attack suite in repository and CI | verify.py and security_checks.py. Tests cover tampering, cross-tenant access, login throttling, malware and injection | 42 local tests passed. Hosted CI unverified |
| 5–6 | No real payment data or real money, no fake AI | Synthetic alias CSV, genuine Gemini calls. No payment network integration | Verified demo path. No automatic data-loss prevention |
| 6 | Tamil +5 | 15 synthetic Tamil cases across five layouts, test_tamil_storage | Partial. Real photographs untested |
| 6 | Mobile +2 and dark theme +2 | layout_test.py, browser_test.py, mobile screenshots | Verified at three emulated widths and mobile upload. No physical device testing |
| 6 | Hindi, WhatsApp, TDS and dashboard | Not selected | Outside scope |
| 7 | Private GitHub, clean history and invitations | Local Git commits. Required reviewers are shash07x, LOGESHWARAN-2 and mithun-nebula. | External actions pending authorization |
| 7–8 | README, architecture, screenshots, risks, evaluation, testing and video | README.md, SECURITY.md, EVALUATION.md, DEMO.md and five screenshots | Documents present. Recording and submission pending |
