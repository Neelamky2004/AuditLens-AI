"""Run on the two fictional agreements only. Scores are diagnostics, not assurance."""

from app import ROOT, ingest, load, library, workflow
from pipeline import rows
from inference import similarities
import json

CASES = [
    ("What is the annual fee?", 1, "138,000"),
    ("How quickly must a critical outage be addressed?", 2, "2 hours"),
    ("What is the required termination notice?", 2, "90 days"),
    ("How long is information kept after the deal ends?", 2, "30 days"),
    ("What percentage of time must the service remain available?", 2, "99.9%"),
    ("What is the payment deadline?", 1, "45 days"),
    ("How often are invoices issued?", 1, "Quarterly"),
    ("Who is the auditor?", 0, None),
    ("What is the governing jurisdiction?", 0, None),
]


def evaluate():
    for path in (ROOT / "samples").glob("*.pdf"):
        ingest(path.name, path.read_bytes(), True)
    doc = load(
        [
            next(
                d["id"]
                for d in library()
                if d["sample"] and d["name"].endswith("v02.pdf")
            )
        ]
    )[0]
    chunks = list(rows([doc]))
    tests = []
    for question, page, fact in CASES:
        sims = similarities(question, chunks)
        nearest = [chunks[i] for i in sims.argsort()[::-1][:3]]
        output = workflow.invoke(dict(query=question, docs=[doc]))
        matches = output.get("answers", [])
        hit = matches[0] if matches else {}
        quote = hit.get("text", "")
        draft = hit.get("generated") or ""
        record = {
            "question": question,
            "expected": fact,
            "expected_page": page,
            "quote": quote,
            "draft": draft,
            "cited_page": hit.get("page"),
        }
        if fact:
            contains = lambda s: fact.lower() in s.lower()
            record.update(
                semantic_top3=any(
                    contains(c.page_content) and c.metadata["page"] == page
                    for c in nearest
                ),
                evidence=contains(quote)
                and hit.get("page") == page
                and quote in doc["pages"][page - 1],
                generated_fact=contains(draft),
            )
        else:
            record["abstained"] = not matches
        tests.append(record)
    metrics = {
        key: [sum(bool(r.get(key)) for r in tests), sum(key in r for r in tests)]
        for key in ("semantic_top3", "evidence", "generated_fact", "abstained")
    }
    print(metrics)
    (ROOT / "evaluation.json").write_text(
        json.dumps({"metrics": metrics, "cases": tests}, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    evaluate()
