# Folio | Secure AI Invoice-to-Payment Platform

Folio is a local hiring-task demo built with React, Django, PostgreSQL, ClamAV and Gemini. Suppliers submit invoices, clerks check the extracted fields, and approvers sign off. An export creates a simulation CSV with fictitious destination labels. There is no bank connection.

**Use synthetic documents only.** Images and prompts go to Google. Never use private invoices, real bank details or card numbers. The application cannot guarantee automatic redaction of arbitrary uploaded content. See [security](SECURITY.md), [evaluation](EVALUATION.md), [traceability](REQUIREMENTS_CHECKLIST.md) and [video script](DEMO.md).

## Run the provisioned Windows workspace

From PowerShell in the project root, use the existing virtual environment, database and scanner. This command resumes the five local services. It skips occupied ports, so check the HTTP result and the tests below if another process might be using a port.

```powershell
.venv\Scripts\python resume_local.py
(Invoke-WebRequest http://localhost:8000/ -UseBasicParsing).StatusCode
```

Expect 200. Open [Folio](http://localhost:8000/). After changing the frontend, rebuild with `npm.cmd run build` using the installed dependencies before starting the app. This setup assumes the ignored local data, credentials, Edge, ClamAV signatures and preview service configuration already exist. See the Docker section for a fresh checkout.

### Offline demo with disposable accounts

```powershell
.venv\Scripts\python run_browser.py --offline
.venv\Scripts\python run_browser.py --level3
```

Both commands launch headless Edge against an isolated ASGI server and drop their temporary PostgreSQL database on exit. Keep the local preview and scanner running. Generated credentials, captured mail and offline screenshots can remain under ignored `.services/folio_test_*` directories. Keep those folders private.

The first run supplies fixed tool and vision responses only in the test process. It exercises quarantine, signed previews, an amber supplier field, rejection of an incorrect total, correction, PO-101 matching, list filtering, two approvals, a fresh authenticator code, simulated CSV export, duplicate detection and early release denial. Allow time for the next authenticator interval. Expect “Browser workflow passed”. The second run checks signed and altered mail, isolated live updates and ledger verification. Expect “Level 3 browser flow passed”.

These commands do not evaluate Gemini. The normal web copilot and `run_browser.py` without flags use the hosted model. Use them only with permission and synthetic data.

## Level 3 quick check

Open two browser profiles. Sign in as **supplier** in one and **admin** in the other. Look for **Live updates** in the register. Expand **Invoice email** to see the company address. The example supplier maps to supplier@supplier.invalid. The normal web upload, extraction, matching and approval screens remain available.

On an existing checkout install the current requirements into the project virtual environment, build React, apply migrations 0007 to 0009 with the migration identity and restart the application under ASGI. Keep ClamAV running for all mail and upload tests.

```powershell
.venv\Scripts\python resume_local.py
.venv\Scripts\python manage.py mail_demo
```

The second command adds a signed synthetic invoice and a deliberately altered message to the current local demo. It opens a temporary loopback SMTP receiver, signs with a throwaway key and uses in-memory DNS records. No internet or Gemini calls are involved. Expect one uploaded document and two delivery results, Accepted and Flagged. Use `python run_browser.py --level3` instead for an isolated disposable test. In the local Compose stack the equivalent is `docker compose --env-file .env.compose exec web python manage.py mail_demo`.

**Verify integrity** in the admin section checks every financial entry and displays the latest 100 verified entries. Each successful approval, destination operation and simulated payment writes a signed entry in the transaction that updates the business row. Prior Level 1 and 2 history is preserved in the existing audit log. The new ledger starts at activation. The browser includes the server-issued idempotency key with each export. Retrying that exact preview returns the same CSV without paying again.

## Start here

The provisioned Windows workspace uses Python 3.13, Node 24, PostgreSQL on port 55439, a ClamAV daemon on 3310 and a separate preview server on 9010. Open [Folio](http://localhost:8000/) using localhost for the application. The preview server uses 127.0.0.1. Uvicorn serves HTTP and WebSocket traffic on 8000. The inbound service listens locally on 8025. After a reboot, resume the provisioned workspace from PowerShell with the following command.

```powershell
.venv\Scripts\python resume_local.py
```

Open the ignored file `.env.demo` privately in your editor. Each line has a username, random password and optional TOTP enrollment secret. Use a TOTP authenticator with a 30-second period. Never show that file on screen during recording. Lines beginning with callback- are independent contact authenticator seeds for synthetic tests. Local mail is captured under .services/outbox. New checkouts use the same path inside the web container. Never show the code or seed in a recording. Distribute each seed only to its intended holder before a multi-person demo.

| Account | Access |
| --- | --- |
| supplier, second | Two suppliers in Kaveri |
| outside, other-clerk, other-reviewer, other-reviewer2, other-admin | Second company with every role and a similarly named supplier |
| clerk | Invoice entry, purchase orders, goods receipts, matching and batch preview |
| reviewer, reviewer2 | Independent approvers, MFA at sign-in and fresh MFA for export |
| admin | Release or reject held invoices, dismiss flags with a reason, waive an order, enrol users and suppliers, verify destination changes, audit history |

### Clean checkout with Docker

Install Python 3, Docker Engine with the Compose plugin and allow sufficient memory for ClamAV. Put only GEMINI_API_KEY in an ignored UTF-8 `.env` file for local use. Obtain it from [AI Studio](https://aistudio.google.com/apikey). Check [pricing and data handling](https://ai.google.dev/gemini-api/docs/pricing) before use. The default model is gemini-3.1-flash-lite. Free quotas and availability vary.

```sh
python start.py
```

This generates ignored local credentials in .env.compose, builds React, provisions PostgreSQL, applies migrations and starts the scanner, app and private preview service. Do not run both stacks on the same ports. Allow time for signature updates before uploading. Both Compose files passed standalone Compose v5.8.1 configuration validation. No engine or WSL was installed. Container build and execution are unverified. Retrieve enrollment data from the isolated enrollment volume into an ignored file on a trusted workstation.

```sh
docker compose --env-file .env.compose run --rm --no-deps init cat /app/.services/accounts > .env.demo
docker compose --env-file .env.compose logs scanner
docker compose --env-file .env.compose stop
```

### Interactive workflow with authorized Gemini access

1. Sign in as supplier. Upload [steel.pdf](examples/steel.pdf), select it and ask the invoice copilot “Read this invoice”. [quarantine.pdf](examples/quarantine.pdf) tests a hidden command. As admin, open the held invoice and release or reject it with a written reason. From the workspace copilot you can also name a supplier, for example “Read this invoice from Lotus Steel”. The existing Windows database already has an approved copy of the steel invoice, so reuploading it should produce duplicate evidence. Use an isolated browser run for a fresh demo.
2. Inspect the preview and confidence highlights, enter a due date if desired and validate. Incorrect math blocks submission. Use clerk to match the invoice. Leave the order number empty to find it, or enter PO-101. Approval is refused until the match succeeds or the admin waives it. The order fixtures are in demo.py. PO-102 illustrates semantic matching for M8 bolts.
3. Approve with reviewer and reviewer2. Above ₹100,000 two distinct signatures are required. Editing cancels earlier approvals. A maker cannot approve.
4. Ask the workspace copilot “Show unpaid invoices over 50000 from Coimbatore”. Use “Prepare a payment batch for today” to preview approved invoices. A clerk can preview. An approver must request their own preview and enter a new code to export. Wait for the authenticator to advance after login. The preview expires after five minutes.
5. Test a destination change separately. Request the other simulation alias as supplier. An eight-digit code is delivered to the enrolled address. The admin calls the pre-registered contact and enters both that email code and the contact’s current authenticator code. The email challenge expires in ten minutes or after five failures. Resend replaces it after a one-minute interval. Admin can reject the request. A verified change still blocks approvals and payments for 48 hours. Admin must explicitly release it after the deadline. See [deployment instructions](DEPLOYMENT.md) for separate contact custody.
6. Inspect events as admin. Check isolation as second and outside. Use the header theme toggle to save a local preference.

[Review screenshot](review.png) · [Duplicate evidence](fraud.png) · [Payment confirmation](payment.png) · [Hold decision](hold.png) · [Admin panels](admin.png) · [Mobile light](mobile-light.png) · [Mobile dark](mobile-dark.png)

The hold and admin pictures come from the offline browser run, which uses fixed model replies.

### Add companies, people, suppliers and orders

An operator with the migration identity creates a company and its first finance admin. The command prints the username, password and authenticator seed once.

```sh
python manage.py add_company "Company name" 33 first.admin
```

In Docker, run it as `docker compose --env-file .env.compose run --rm --no-deps -e PGUSER=postgres -e PGPASSWORD=<POSTGRES_PASSWORD from .env.compose> init python manage.py add_company "Company name" 33 first.admin`. The admin then uses **People and suppliers** to enrol everyone else. Each enrolment needs a new authenticator code. Clerks and admins use **Purchase orders and goods receipts**. Deliveries can arrive in parts.

## Architecture

```mermaid
flowchart LR
  R[React browser] -->|POST JSON or multipart + CSRF| D[Django REST views]
    R <-->|WebSocket status| S[ASGI session and RLS checks]
    S --> P
    E[Inbound SMTP] --> M[Registered sender and SPF DKIM DMARC]
    M -->|Authenticated attachments| D
    D --> J[Financial chain and export receipts]
    J --> P
  D -->|opaque session and role| A[Account and session]
  D -->|transaction-local scope| P[(PostgreSQL RLS)]
  D -->|INSTREAM| C[ClamAV]
  D -->|sanitized raster pages| B[Private storage]
  R -->|90 second signed URL| B
  D -->|tool selection and vision| G[Gemini]
  D -->|approver and fresh TOTP| X[Simulated CSV]
```

- React and esbuild provide a small client. Django handles authorization, validation, version checks and database transactions. The browser never holds the AI key. CSS handles responsive layouts without an additional UI framework.
- Account maps one identity to one company and role. Session stores hashes of rotating random credentials. Invoice stores a UUID, tenant, supplier, status, maker and approver IDs, revision and JSON fields. Vendor holds destination state, offline contact secret and seeded order/receipt fixtures. Event is insert-only to the app role, with admin-scoped reads. Counter implements windowed request limits.
- The runtime database role is invoice_app. Bootstrap uses a separate privileged identity. PostgreSQL policies cover Invoice, Vendor and Event reads. The login tables are shared identity infrastructure. Django scopes queries with transaction-local PostgreSQL settings. This protects against omitted ORM filters but cannot contain a compromised application process.
- Copilot uses [Gemini function calls](https://ai.google.dev/gemini-api/docs/function-calling) for read, checks, match, filter and preview. Invoice bytes never go to the tool selector. The extraction call has no tools. Pydantic validates output, then Decimal arithmetic checks values. AI proposes semantic correspondences, while the server enforces unique mappings, receipt quantities and configured tolerance. Payment execution is absent from the tool catalog.
- Files are limited to 5 MB and five PDF pages. The scanner must report clean. PDFium and OpenCV decode and re-encode to JPEG for isolated display. Original active content is discarded. This sacrifices source-file archival fidelity. A 1024-bit DCT hash of the first page's ink finds rescans. Similar pages block only when the number, date or total also agrees, because one supplier's template looks alike every month. The first AI reading is compared as well as the edited form, so retyping a field cannot hide a copy. An equal total alone produces a visible advisory. Invoice-number matches and historical price jumps block approval. A finance admin can dismiss a judgement flag with a reason. The dismissal covers that exact evidence only, and failed arithmetic or a wrong GSTIN can never be dismissed. MATCH_PERCENT defaults to 2 and is bounded from 0 to 20. Historical price jumps use 20%.
- Supplier identity is checked against a registry. The printed GSTIN must equal the registered one, and the printed name must match the registered name or a listed alias.
- Approval needs a successful order match or an admin waiver. Quantities already billed by other approved invoices count against the order and its receipts, and the comparison runs again at approval. This costs an extra step for small purchases in exchange for closing the simplest overbilling route.
- Uploads are held for wording aimed at a machine or for text nobody can see on the page. Common phrases such as “Payment instructions” pass. A finance admin releases or rejects the hold. Admins cannot approve, so a release never completes a payment.
- Request limits count per person, not per session. Authenticator attempts for payment and enrolment have a separate limit of ten in fifteen minutes.
- An approved row, current revision, unchanged destination, fresh TOTP, row locks and a signed preview are required to simulate an export. Paid means the simulation file was created. It does not confirm settlement or schedule a real transfer.

### Level 3 implementation

- ledger/inbound.py uses SMTP envelope metadata and authenticates signed raw mail. Messages need an exact registered sender, one addressed recipient, aligned SPF and DKIM and a DMARC pass. Up to five attachments share the portal scanner, format validation, rasterizer, duplicate fingerprint and storage path. A failed check flags the delivery before attachment processing. Finance can inspect the last 30 results. Invalid attachments produce Rejected. Scanner downtime produces a temporary SMTP error.
- ledger/journal.py uses per-company locks, an HMAC-SHA256 chain and a PostgreSQL trigger that maintains the head. The runtime role has no update or delete privilege on chain entries. Journal verification checks continuity and the stored head, including deletion of the tail.
- ledger/operations.py binds each payment key to a signed five-minute preview, user and tenant. PostgreSQL locks and a unique receipt prevent duplicate exports. A competing batch sees the paid row and fails. An identical retry of a successful keyed request receives the recorded CSV during preview validity. Old clients without an explicit key retain replay rejection.
- ledger/live.py checks origin and session, then compares RLS-filtered snapshots approximately once per second. Only ready and changed signals cross the WebSocket. React fetches data through the authorized API. The server rejects user-supplied subscription targets and stops updates when a session expires or is revoked. Manual refresh still works offline from WebSockets.

## Development and tests

Use a virtual environment with requirements-dev.txt, npm ci and npm run build. Run commands below with the environment activated. Python verification creates a disposable test database using the bootstrap identity. Run only on a development cluster.

```sh
python verify.py
python security_checks.py
python validate_compose.py
python verify_https.py
python run_browser.py --offline
python layout_test.py
python run_browser.py --level3
python -m pip check
```

The following commands require external access. The browser and evaluation commands can consume model quota.

```sh
python run_browser.py
python evaluate.py 30
python evaluate.py attacks
python evaluate.py matching
python evaluate.py photos path/to/labelled-folder
npm audit
python -m pip_audit --local
```

The browser and layout scripts require the provisioned local Windows services and Edge. layout_test.py uses the first local supplier and refreshes the mobile screenshots. evaluate.py resumes from diverse.csv and uses one live extraction per new case. Preserve the existing CSV before starting a new measurement. GitHub Actions configures the database suite and a passive baseline. Live model tests stay local to avoid exposing secrets to pull requests.

For the provisioned local ZAP installation, run this passive localhost plan with the app on port 8000. Check passive-results.json. This covers six requests without an authenticated session.

```powershell
.venv\Lib\site-packages\jdk4py\java-runtime\bin\java.exe -jar .services\zap\ZAP_2.17.1\zap-2.17.1.jar -cmd -silent -dir "$PWD\.services\zaplevel3" -autorun "$PWD\zap.yaml"
```

## Deployment preparation

Start with [DEPLOYMENT.md](DEPLOYMENT.md) for the private encrypted volume, TLS preview service, SMTP, migration and release gates. An S3 adapter remains available separately.

Use Dockerfile as a build template. Keep the local Compose stack private. Replace the placeholders in nginx.conf with a dedicated HTTPS host and certificate paths. Terminate TLS at a trusted proxy, restrict web access to that proxy and allow only the internal scanner and database network. Set TRUST_PROXY=1 only when the proxy overwrites forwarded headers. Omit LOCAL. Set HOSTS, SECRET_KEY, PGHOST, PGPORT, PGDATABASE, PGPASSWORD, PGSSLMODE=verify-full, PGSSLROOTCERT and CLAM_HOST. Use a restricted database role, separate migration identity and a secret manager. The current bootstrap assumes a postgres administrator and a dedicated cluster. Adapt grants with the database operator for managed hosting.

For the optional S3 alternative, omit MEDIA_VOLUME and configure a private S3 bucket with public access blocked, a scoped workload identity, AWS_DEFAULT_REGION, BUCKET and MEDIA_ORIGIN matching the signed object URL host. S3_ENDPOINT is optional for compatible private storage. Configure lifecycle deletion and suppress signed query strings in logs. Set GEMINI_API_KEY and optionally GEMINI_MODEL. Keep local enrollment files, PostgreSQL data and secrets outside images. Run migrations and python manage.py check --deploy in staging, test TLS, denial cases, signed URLs and scanner readiness, then run the security suite against the intended deployment before sharing a URL.

## Remaining work

No public deployment, reviewer invitation or video recording exists. [Hosted CI](https://github.com/rohit-07-07/SECURE-AI-INVOICE/actions/runs/51814258231) passed for commit b5c0865, including Docker startup, the full test suite, ClamAV and an unauthenticated ZAP baseline. A real TLS proxy, external SMTP, remote PostgreSQL and S3 have not been exercised. Run the three new live evaluations, which need a Gemini key. Move TOTP seeds to protected key storage, isolate document parsing in resource-limited workers, provision independent contact custody, import orders from a live ERP, add password reset and account suspension, set supplier mail addresses in the browser instead of SUPPLIER_EMAILS, improve tax-rate handling and benchmark independently sourced scans and photographs. Before internet exposure, validate real mail routing and DNS, anchor financial heads outside PostgreSQL, and load-test the per-connection snapshot queries.
