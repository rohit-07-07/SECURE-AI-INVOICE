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

const icons = {
  Hold: "M12 2l8 3v6q0 7-8 11-8-4-8-11V5z M12 8v4m0 4h.01",
  Review: "M15 15l6 6 M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0",
  Pending: "M12 7v5l3 2 M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0",
  Approved: "M8 12l3 3 6-7 M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0",
  Paid: "M3 5h18v14H3z M3 10h18 M7 15h3",
  upload: "M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5",
  spark: "M10 4Q10 13 2 13Q10 13 10 22Q10 13 18 13Q10 13 10 4ZM19 2v6m-3-3h6",
  refresh: "M20 10a8 8 0 1 0-1 7 M20 4v6h-6",
  exit: "M10 3H4v18h6 M9 12h12m-5-5 5 5-5 5",
  mail: "M2 5h20v14H2z M2 6l10 7 10-7",
  shield: "M12 2l8 3v6q0 7-8 11-8-4-8-11V5z M12 8v4m0 4h.01",
  register: "M3 4h18v16H3z M3 10h18 M9 10v10",
};

function Icon({ name }) {
  return (
    <svg
      className="icon"
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={icons[name]} />
    </svg>
  );
}

function InvoiceArt() {
  return (
    <div className="art" aria-hidden="true">
      <svg viewBox="0 0 360 400" fill="none">
        <g stroke="#7adacf" opacity=".32">
          <circle cx="180" cy="200" r="168" />
          <circle cx="180" cy="200" r="140" strokeDasharray="4 7" />
        </g>
        <rect
          x="91"
          y="78"
          width="180"
          height="242"
          rx="16"
          fill="#52dbd0"
          opacity=".34"
          transform="rotate(-13 180 200)"
        />
        <rect
          x="96"
          y="80"
          width="180"
          height="242"
          rx="16"
          fill="#77c7ff"
          opacity=".45"
          transform="rotate(10 180 200)"
        />
        <rect x="90" y="76" width="180" height="244" rx="16" fill="#f4fbff" />
        <path
          d="M113 104h38l-7 10h-31zm0 16h26l-7 10h-19zm0 16h12l-12 13z"
          fill="#096b73"
        />
        <path
          d="M202 110h43m-27 15h27M115 170h130m-130 25h68m43 0h19m-130 22h50m61 0h19m-130 22h58m53 0h19m-130 24h130"
          stroke="#bed3e2"
          strokeWidth="7"
          strokeLinecap="round"
        />
        <circle
          cx="253"
          cy="286"
          r="40"
          fill="#0c897a"
          stroke="#e1fffa"
          strokeWidth="5"
        />
        <path
          d="M236 286l12 12 22-25"
          stroke="white"
          strokeWidth="7"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d={icons.spark}
          transform="translate(265 42) scale(2)"
          stroke="#95fff1"
          strokeWidth="1.6"
        />
      </svg>
    </div>
  );
}

// A finance admin's decision always carries a written reason.
function Decide({ label, reference, body, run, reload }) {
  return (
    <form
      className="decide"
      onSubmit={(e) => {
        e.preventDefault();
        const reason = e.target.reason.value;
        run(async () => {
          await api("resolve", { ...reference, ...body, reason });
          await reload();
        });
      }}
    >
      <input
        name="reason"
        required
        minLength="5"
        maxLength="300"
        placeholder="Reason"
        aria-label={"Reason to " + label.toLowerCase()}
      />
      <button>{label}</button>
    </form>
  );
}

function Orders({ vendors, run, reload }) {
  const [lines, setLines] = useState(1);
  const all = vendors.flatMap((v) =>
    Object.entries(v.orders).map(([number, items]) => ({ v, number, items })),
  );
  return (
    <details className="panel">
      <summary>
        <Icon name="register" /> Purchase orders and goods receipts
      </summary>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const form = e.target;
          const f = new FormData(form);
          const values = (key) => f.getAll(key);
          run(async () => {
            await api("order", {
              supplier: f.get("supplier"),
              order: f.get("order"),
              lines: values("description").map((description, i) => ({
                description,
                ordered: values("ordered")[i],
                price: values("price")[i],
              })),
            });
            form.reset();
            setLines(1);
            await reload();
          });
        }}
      >
        <h3>New purchase order</h3>
        <div className="fields">
          <label>
            Supplier
            <select name="supplier">
              {vendors.map((v) => (
                <option key={v.supplier}>{v.supplier}</option>
              ))}
            </select>
          </label>
          <label>
            Order number
            <input name="order" required maxLength="60" />
          </label>
        </div>
        {Array.from({ length: lines }, (_, i) => (
          <div className="fields" key={i}>
            <label>
              Product {i + 1}
              <input name="description" required />
            </label>
            <label>
              Quantity
              <input name="ordered" inputMode="decimal" required />
            </label>
            <label>
              Unit price
              <input name="price" inputMode="decimal" required />
            </label>
          </div>
        ))}
        <div className="actions">
          <button type="button" onClick={() => setLines(lines + 1)}>
            Add line
          </button>
          <button>Create order</button>
        </div>
      </form>
      {all.map(({ v, number, items }) => (
        <form
          key={v.supplier + number}
          onSubmit={(e) => {
            e.preventDefault();
            const form = e.target;
            const f = new FormData(form);
            run(async () => {
              await api("receipt", {
                supplier: v.supplier,
                order: number,
                receipt: f.get("receipt"),
                quantities: f.getAll("quantity").map((x) => x || "0"),
              });
              form.reset();
              await reload();
            });
          }}
        >
          <h3>
            {v.supplier} · {number}
          </h3>
          {items.map((item, i) => (
            <label key={i}>
              {item.description} · ₹{item.price} · received {item.received} of{" "}
              {item.ordered} {item.receipt && "(" + item.receipt + ")"}
              {Number(item.received) < Number(item.ordered) ? (
                <input
                  name="quantity"
                  inputMode="decimal"
                  placeholder="Quantity received now"
                />
              ) : (
                <input type="hidden" name="quantity" value="0" />
              )}
            </label>
          ))}
          {items.some((x) => Number(x.received) < Number(x.ordered)) && (
            <div className="decide">
              <input
                name="receipt"
                required
                placeholder="Goods receipt number"
                aria-label={"Goods receipt number for " + number}
              />
              <button>Record receipt</button>
            </div>
          )}
        </form>
      ))}
    </details>
  );
}

function Company({ people, vendors, run, reload }) {
  const [kind, setKind] = useState("user");
  const [role, setRole] = useState("clerk");
  const [issued, setIssued] = useState(null);
  const supplierList = (
    <label>
      Supplier
      <select name="supplier">
        {vendors.map((v) => (
          <option key={v.supplier}>{v.supplier}</option>
        ))}
      </select>
    </label>
  );
  return (
    <details className="panel">
      <summary>
        <Icon name="shield" /> People and suppliers
      </summary>
      {people.map((x) => (
        <p key={x.name}>
          {x.name} · {x.role} {x.supplier && "· " + x.supplier}
        </p>
      ))}
      {vendors.map((v) => (
        <p key={v.supplier}>
          {v.supplier} · {v.city} · GSTIN {v.gstin || "not registered"}
          {v.aliases.length > 0 && " · also " + v.aliases.join(", ")}
        </p>
      ))}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const form = e.target;
          const body = Object.fromEntries(new FormData(form));
          run(async () => {
            setIssued(null);
            setIssued(await api("enrol", body));
            form.reset();
            setKind("user");
            setRole("clerk");
            await reload();
          });
        }}
      >
        <label>
          Action
          <select
            name="kind"
            value={kind}
            onChange={(e) => setKind(e.target.value)}
          >
            <option value="user">Add a user</option>
            <option value="supplier">Add a supplier</option>
            <option value="registration">Update supplier registration</option>
          </select>
        </label>
        <div className="fields">
          {kind !== "registration" && (
            <label>
              {kind === "user" ? "Username" : "Registered name"}
              <input name="name" required autoComplete="off" />
            </label>
          )}
          {kind === "user" && (
            <label>
              Role
              <select
                name="role"
                value={role}
                onChange={(e) => setRole(e.target.value)}
              >
                <option value="supplier">Supplier</option>
                <option value="clerk">Accounts clerk</option>
                <option value="approver">Approver</option>
                <option value="admin">Finance admin</option>
              </select>
            </label>
          )}
          {(kind === "registration" ||
            (kind === "user" && role === "supplier")) &&
            supplierList}
          {kind === "supplier" && (
            <>
              <label>
                City
                <input name="city" required />
              </label>
              <label>
                Independent contact email
                <input name="contact" type="email" required />
              </label>
            </>
          )}
          {kind !== "user" && (
            <>
              <label>
                GSTIN
                <input name="gstin" required maxLength="15" />
              </label>
              <label>
                Other printed names, comma separated
                <input name="aliases" />
              </label>
            </>
          )}
          <label>
            New authenticator code
            <input name="otp" required autoComplete="one-time-code" />
          </label>
        </div>
        <button>Save</button>
      </form>
      {issued && (
        <div className="notice" role="status">
          <p>
            {issued.name} saved.{" "}
            {Object.keys(issued.once).length > 0 &&
              "Copy these now. They are not shown again."}
          </p>
          {Object.entries(issued.once).map(([k, v]) => (
            <p key={k}>
              {k.replace("_", " ")}: <code>{v}</code>
            </p>
          ))}
        </div>
      )}
    </details>
  );
}

function Review({ row, role, run, reload, handle, note }) {
  const [urls, setUrls] = useState([]);
  const [bill, setBill] = useState(row.data.bill);
  const [answer, setAnswer] = useState(note);
  const editable =
    ["supplier", "clerk"].includes(role) &&
    ["Uploaded", "Pending", "Review"].includes(row.status);
  const [order, setOrder] = useState(row.data.match?.order || "");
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
      <h2 data-status={row.status}>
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
          <h3>
            <Icon name="spark" /> Finance copilot
          </h3>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const message = e.target.message.value;
              run(async () => {
                const reply = await api("copilot", { ...ref, message, order });
                setAnswer(reply.answer);
                handle(reply, true);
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
            <div key={issue}>
              <p className="alert">{issue}</p>
              {role === "admin" &&
                ["Review", "Pending"].includes(row.status) &&
                row.data.flags?.includes(issue) && (
                  <Decide
                    label="Dismiss flag"
                    reference={ref}
                    body={{ decision: "dismiss", issue }}
                    {...{ run, reload }}
                  />
                )}
            </div>
          ))}
          {[...(row.data.released || []), ...(row.data.cleared || [])].map(
            (x) => (
              <p key={x.at}>
                {x.issue ? "Dismissed: " + x.issue : "Released from hold"} ·{" "}
                {x.by} · {x.reason}
              </p>
            ),
          )}
          {row.data.po_waiver && (
            <p>
              Purchase order waived · {row.data.po_waiver.by} ·{" "}
              {row.data.po_waiver.reason}
            </p>
          )}
          {role === "admin" && !["Paid", "Rejected"].includes(row.status) && (
            <section>
              <h3>
                <Icon name="shield" /> Finance admin decision
              </h3>
              {row.status === "Hold" && (
                <Decide
                  label="Release hold"
                  reference={ref}
                  body={{ decision: "release" }}
                  {...{ run, reload }}
                />
              )}
              {bill &&
                ["Review", "Pending"].includes(row.status) &&
                !row.data.po_waiver &&
                (!row.data.match || row.data.match.issues.length > 0) && (
                  <Decide
                    label="Waive purchase order"
                    reference={ref}
                    body={{ decision: "waive" }}
                    {...{ run, reload }}
                  />
                )}
              <Decide
                label="Reject invoice"
                reference={ref}
                body={{ decision: "reject" }}
                {...{ run, reload }}
              />
            </section>
          )}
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
                    placeholder="Leave empty to find it"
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
              <Icon name="Approved" /> Approve invoice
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
  const [note, setNote] = useState("");
  function handle(reply, open) {
    setNote(reply.answer || "");
    if (reply.id && !open) select(reply.id);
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
    setNote("");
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
    <main className={workspace ? "workspace" : "portal"} aria-busy={busy}>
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
              <Icon name="exit" /> Sign out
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
          <InvoiceArt />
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
            <summary>
              <Icon name="mail" /> Invoice email · {workspace.inbox}
            </summary>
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
            {["Hold", "Review", "Pending", "Approved", "Paid"].map((status) => (
              <div key={status} data-status={status}>
                <Icon name={status} />
                <small>{status}</small>
                <b>
                  {workspace.invoices.filter((r) => r.status === status).length}
                </b>
              </div>
            ))}
          </div>
          <p className="notice">
            <Icon name="shield" /> Demo workspace · Use synthetic invoices only.
            Never include real payment details.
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
                <button disabled={busy}>
                  <Icon name="upload" /> Upload invoice
                </button>
              </form>
              <small>PDF, JPG or PNG · 5 MB maximum</small>
            </section>
          )}
          <section>
            <h3>
              <Icon name="spark" /> Finance copilot
            </h3>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const message = e.target.message.value;
                run(async () => {
                  const reply = await api("copilot", { message });
                  if (reply.id) await reload();
                  handle(reply);
                });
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
            {note && !row && <p role="status">{note}</p>}
            {ids && (
              <button onClick={() => setIds(null)}>
                Clear filter ({ids.length})
              </button>
            )}
          </section>
          {batch && (
            <section>
              <h2>
                <Icon name="Paid" /> Simulated payment · {batch.day}
              </h2>
              {batch.skipped.map((x) => (
                <p className="alert" key={x}>
                  {x}
                </p>
              ))}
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
              <h2>
                <Icon name="register" /> Invoice register
              </h2>
              <small role="status" data-live={live}>
                {live ? "Live updates" : "Connecting…"}
              </small>
              <button onClick={() => run(reload)}>
                <Icon name="refresh" /> Refresh
              </button>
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
                  data-selected={selected === x.id}
                  key={x.id}
                  onClick={() => {
                    setNote("");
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
              {...{ row, role: workspace.role, run, reload, handle, note }}
            />
          )}
          {["clerk", "admin"].includes(workspace.role) && (
            <Orders vendors={workspace.vendors} {...{ run, reload }} />
          )}
          {workspace.role === "admin" && (
            <Company
              people={workspace.people}
              vendors={workspace.vendors}
              {...{ run, reload }}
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
