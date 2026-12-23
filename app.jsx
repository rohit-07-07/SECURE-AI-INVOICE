import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import "./app.css";

const csrf = document.querySelector('meta[name="csrf"]');
async function api(action, data = {}, retry = true) {
  const form = data instanceof FormData;
  const res = await fetch("/api/" + action, {
    method: "POST",
    headers: {
      "X-CSRFToken": csrf.content,
      ...(form ? {} : { "Content-Type": "application/json" }),
    },
    body: form ? data : JSON.stringify(data),
  });
  if (res.headers.has("X-CSRFToken"))
    csrf.content = res.headers.get("X-CSRFToken");
  if (res.status === 401 && retry && action !== "login") {
    await api("refresh", {}, false);
    return api(action, data, false);
  }
  const body = await res.json().catch(() => ({}));
  if (!res.ok)
    throw Error(body.error || "Request failed. Reload and try again.");
  return body;
}

function Review({ row, role, run, reload, handle }) {
  const [urls, setUrls] = useState([]);
  const [bill, setBill] = useState(row.data.bill);
  const [answer, setAnswer] = useState("");
  const editable =
    ["supplier", "clerk"].includes(role) &&
    ["Uploaded", "Pending", "Review"].includes(row.status);
  const [order, setOrder] = useState(row.data.match?.order || "PO-101");
  const [due, setDue] = useState(row.data.due || "");
  const ref = { id: row.id, version: row.version };
  const preview = () =>
    run(async () => setUrls((await api("preview", ref)).urls));
  useEffect(() => {
    preview();
  }, []);
  function field(key, i) {
    const name = i == null ? key : "lines." + i + "." + key;
    const score = row.data.confidence?.[name] || 0;
    return (
      <label key={name} className={score < 0.85 ? "low" : ""}>
        {key} · {Math.round(score * 100)}%
        <input
          required
          disabled={!editable}
          value={(i == null ? bill : bill.lines[i])[key]}
          onChange={(e) => {
            const next = structuredClone(bill);
            const obj = i == null ? next : next.lines[i];
            obj[key] = e.target.value;
            setBill(next);
          }}
        />
      </label>
    );
  }
  return (
    <section>
      <h2>
        {row.supplier} / {row.status}
      </h2>
      <div className="split">
        <div>
          <button onClick={preview}>Refresh preview</button>
          {urls.map((src, i) => (
            <img key={src} src={src} alt={"Invoice page " + (i + 1)} />
          ))}
        </div>
        <div>
          <h3>Finance copilot</h3>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const message = e.target.message.value;
              run(async () => {
                const reply = await api("copilot", { ...ref, message, order });
                setAnswer(reply.answer);
                handle(reply);
                await reload();
              });
            }}
          >
            <input
              name="message"
              required
              placeholder="Read this invoice"
              aria-label="Copilot request"
            />
            <button>Ask copilot</button>
          </form>
          <p>{answer}</p>
          {row.data.payment && (
            <p>
              Payment simulated · {row.data.payment.day} ·{" "}
              {row.data.payment.destination}
            </p>
          )}
          {row.data.advisories?.map((note) => (
            <p key={note}>{note}</p>
          ))}
          {row.issues.map((issue) => (
            <p className="alert" key={issue}>
              {issue}
            </p>
          ))}
          {bill && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                run(async () => {
                  await api("save", { ...ref, bill, due });
                  await reload();
                });
              }}
            >
              <h3>Review fields</h3>
              <label>
                Due date
                <input
                  type="date"
                  value={due}
                  disabled={!editable}
                  onChange={(e) => setDue(e.target.value)}
                />
              </label>
              <p>Amber fields have less than 85% confidence.</p>
              <div className="fields">
                {Object.keys(bill)
                  .filter((k) => k !== "lines")
                  .map((k) => field(k))}
              </div>
              {bill.lines.map((line, i) => (
                <fieldset key={i}>
                  <legend>Item {i + 1}</legend>
                  <div className="fields">
                    {Object.keys(line).map((k) => field(k, i))}
                  </div>
                </fieldset>
              ))}
              {editable && <button>Validate and submit</button>}
            </form>
          )}
          {["clerk", "approver"].includes(role) &&
            bill &&
            ["Review", "Pending"].includes(row.status) && (
              <section>
                <label>
                  Purchase order
                  <input
                    value={order}
                    onChange={(e) => setOrder(e.target.value)}
                  />
                </label>
                <button
                  onClick={() =>
                    run(async () => {
                      await api("match", { ...ref, order });
                      await reload();
                    })
                  }
                >
                  Match order
                </button>
                {row.data.match && (
                  <p>
                    {row.data.match.order} ·{" "}
                    {row.data.match.issues.length ? "Mismatch" : "Matched"}{" "}
                    within {row.data.match.percent}%
                  </p>
                )}
              </section>
            )}
          {role === "approver" && row.status === "Pending" && (
            <button
              onClick={() =>
                run(async () => {
                  await api("approve", ref);
                  await reload();
                })
              }
            >
              Approve invoice
            </button>
          )}
        </div>
      </div>
    </section>
  );
}

function App() {
  const [dark, setDark] = useState(
    () => localStorage.getItem("folio-theme") === "dark",
  );
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("folio-theme", dark ? "dark" : "light");
  }, [dark]);
  const [workspace, setWorkspace] = useState(null),
    [selected, select] = useState(null);
  const [ids, setIds] = useState(null),
    [batch, setBatch] = useState(null);
  function handle(reply) {
    if (reply.ids) {
      setIds(reply.ids);
      select(null);
    }
    if (reply.token) {
      setBatch(reply);
      select(null);
    }
  }
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [events, setEvents] = useState([]);
  async function run(fn) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function reload() {
    setWorkspace(await api("list"));
  }
  useEffect(() => {
    reload().catch(() => {});
  }, []);
  const [live, setLive] = useState(false);
  const [proof, setProof] = useState(null);
  useEffect(() => {
    setProof(null);
    setEvents([]);
    setIds(null);
    setBatch(null);
    select(null);
    if (!workspace?.user) return;
    let stopped = false,
      socket,
      timer;
    const connect = () => {
      if (stopped) return;
      socket = new WebSocket(
        (location.protocol === "https:" ? "wss://" : "ws://") +
          location.host +
          "/ws/status",
      );
      socket.onmessage = (event) => {
        if (stopped) return;
        setLive(true);

        if (["changed", "ready"].includes(event.data))
          reload().catch(() => setLive(false));
      };
      socket.onclose = (event) => {
        if (stopped) return;
        setLive(false);
        if (event.code === 4401) reload().catch(() => setWorkspace(null));
        timer = setTimeout(connect, 3500);
      };
    };
    connect();
    return () => {
      stopped = true;
      clearTimeout(timer);
      socket?.close();
    };
  }, [workspace?.user]);
  const row = workspace?.invoices.find((x) => x.id === selected);
  return (
    <main aria-busy={busy}>
      <header>
        <strong>
          <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
            <rect width="32" height="32" rx="9" fill="currentColor" />
            <path
              d="M9 8h16l-4 5H9zm0 8h12l-4 5H9zm0 8h5l-5 4z"
              fill="var(--surface)"
            />
          </svg>{" "}
          Folio
        </strong>
        <span>Invoice workspace</span>
        <button
          className="theme"
          aria-pressed={dark}
          onClick={() => setDark(!dark)}
        >
          {dark ? "☀ Light" : "☾ Dark"}
        </button>
        {workspace && (
          <>
            <span>
              {workspace.company} · {workspace.user}
            </span>
            <button
              onClick={() =>
                run(async () => {
                  await api("logout");
                  location.reload();
                })
              }
            >
              Sign out
            </button>
          </>
        )}
      </header>
      {busy && <progress />}
      {error && (
        <p role="alert" className="alert">
          {error}
        </p>
      )}
      {!workspace ? (
        <section className="login">
          <small>FINANCE PORTAL</small>
          <h1>Sign in</h1>
          <p>Access your company’s invoice workspace.</p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const fields = Object.fromEntries(new FormData(e.target));
              run(async () => {
                await api("login", fields);
                await reload();
              });
            }}
          >
            <label>
              Username
              <input name="name" autoComplete="username" required />
            </label>
            <label>
              Password
              <input
                type="password"
                name="password"
                autoComplete="current-password"
                required
              />
            </label>
            <label>
              Authenticator code for approvers and admins
              <input
                name="otp"
                inputMode="numeric"
                autoComplete="one-time-code"
              />
            </label>
            <button disabled={busy}>Continue →</button>
          </form>
        </section>
      ) : (
        <>
          <h1>Invoices</h1>
          <details className="mail">
            <summary>Invoice email · {workspace.inbox}</summary>
            <p>
              Send PDF, JPG or PNG attachments from{" "}
              {workspace.sender || "a registered supplier address"}. The sender
              must pass SPF, DKIM and DMARC.
            </p>
            {workspace.deliveries.map((mail, i) => (
              <p key={i} className={mail.status === "Accepted" ? "" : "alert"}>
                {mail.received} · {mail.supplier} · {mail.status} ·{" "}
                {Object.entries(mail.checks)
                  .map(
                    ([k, v]) => k.toUpperCase() + " " + (v ? "pass" : "fail"),
                  )
                  .join(" / ")}
              </p>
            ))}
          </details>
          <div className="metrics">
            {["Review", "Pending", "Approved", "Paid"].map((status) => (
              <div key={status}>
                <small>{status}</small>
                <b>
                  {workspace.invoices.filter((r) => r.status === status).length}
                </b>
              </div>
            ))}
          </div>
          <p>
            Demo workspace · Use synthetic invoices only. Never include real
            payment details.
          </p>
          {["clerk", "supplier"].includes(workspace.role) && (
            <section>
              <form
                className="upload"
                onSubmit={(e) => {
                  e.preventDefault();
                  const data = new FormData(e.target);
                  run(async () => {
                    const res = await api("upload", data);
                    await reload();
                    select(res.id);
                  });
                }}
              >
                {workspace.role === "clerk" && (
                  <select name="supplier" aria-label="Supplier">
                    {workspace.suppliers.map((s) => (
                      <option key={s}>{s}</option>
                    ))}
                  </select>
                )}
                <input
                  type="file"
                  aria-label="Invoice"
                  name="file"
                  required
                  accept=".pdf,.png,.jpg,.jpeg"
                />
                <button disabled={busy}>Upload invoice</button>
              </form>
              <small>PDF, JPG or PNG · 5 MB maximum</small>
            </section>
          )}
          <section>
            <h3>Finance copilot</h3>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const message = e.target.message.value;
                run(async () => handle(await api("copilot", { message })));
              }}
            >
              <input
                name="message"
                aria-label="Workspace request"
                placeholder="Show unpaid invoices over ₹50,000 or prepare a payment batch for Friday"
                required
              />
              <button>Run request</button>
            </form>
            {ids && (
              <button onClick={() => setIds(null)}>
                Clear filter ({ids.length})
              </button>
            )}
          </section>
          {batch && (
            <section>
              <h2>Simulated payment · {batch.day}</h2>
              {batch.items.map(([id, , name, dest, total]) => (
                <p key={id}>
                  {name} · {dest} · ₹{total} · {id}
                </p>
              ))}
              {workspace.role === "approver" ? (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const otp = e.target.otp.value;
                    run(async () => {
                      const result = await api("pay", {
                        token: batch.token,
                        idempotency_key: batch.idempotency_key,
                        otp,
                      });
                      const a = document.createElement("a");
                      a.href = URL.createObjectURL(
                        new Blob([result.csv], { type: "text/csv" }),
                      );
                      a.download = "simulation.csv";
                      a.click();
                      setBatch(null);
                      await reload();
                    });
                  }}
                >
                  <label>
                    New authenticator code (wait for the next code after login)
                    <input name="otp" required />
                  </label>
                  <button>Confirm simulated payment and export CSV</button>
                </form>
              ) : (
                <p>
                  An approver must prepare and confirm this batch separately.
                </p>
              )}
              <button onClick={() => setBatch(null)}>Cancel</button>
            </section>
          )}
          <section>
            <div className="bar">
              <h2>Invoice register</h2>
              <small role="status">
                {live ? "Live updates" : "Connecting…"}
              </small>
              <button onClick={() => run(reload)}>Refresh</button>
            </div>
            <div className="columns">
              <span>Supplier</span>
              <span>Invoice</span>
              <span>Value</span>
              <span>Status</span>
            </div>
            {ids?.length === 0 && <p>No invoices match these filters.</p>}
            {!workspace.invoices.length && <p>No invoices yet.</p>}
            {workspace.invoices
              .filter((x) => !ids || ids.includes(x.id))
              .map((x) => (
                <button
                  className="row"
                  key={x.id}
                  onClick={() => {
                    select(x.id);
                    setTimeout(
                      () =>
                        document
                          .querySelector(".split")
                          ?.parentElement.scrollIntoView(),
                      80,
                    );
                  }}
                >
                  <b>{x.supplier}</b>
                  <span>{x.data.bill?.number || x.id.slice(0, 8)}</span>
                  <span>{x.data.bill ? "₹" + x.data.bill.total : "—"}</span>
                  <span>
                    <em data-status={x.status}>{x.status}</em>{" "}
                    {x.approvals.length > 0 &&
                      x.approvals.length + " approvals"}
                  </span>
                </button>
              ))}
          </section>
          {row && (
            <Review
              key={row.id + row.version}
              {...{ row, role: workspace.role, run, reload, handle }}
            />
          )}
          {workspace.vendors.map((v) => (
            <section key={v.supplier}>
              <b>
                {v.supplier} · {v.destination}
              </b>
              {v.pending && (
                <p className="alert">
                  Payments blocked · {v.pending} ·{" "}
                  {v.verified
                    ? "Verified " + v.verified + " · 48-hour cooling period"
                    : "Awaiting independent callback"}
                </p>
              )}
              {workspace.role === "supplier" && !v.pending && (
                <button
                  onClick={() =>
                    run(async () => {
                      await api("bank", {
                        operation: "request",
                        supplier: v.supplier,
                        destination:
                          v.destination === "SIM-PRIMARY"
                            ? "SIM-RESERVE"
                            : "SIM-PRIMARY",
                      });
                      await reload();
                    })
                  }
                >
                  Request simulated destination change
                </button>
              )}
              {workspace.role === "admin" && v.pending && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const otp = e.target.otp?.value;
                    const challenge = e.target.challenge?.value;
                    run(async () => {
                      await api("bank", {
                        supplier: v.supplier,
                        operation: v.verified ? "release" : "verify",
                        challenge,
                        otp,
                      });
                      await reload();
                    });
                  }}
                >
                  {!v.verified && (
                    <label>
                      Email code from independent contact
                      <input name="challenge" autoComplete="off" required />
                      Contact authenticator code
                      <input name="otp" required />
                    </label>
                  )}
                  <button>
                    {v.verified ? "Release after 48 hours" : "Verify contact"}
                  </button>
                  {(!v.verified ? ["resend", "cancel"] : ["cancel"]).map(
                    (operation) => (
                      <button
                        type="button"
                        key={operation}
                        onClick={() =>
                          run(async () => {
                            await api("bank", {
                              supplier: v.supplier,
                              operation,
                            });
                            await reload();
                          })
                        }
                      >
                        {operation === "cancel"
                          ? "Reject change"
                          : "Resend email code"}
                      </button>
                    ),
                  )}
                </form>
              )}
            </section>
          ))}
          {workspace.role === "admin" && (
            <section>
              <button
                onClick={() =>
                  run(async () => setEvents((await api("audit")).events))
                }
              >
                View audit history
              </button>
              <button
                onClick={() =>
                  run(async () => setProof(await api("integrity")))
                }
              >
                Verify integrity
              </button>
              {proof && (
                <div aria-live="polite">
                  <p className={proof.valid ? "" : "alert"}>
                    {proof.valid
                      ? "Ledger verified · " + proof.checked + " entries"
                      : "Integrity failure at entry " + proof.first_error}
                  </p>
                  {proof.entries.map((x) => (
                    <details key={x.position}>
                      <summary>
                        #{x.position} · {x.event?.action} · {x.event?.actor}
                      </summary>
                      <p>
                        {x.event?.at} · {x.event?.target}
                      </p>
                      <code>{JSON.stringify(x.event?.details)}</code>
                      <p>{x.signature}</p>
                    </details>
                  ))}
                </div>
              )}
              {events.map((e) => (
                <p key={e.id}>
                  {e.at} · {e.actor} · {e.action} · {e.target} · {e.result}
                </p>
              ))}
            </section>
          )}
        </>
      )}
    </main>
  );
}
createRoot(document.querySelector("#root")).render(<App />);
