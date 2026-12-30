from review import analyze, html_report
from fastapi.testclient import TestClient
from app import app
import pytest


def entry(value):
    return dict(text=value, page=1)


@pytest.mark.parametrize(
    "before,after,level",
    [
        ("USD 100", "USD 110", "High"),
        ("USD 100", "USD 95", "Review"),
        ("USD 0", "USD 50", "High"),
        ("EUR 100", "USD 100", "High"),
    ],
)
def test_policy(before, after, level):
    r = analyze(
        [dict(label="Fee", kind="Changed", before=entry(before), after=entry(after))]
    )
    assert r["counts"][level] == 1


def test_safe_report():
    doc = {"id": "abc", "name": "<script>bad()</script>"}
    html = html_report(doc, doc, analyze([]))
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_rag_and_report():
    with TestClient(app) as c:
        docs = sorted(
            [d for d in c.get("/api/documents").json() if d["sample"]],
            key=lambda d: d["name"],
        )
        ids = [d["id"] for d in docs]
        a = c.post(
            "/api/ask",
            json={
                "query": "How long is information kept after the deal ends?",
                "ids": ids[-1:],
            },
        ).json()
        assert a["mode"] == "local-rag" and "30" in a["answers"][0]["generated"]
        assert a["answers"][0]["page"] == 2
        r = c.get("/api/report", params=dict(left=ids[0], right=ids[1]))
        assert "attachment" in r.headers["content-disposition"]
        assert "USD +18,000.00" in r.text and "+15.0%" in r.text
