"""Explainable review policies. A flag requests review, it does not establish a violation."""

import re
from decimal import Decimal
from datetime import datetime, timezone
from html import escape

MONEY = re.compile(
    r"(USD|EUR|GBP|INR|[$€£₹])\s*((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)", re.I
)
CURRENCY = {"$": "USD", "€": "EUR", "£": "GBP", "₹": "INR"}


def money(value):
    match = MONEY.fullmatch(value.strip())
    if not match:
        return None
    unit, number = match.groups()
    return CURRENCY.get(unit, unit.upper()), Decimal(number.replace(",", ""))


def review(change):
    label = change["label"].lower()
    old, new = change["before"], change["after"]

    def flag(level, title, reason, action):
        return dict(level=level, title=title, reason=reason, action=action)

    if not old or not new:
        if old and re.search(
            r"liability|termination|notice|guarantee|retention|indemn|payment", label
        ):
            return flag(
                "High",
                "Clause missing",
                "No matching label in the revision.",
                "Check whether the clause moved or was removed.",
            )
        return flag(
            "Info",
            change["kind"] + " text",
            "No aligned value for comparison.",
            "Verify against the original page.",
        )
    a, b = old["text"], new["text"]
    x, y = money(a), money(b)
    if x and y:
        if x[0] != y[0]:
            return flag(
                "High",
                "Currency mismatch",
                f"{x[0]} to {y[0]}. No exchange rate applied.",
                "Confirm the settlement currency.",
            )
        unit, start = x
        delta = y[1] - start
        pct = delta / start * 100 if start else None
        title = f"{unit} {delta:+,.2f}"
        reason = (
            f"{pct:+.1f}% versus original"
            if pct is not None
            else "Zero baseline. Percentage unavailable."
        )
        return {
            **flag(
                "High"
                if (abs(pct) >= 10 if pct is not None else delta != 0)
                else "Review",
                title,
                reason,
                "Reconcile with the approved budget and amendment.",
            ),
            "amount": str(delta),
            "currency": unit,
            "percent": str(pct) if pct is not None else None,
        }
    if x or y:
        return flag(
            "Review",
            "Amount needs review",
            "Amounts could not be compared safely.",
            "Check units and payment frequency.",
        )
    if any(
        t in label
        for t in ("payment", "termination", "notice", "retention", "response")
    ):
        times = [re.search(r"\b(\d+)\s+(days?|hours?)\b", v, re.I) for v in (a, b)]
        if all(times):
            units = [m[2].lower().rstrip("s") for m in times]
            if units[0] == units[1]:
                delta = int(times[1][1]) - int(times[0][1])
                return flag(
                    "Review",
                    f"{delta:+d} {units[0]}s",
                    "Contract timing changed.",
                    "Check deadlines and update the obligations calendar.",
                )
    if "uptime" in label:
        values = [re.search(r"(\d+(?:\.\d+)?)%", v) for v in (a, b)]
        if all(values):
            delta = Decimal(values[1][1]) - Decimal(values[0][1])
            return flag(
                "High" if delta < 0 else "Info",
                f"{delta:+f} pp",
                "Uptime commitment changed.",
                "Verify the service credit terms.",
            )
    return flag(
        "Review",
        "Wording changed",
        "The values differ.",
        "Review both source passages.",
    )


def analyze(changes):
    for row in changes:
        row["review"] = review(row)
    changes.sort(key=lambda c: ("High", "Review", "Info").index(c["review"]["level"]))
    return {
        "total": len(changes),
        "counts": {
            k: sum(r["review"]["level"] == k for r in changes)
            for k in ("High", "Review", "Info")
        },
        "changes": changes[:300],
    }


def html_report(left, right, result):
    def cell(value):
        if not value:
            return "—"
        return f"{escape(value['text'])}<br><small>p. {value['page']}</small>"

    rows = []
    for c in result["changes"]:
        r = c["review"]
        rows.append(f"""<tr><td><b>{escape(c["label"])}</b><br>{r["level"]} · {c["kind"]}</td>
        <td>{cell(c["before"])}</td><td>{cell(c["after"])}</td>
        <td><b>{escape(r["title"])}</b><br>{escape(r["reason"])}<br>{escape(r["action"])}</td></tr>""")
    sources = "".join(
        f"<li>{escape(d['name'])} {'(synthetic)' if d.get('sample') else ''}<br><small>SHA-256 {d['id']}</small></li>"
        for d in (left, right)
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
    <title>AuditLens • Contract change report</title><style>
    body{{max-width:1100px;margin:5% auto;padding:20px;color:#132f38;font:15px/1.6 system-ui;overflow-wrap:anywhere}}
    h1{{border-top:5px solid #007568;padding-top:14px}}table{{width:100%;border-collapse:collapse;table-layout:fixed}}
    th,td{{padding:10px;border-bottom:1px solid #cdd;text-align:left;vertical-align:top}}th{{background:#e2f1ec}}
    small{{color:#456}}tr{{break-inside:avoid}}@page{{size:A4 landscape;margin:14mm}}@media print{{body{{font-size:10pt;margin:0}}}}
    </style><body><b>AUDITLENS AI / LOCAL REVIEW</b><h1>Contract change report</h1>
    <p>{datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC} · Original and revised documents in order</p>
    <ol>{sources}</ol><h2>{result["total"]} differences · {result["counts"]["High"]} high priority · {result["counts"]["Review"]} review · {result["counts"]["Info"]} info</h2>
    <p>Showing {len(rows)} differences. Rule-based triage for human review. High priority includes a monetary change of 10% or more, a new nonzero amount from zero, currency mismatch, reduced uptime or missing key clause. Timing changes require review. No exchange rates applied. Verify labels and extracted values against the source PDFs.</p>
    <table><thead><tr><th>Field / priority</th><th>Original</th><th>Revised</th><th>Finding and next step</th></tr></thead><tbody>{"".join(rows)}</tbody></table></body></html>"""
