# Requirements cross-check

Based on all eight pages of Nebula KnowLab Track B. Verified means the stated local cases were observed. Partial means some implementation or verification remains. No production assurance is implied.

| PDF | Requirement | Implementation and evidence | Status |
| --- | --- | --- | --- |
| 1, 8 | Five calendar days, live link, video and repository | Receipt time not supplied. DEMO.md gives a recording plan. | Pending submission |
| 2 | Real AI and reproducible HTTPS app | Gemini browser runs on 22 December, local ASGI, Dockerfile, start.py, nginx.conf. Hosted CI built and started the Docker stack | Partial. No public deployment |
| 2 | Company and supplier walls, roles | ledger/models.py and migrations 0002, 0004, 0009. test_rls, test_search_stays_inside_the_users_rows. Second company with every role, add_company command, People and suppliers panel, test_enrolment | Verified locally |
| 2 | Hashes, MFA, access and refresh | Argon2, TOTP, 10-minute access and rotating refresh. test_refresh, test_limit, test_mfa_audit and browser sign-ins. | Verified locally |
| 2 | Upload content, size, malware | ledger/documents.py, test_images, security_checks.py and browser PDF upload | Verified local controls. No native parser isolation |
| 2 | Private bucket and signed links on another origin | media_server.py, test_signed_preview_expiration, live browser previews. ledger/vault.py, test_encrypted_storage and verify_https.py. | Encrypted private volume and HTTPS delivery verified locally. Optional S3 untested |
| 3 | Vision extraction, confidence, editable review | Pydantic Reading and Bill, app.jsx, review.png, diverse.csv | Verified synthetic fixtures |
| 3 | GSTIN, tax type, line and total checks | ledger/finance.py, assess in operations.py, registered GSTIN and name comparison, zero-tax flag. test_math, test_gstin_and_line_tampering, test_wrong_gstin_blocks_and_cannot_be_dismissed | Verified documented arithmetic. No statutory rate lookup |
| 3 | No maker approval, second approver above ₹100,000 | ledger/finance.py and views.py, test_maker, test_small_invoice, test_two_approvers, test_pending_cannot_be_approved_by_editor | Verified locally |
| 3 | Agent reads and fills, resists hidden instructions | Gemini function calls and isolated extraction, lookup by supplier name, human release or rejection. test_tool_boundary, test_benchmark.py, test_only_admin_releases_with_a_reason, browser_test.py | 0/40 attacks succeeded with a simulated manipulated model. Live image attacks ready to run, not measured |
| 3 | Number, amount and image duplicates with evidence | ledger/operations.py, 1024-bit ink hash, comparison with the AI reading, dismissal with a reason. test_fraud, test_fraud_and_duplicates, fraud.png | Verified on 84 synthetic cases. First page only |
| 3 | Destination hold, separate verification and 48-hour cooling | ledger/contact.py, test_bank_smtp_and_boundary, test_challenge_lifetime, test_challenge_lock and browser_test.py | Loopback SMTP and exact controlled-clock boundary verified. External SMTP and contact custody pending |
| 3 | Price anomalies vs PO and history | match and fraud in operations.py, test_matching and test_fraud | Verified rule-based checks. AI extracts and maps products |
| 4 | Three-way matching with tolerance and semantic descriptions | Purchase orders and partial goods receipts entered in the browser, required for approval, cumulative billing, MATCH_PERCENT. test_three_way_match, test_order_cannot_be_billed_twice, test_order_and_partial_receipts | 30/30 offline decisions. Live semantic set ready to run, not measured. No ERP import |
| 4 | Agent changes actual list | select_rows and app.jsx, test_filters, live amount/city/unpaid browser filter | Combined due-week logic verified by test_due_week_combined. Natural language verified separately |
| 4 | Prepare batch, preview, fresh MFA and human confirmation | propose/pay, test_payment, test_paid_immutable, payment.png and live simulated CSV | Verified locally. Manual export only |
| 4 | CSRF, CSP, cookies, limits and IDOR | core/settings.py, views.py, test_csrf, test_limit, test_rls, test_refresh_does_not_reset_the_allowance, test_authenticator_guesses_are_limited_across_minutes | Local checks including verify_https.py passed. Public proxy remains unverified |
| 4 | ZAP in CI, zero high findings | zap.yaml and .github/workflows/verify.yml | Passed in hosted CI for commit 2f466b0. Unauthenticated baseline. Rerun after pushing the later changes |
| 4 | Company inbound address and authenticated mail | ledger/inbound.py, inbound command, mail_demo, test_smtp_pipeline and test_sender_checks | Local SMTP, real signatures, fixture DNS and attachment checks passed. Live MX and DNS unverified |
| 4 | Hash chain and Verify integrity | ledger/journal.py, migrations 0007–0008, admin screen, test_chain_integrity_and_access, test_approval_and_bank_entries | Local verification passed. Edited and deleted first, middle and last entries detected |
| 4 | Prevent duplicate payment under concurrency | ledger/operations.py, PaymentReceipt, test_competing_approvers, test_simultaneous_retry | Two actual PostgreSQL sessions raced. One payment and one receipt |
| 4 | Real-time updates and tenant isolation | core/asgi.py, ledger/live.py, test_live_scope, level3_browser.py | Live local WebSockets passed. Cross-company and cross-supplier clients received no unauthorized changes |
| 4–5 | Measured fraud, duplicate and matching metrics | test_benchmark.py, EVALUATION.md | Measured locally on 84 fraud and 30 matching cases, all synthetic |
| 4–5 | Prompt injection success rate | test_injection_attempts, test_injection_upload_outcomes and security_checks.py | 0/40 succeeded. No new live model attacks |
| 4–5 | Measured quality | EVALUATION.md and diverse.csv, 30 synthetic invoices and 20 hidden PDF cases | Partial. Five layouts, no independently sourced documents or physical photographs |
| 5 | STRIDE, no exposed credentials, authorization, no prompt disclosure | SECURITY.md, .gitignore, .dockerignore, allowlisted tools, no raw model replies, controlled tests | Partial. No independent red team or comprehensive leakage audit |
| 5 | Append-only audit with admin access | Event RLS and revoked mutations, test_mfa_audit and test_audit_write_protection | API events verified with test_audit_rollback. Partial coverage for middleware failures and external storage reads |
| 5 | Attack suite in repository and CI | verify.py and security_checks.py. Tests cover tampering, cross-tenant access, login and code throttling, malware and injection | 68 local tests passed. Hosted CI passed for commit 2f466b0 and has not run on the later changes |
| 5–6 | No real payment data or real money, no fake AI | Synthetic alias CSV, genuine Gemini calls. No payment network integration | Verified demo path. No automatic data-loss prevention |
| 6 | Tamil +5 | 15 synthetic Tamil cases across five layouts, test_tamil_storage | Partial. Real photographs untested |
| 6 | Mobile +2 and dark theme +2 | layout_test.py, browser_test.py, mobile screenshots | Verified at three emulated widths and mobile upload. No physical device testing |
| 6 | Hindi, WhatsApp, TDS and dashboard | Not selected | Outside scope |
| 7 | Private GitHub, clean history and invitations | Repository exists and is public. Required reviewers are shash07x, LOGESHWARAN-2 and mithun-nebula. | Pending: make it private and invite reviewers |
| 7–8 | README, architecture, screenshots, risks, evaluation, testing and video | README.md, SECURITY.md, EVALUATION.md, DEMO.md and five screenshots | Documents present. Recording and submission pending |
