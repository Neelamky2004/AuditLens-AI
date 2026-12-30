import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const paths = {
  home: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  file: "M5 2h9l5 5v15H5z M14 2v6h5 M9 12h6 M9 16h5",
  compare: "M3 7h17l-4-4 M21 17H4l4 4",
  ask: "M16 16l5 5 M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0",
  up: "M12 16V3m-5 5 5-5 5 5M4 15v6h16v-6",
  send: "M5 12h14m-6-6 6 6-6 6",
  book: "M3 4h6l3 2 3-2h6v16h-6l-3 2-3-2H3z M12 6v16",
  x: "M6 6l12 12M6 18 18 6",
  lock: "M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
  risk: "M12 3 2 20h20L12 3zm0 6v5m0 2v1",
  trend: "M3 18 10 11l4 4 7-9m-7 0h7v7",
  lens: "M3 10V4h6m6 0h6v6M3 14v6h6m6 0h6v-6 M7 12l3 3 7-7",
};
function Icon({ name, size = 19 }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="none"
    >
      <path d={paths[name]} />
    </svg>
  );
}
async function api(route, options) {
  const r = await fetch("/api/" + route, options);
  if (!r.ok) {
    const msg = await r.json().catch(() => null);
    throw Error(
      typeof msg?.detail === "string"
        ? msg.detail
        : "Request failed (" + r.status + "). Check the local server.",
    );
  }
  return r.status === 204 ? null : r.json();
}
const tabs = [
  ["home", "Overview"],
  ["ask", "Ask documents"],
  ["compare", "Compare"],
  ["file", "Library"],
];
function App() {
  const [view, setView] = useState("home"),
    [docs, setDocs] = useState([]),
    [pair, pick] = useState(["", ""]);
  const [query, setQuery] = useState(""),
    [scope, select] = useState(""),
    [result, setResult] = useState(null);
  const [error, warn] = useState(""),
    [busy, work] = useState(false),
    [loading, setLoading] = useState(true),
    [source, show] = useState(null);
  const [generate, setGenerate] = useState(true),
    [models, setModels] = useState(null);
  const [diff, report] = useState(null),
    [filter, choose] = useState("All");
  const input = useRef(null),
    dialog = useRef(null);
  async function refresh() {
    const data = await api("documents");
    setDocs(data);
    pick(data.slice(-2).map((d) => d.id));
  }
  useEffect(() => {
    api("models")
      .then(setModels)
      .catch((e) => warn(e.message));
    refresh().catch((e) => warn(e.message)).finally(() => setLoading(false));
  }, []);
  useEffect(() => {
    let active = true;
    report(null);
    choose("All");
    if (pair[0] && pair[1] && pair[0] !== pair[1]) {
      api("compare?left=" + pair[0] + "&right=" + pair[1])
        .then((r) => {
          if (active) report(r);
        })
        .catch((e) => {
          if (active) warn(e.message);
        });
    }
    return () => {
      active = false;
    };
  }, [pair]);
  async function run(fn) {
    warn("");
    work(true);
    try {
      await fn();
    } catch (e) {
      warn(e.message);
    } finally {
      work(false);
    }
  }
  function open(hit) {
    run(async () => {
      const data = await api("documents/" + hit.id);
      show({ ...data, page: hit.page || 1, quote: hit.text });
      dialog.current.showModal();
    });
  }
  function citation(hit) {
    return (
      <button className="cite" onClick={() => open(hit)}>
        <Icon name="file" size={14} />
        {hit.name} · p. {hit.page}
      </button>
    );
  }
  async function upload(f) {
    if (!f || busy) return;
    if (f.size > 6 * 1024 * 1024) {
      warn("Choose a PDF smaller than 6 MiB.");
      return;
    }
    const body = new FormData();
    body.append("file", f);
    await run(async () => {
      const doc = await api("documents", { method: "POST", body });
      await refresh();
      select(doc.id);
      setResult(null);
      setView("home");
    });
  }
  function ask(q) {
    if (!docs.length || !q.trim() || busy) return;
    setQuery(q);
    setResult(null);
    run(async () => {
      const data = await api("ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: q,
          generate,
          ids: scope ? [scope] : docs.map((d) => d.id),
        }),
      });
      setResult({ ...data, q });
    });
  }
  function change(i, id) {
    let next = [...pair];
    if (next[1 - i] === id) next[1 - i] = next[i];
    next[i] = id;
    report(null);
    pick(next);
  }
  const selectDoc = (label, value, fn, all = false) => (
    <select
      aria-label={label}
      value={value}
      disabled={busy}
      onChange={(e) => fn(e.target.value)}
    >
      {all && <option value="">All documents</option>}
      {docs.map((d) => (
        <option key={d.id} value={d.id}>
          {d.name}
        </option>
      ))}
    </select>
  );
  const library = (
    <section className="panel library">
      <div className="line">
        <h2>Document library</h2>
        <span className="count">{docs.length}</span>
      </div>
      <p>
        {docs.reduce((n, d) => n + d.count, 0)} pages indexed ·{" "}
        {docs.filter((d) => d.sample).length} synthetic samples
      </p>
      {!loading && docs.length === 0 && <p>No documents yet. Upload a text-based PDF to begin.</p>}
      {loading && <p role="status">Loading documents?</p>}
      {docs.map((d) => (
        <div className="doc" key={d.id}>
          <button className="doclink" onClick={() => open(d)}>
            <span className="pdf">
              <Icon name="file" size={22} />
            </span>
            <span>
              <strong>{d.name}</strong>
              <small>
                PDF · {d.count} {d.count === 1 ? "page" : "pages"} ·{" "}
                {d.sample ? "Sample" : "Uploaded"}
              </small>
            </span>
          </button>
          {!d.sample && (
            <button
              className="plain"
              aria-label={"Remove " + d.name}
              onClick={() => {
                if (confirm("Remove indexed text for " + d.name + "?"))
                  run(async () => {
                    await api("documents/" + d.id, { method: "DELETE" });
                    select("");
                    setResult(null);
                    await refresh();
                  });
              }}
            >
              <Icon name="x" size={16} />
            </button>
          )}
        </div>
      ))}
      <button
        disabled={busy}
        className="drop"
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          upload(e.dataTransfer.files[0]);
        }}
        onClick={() => input.current.click()}
      >
        <Icon name="up" />
        Drop a PDF or browse<small>Text PDFs · 6 MiB · up to 60 pages</small>
      </button>
    </section>
  );
  const search = (
    <section className="panel search">
      <div className="line">
        <h2>Ask your documents</h2>
        {selectDoc(
          "Search scope",
          scope,
          (id) => {
            select(id);
            setResult(null);
          },
          true,
        )}
      </div>
      <p>Search by meaning. Check each answer against the original page.</p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(query);
        }}
      >
        <Icon name="ask" size={23} />
        <input
          aria-label="Question"
          maxLength={320}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="What are the payment terms?"
        />
        <button
          disabled={!docs.length || !query.trim() || busy}
          className="primary"
        >
          Ask <Icon name="send" size={17} />
        </button>
      </form>
      <div className="chips">
        {["Annual fee", "Termination notice", "Uptime guarantee"].map((t) => (
          <button
            key={t}
            disabled={!docs.length || busy}
            onClick={() => ask(t)}
          >
            {t}
          </button>
        ))}
      </div>
      {result && (
        <div className="answers" aria-live="polite">
          <h3>Evidence · {result.q}</h3>
          {!result.answers.length && (
            <p>
              No reliable passage found. Try another question or search scope.
            </p>
          )}
          {result.answers.map((h) => (
            <blockquote key={h.id}>
              {h.generated && (
                <>
                  <small className="aiTag">Qwen · Local draft</small>
                  <strong>{h.generated}</strong>
                </>
              )}
              <span className="quote">
                {h.generated ? "Source" : "Quoted passage"} · “{h.text}”
              </span>
              {citation(h)}
            </blockquote>
          ))}
          {result.hits.length > 0 && (
            <details>
              <summary>Search results ({result.hits.length})</summary>
              {result.hits.map((h, i) => (
                <p key={i}>
                  {h.text}
                  {citation(h)}
                </p>
              ))}
            </details>
          )}
        </div>
      )}
      <div className="mode">
        <Icon name="book" size={16} />
        <label className="switch">
          <input
            type="checkbox"
            disabled={busy || !models?.generator}
            checked={generate && !!models?.generator}
            onChange={(e) => {
              setGenerate(e.target.checked);
              setResult(null);
            }}
          />
          Local Qwen answers
        </label>
        <span>
          {models?.encoder ? "MiniLM · CPU" : "Embeddings unavailable"}
        </span>
      </div>
    </section>
  );
  const changes =
    diff?.changes.filter((c) => filter === "All" || c.kind === filter) || [];
  const reportLink = "/api/report?left=" + pair[0] + "&right=" + pair[1];
  const money = diff?.changes.find((c) => c.review.amount !== undefined);
  const summary = diff && (
    <section className="stats" aria-label="Review overview">
      <article>
        <div>
          <Icon name="compare" />
          Differences
        </div>
        <b>{diff.total}</b>
        <small>Across the selected pair</small>
      </article>
      <article>
        <div>
          <Icon name="risk" />
          High priority
        </div>
        <b>{diff.counts.High}</b>
        <small>
          {diff.counts.Review} for review · {diff.counts.Info} informational
        </small>
      </article>
      <article>
        <div>
          <Icon name="trend" />
          {money ? money.label + " change" : "Money changes"}
        </div>
        <b>{money ? money.review.title.replace(".00", "") : "—"}</b>
        <small>
          {money ? money.review.reason : "No comparable monetary field"}
        </small>
      </article>
      <article>
        <div>
          <Icon name="file" />
          Indexed pages
        </div>
        <b>{docs.reduce((n, d) => n + d.count, 0)}</b>
        <small>{docs.length} PDFs in this workspace</small>
      </article>
    </section>
  );
  const comparison = (
    <section className="panel compare">
      <div className="line">
        <h2>Contract changes</h2>
        <span className="badge">
          {diff ? diff.total + " differences" : "Comparing…"}
        </span>
      </div>
      <p>Original → Revised · Select either value to inspect the source.</p>
      <div className="pair">
        {selectDoc("Original", pair[0], (id) => change(0, id))}
        <button
          className="plain"
          aria-label="Swap documents"
          onClick={() => pick([...pair].reverse())}
        >
          <Icon name="compare" />
        </button>
        {selectDoc("Revised", pair[1], (id) => change(1, id))}
      </div>
      <div className="filters">
        {["All", "Changed", "Added", "Removed"].map((f) => (
          <button key={f} aria-pressed={f === filter} onClick={() => choose(f)}>
            {f}
          </button>
        ))}
      </div>
      <div className="table">
        <div className="row heading">
          <span>Field</span>
          <span>Original</span>
          <span>Revised</span>
          <span>Review signal</span>
        </div>
        {changes.map((c, i) => (
          <div key={i} className="row">
            <div>
              <strong>{c.label}</strong>
              <small className={c.kind}>{c.kind}</small>
            </div>
            {[c.before, c.after].map((v, j) =>
              v ? (
                <button key={j} className="cell" onClick={() => open(v)}>
                  {v.text}
                  <small>Page {v.page} ↗</small>
                </button>
              ) : (
                <span key={j}>—</span>
              ),
            )}
            <div className="signal">
              <span className={"tone " + c.review.level}>{c.review.level}</span>
              <strong>{c.review.title}</strong>
              <small>{c.review.reason}</small>
              <details>
                <summary>Next step</summary>
                {c.review.action}
              </details>
            </div>
          </div>
        ))}
        {diff && !changes.length && <p>No matching differences.</p>}
        {diff?.total > 300 && (
          <p>Showing the first 300 differences before filtering.</p>
        )}
      </div>
      <details className="policy">
        <summary>How are priorities calculated?</summary>Rule-based review. A
        monetary change of at least 10%, a new amount from zero, a currency
        mismatch, a missing key clause or lower uptime triggers high priority.
        Timing and wording changes need review. Compare the source before
        acting. No currency conversion.
      </details>
    </section>
  );
  const text = source?.pages[source.page - 1] || "";
  const idx = source?.quote ? text.indexOf(source.quote) : -1;
  return (
    <>
      <aside>
        <div className="brand">
          <b>
            <Icon name="lens" size={25} />
          </b>
          AuditLens <em>AI</em>
        </div>
        <nav>
          {tabs.map(([id, label]) => (
            <button
              key={id}
              aria-pressed={view === id}
              onClick={() => {
                setView(id);
                window.scrollTo(0, 0);
              }}
            >
              <Icon name={id} />
              {label}
            </button>
          ))}
        </nav>
        <div className="sidefoot">
          <div className="server">
            <i /> {loading ? "Loading..." : error ? "Check connection" : "Local workspace"}
          </div>
          <a href="/docs" target="_blank" rel="noreferrer">
            <Icon name="book" />
            API docs ↗
          </a>
          <div>
            <Icon name="lock" size={16} /> Local workspace
          </div>
        </div>
      </aside>
      <main>
        <header>
          <div>
            <div className="eyebrow">WORKSPACE / CONTRACTS</div>
            <h1>
              {view === "home"
                ? "Audit overview"
                : tabs.find((t) => t[0] === view)[1]}
            </h1>
          </div>
          <input
            hidden
            ref={input}
            type="file"
            accept=".pdf"
            onChange={(e) => {
              upload(e.target.files[0]);
              e.target.value = "";
            }}
          />
          <div className="actions">
            {diff && (
              <a className="export" download href={reportLink}>
                <Icon name="download" size={17} />
                Export report
              </a>
            )}
            <button
              disabled={busy}
              className="primary upload"
              onClick={() => input.current.click()}
            >
              <Icon name="up" />
              Upload PDF
            </button>
          </div>
        </header>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        {busy && (
          <div role="status" className="progress">
            Processing locally…
          </div>
        )}
        {view === "home" || view === "compare" ? summary : null}
        {view === "home" ? (
          <div className="grid">
            <div>{comparison}</div>
            <div>
              {search}
              {library}
            </div>
          </div>
        ) : view === "file" ? (
          library
        ) : view === "ask" ? (
          search
        ) : (
          comparison
        )}
      </main>
      <dialog ref={dialog} onClose={() => show(null)}>
        {source && (
          <>
            <div className="line">
              <h2>{source.name}</h2>
              <button
                className="plain"
                aria-label="Close"
                onClick={() => dialog.current.close()}
              >
                <Icon name="x" />
              </button>
            </div>
            <div className="pages">
              <button
                disabled={source.page === 1}
                onClick={() => show({ ...source, page: source.page - 1 })}
              >
                Previous
              </button>
              Page {source.page} of {source.pages.length}
              <button
                disabled={source.page === source.pages.length}
                onClick={() => show({ ...source, page: source.page + 1 })}
              >
                Next
              </button>
            </div>
            <pre>
              {idx < 0 ? (
                text
              ) : (
                <>
                  {text.slice(0, idx)}
                  <mark>{source.quote}</mark>
                  {text.slice(idx + source.quote.length)}
                </>
              )}
            </pre>
          </>
        )}
      </dialog>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
