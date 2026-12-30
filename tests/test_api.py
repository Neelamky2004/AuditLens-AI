from fastapi.testclient import TestClient
from app import app
from samples import pdf


def test_mvp():
    with TestClient(app) as c:
        assert c.get("/docs").is_success
        docs = [d for d in c.get("/api/documents").json() if d["sample"]]
        a, b = sorted(docs, key=lambda d: d["name"])
        assert b["count"] == 2

        def ask(q, ids):
            return c.post("/api/ask", json={"query": q, "ids": ids}).json()

        answers = ask("What is the annual fee?", [a["id"], b["id"]])["answers"]
        assert len(answers) == 2 and all(r["page"] == 1 for r in answers)
        assert {"Annual fee: USD 120,000", "Annual fee: USD 138,000"} == {
            r["text"] for r in answers
        }
        assert (
            ask("What is the termination notice?", [b["id"]])["answers"][0]["page"] == 2
        )
        assert not ask("Who is the auditor?", [b["id"]])["answers"]
        rows = c.get("/api/compare", params={"left": a["id"], "right": b["id"]}).json()[
            "changes"
        ]
        assert sum(r["kind"] == "Changed" for r in rows) == 4
        assert (
            c.post("/api/documents", files={"file": ("bad.pdf", b"bad")}).status_code
            == 422
        )
        import uuid

        data = pdf([["Training test", "Code: " + uuid.uuid4().hex]])
        f = {"file": ("fresh.pdf", data)}
        res = c.post("/api/documents", files=f)
        assert res.status_code == 201
        key = res.json()["id"]
        try:
            assert c.post("/api/documents", files=f).status_code == 409
            assert ask("code", [key])["answers"][0]["text"].startswith("Code:")
            assert (
                "Training test"
                in c.get("/api/documents/" + key).json()["pages"][0].splitlines()
            )
        finally:
            assert c.delete("/api/documents/" + key).status_code == 204
