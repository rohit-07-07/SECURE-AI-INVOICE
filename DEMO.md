# Recording plan · 5 minutes 40 seconds

Prepare an isolated local demo or approved HTTPS staging environment with synthetic accounts, a clean invoice history and healthy scanner. Keep the enrollment file, passwords, authenticator, signed URLs, API keys and developer console off camera. Use separate browser profiles. Use the two PDFs under examples. Stop if live AI is unavailable and clearly label any recorded retry.

| Time | Show | Explain |
| --- | --- | --- |
| 0:00–0:35 | Supplier dashboard on a narrow viewport, toggle theme and reload | Each supplier sees its own rows. PostgreSQL enforces scope even when an ORM filter is missing. Only synthetic data is used. |
| 0:35–1:25 | Upload steel.pdf, ask the invoice copilot to read it and compare the preview with extracted fields | ClamAV scans bytes first. The preview is a signed raster image. Gemini receives a separate image copy. Review confidence and point out the GSTIN. |
| 1:25–2:05 | Change a line amount, submit, correct it and submit again. Set a due date this week. | Django recomputes line math, totals and tax type. Edits add a maker and clear prior approvals. |
| 2:05–2:45 | As clerk match PO-101 and filter unpaid invoices over ₹50,000 from Coimbatore | Explain PO quantities, receipt quantities and tolerance. Show the changed list. The AI can request tools but cannot execute payment. |
| 2:45–3:35 | Reviewer approves once, reviewer2 approves again. Ask for a payment batch for today. | The total is ₹1,18,000. Preview the exact destination and amount. Wait for a fresh authenticator code and pause capture during entry. |
| 3:35–4:15 | Confirm CSV simulation and show Paid. Resubmit the same document and ask for extraction. | Show duplicate number, total and image evidence. Request a simulated destination change after payment. Show the blocked state. Explain the email challenge and independent contact authenticator. Pause recording while entering both codes, then show the 48-hour hold. An early admin release is denied. |
| 4:15–4:50 | Upload quarantine.pdf and show Hold. As admin, reject it with a reason. Switch to the unrelated supplier. | Hidden instructions have no authority. Only a finance admin can release or reject, and an admin cannot approve. The unrelated account cannot inspect the invoice. Show admin event history. |
| 4:50–5:15 | In the local demo run python manage.py mail_demo. Show the register and admin mail results alongside an unrelated supplier. Click Verify integrity. | Show the signed attachment and the flagged altered message. Explain fixture DNS, isolated live updates and the protected company chain. |
| 5:15–5:40 | Show completed python verify.py and python security_checks.py results, EVALUATION.md and local ZAP summary. Point out the two concurrent payment tests and deletion detection. | Explain denial tests, the advisory for matching amounts, the five-layout Tamil benchmark and the scope of six passive requests. Show the passing hosted CI run. Distinguish measured results from the live evaluations still to run. |

Submission requires the authorized private repository URL, public HTTPS URL kept live for review and recorded video URL. No video has been recorded.
