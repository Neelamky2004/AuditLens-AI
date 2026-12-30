from inference import similarities, summarize, MODELS
import math
import re
from collections import Counter
from typing import TypedDict
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langgraph.graph import StateGraph, START, END

STOP = set(
    "a an the in by and is or of to for as per at on under what which how who when where does do did are was were be has have this that with from within after about there show find give me tell please much many can my our their its both documents document agreement contract revision".split()
)
ALIASES = {
    "cost": "fee",
    "fees": "fee",
    "price": "fee",
    "yearly": "annual",
    "supplier": "vendor",
    "cancellation": "termination",
    "cancel": "termination",
    "pay": "payment",
    "payments": "payment",
    "terms": "term",
    "availability": "uptime",
    "retained": "retention",
    "renew": "renewal",
}


def tokens(text):
    return [
        ALIASES.get(t, t)
        for t in re.findall(r"[^\W_]+", text.casefold())
        if t not in STOP
    ]


def rows(docs):
    for d in docs:
        for page, text in enumerate(d["pages"], 1):
            for line in re.split(r"\n+|(?<=[.!?])\s+", text):
                line = " ".join(line.split())
                if not line or line.startswith(
                    ("SYNTHETIC TRAINING DOCUMENT", "NORTHSTAR /")
                ):
                    continue
                for start in range(0, len(line), 480):
                    yield Document(
                        page_content=line[start : start + 520],
                        metadata={"id": d["id"], "name": d["name"], "page": page},
                    )


def answer_shape(question, text):
    """Prefer evidence with the requested unit, without inferring the number."""
    if re.search(r"\b(how often|frequency|how frequently|cadence)\b", question, re.I):
        return bool(
            re.search(
                r"\b(daily|weekly|monthly|quarterly|annually|yearly|frequency|every)\b",
                text,
                re.I,
            )
        )
    if re.search(r"%|\b(percent|percentage)\b", question, re.I):
        return bool(re.search(r"\d\s*%|\bpercent\b", text, re.I))
    return False


class EvidenceRetriever(BaseRetriever):
    chunks: list[Document]

    def _get_relevant_documents(self, query, *, run_manager):
        terms = set(tokens(query))
        if not terms:
            return []
        corpus = [Counter(tokens(c.page_content)) for c in self.chunks]
        df = Counter(t for bag in corpus for t in bag)
        n = len(corpus)
        avg = sum(sum(word_counts.values()) for word_counts in corpus) / max(n, 1) or 1
        hits = []
        scores = similarities(query, self.chunks) if self.chunks else []
        for c, bag, cosine in zip(self.chunks, corpus, scores):
            matched = terms.intersection(bag)
            shape = answer_shape(query, c.page_content)
            if not matched and cosine < 0.30:
                continue
            score = sum(
                math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                * bag[t]
                * 2.2
                / (bag[t] + 1.2 * (0.25 + 0.75 * sum(bag.values()) / avg))
                for t in matched
            )
            c.metadata.update(similarity=round(float(cosine), 4), unit_match=shape)
            hits.append((float(cosine) + 0.42 * shape + 0.13 * min(score, 3), c))
        return [c for _, c in sorted(hits, key=lambda x: -x[0])[:12]]


class State(TypedDict, total=False):
    query: str
    docs: list
    hits: list
    answers: list
    mode: str
    generate: bool


def retrieve(state):
    chunks = list(rows(state["docs"]))
    if len(chunks) > 3000:
        raise ValueError("Choose a smaller set of documents (up to 3,000 passages).")
    retriever = EvidenceRetriever(chunks=chunks)
    hits = retriever.invoke(state["query"])
    return {"hits": [dict(**h.metadata, text=h.page_content) for h in hits]}


def extract(state):
    terms = set(tokens(state["query"]))
    answers = {}
    for hit in state["hits"]:
        overlap = terms.intersection(tokens(hit["text"]))
        if (
            (hit["unit_match"] and hit["similarity"] >= 0.38)
            or hit["similarity"] >= 0.49
            or (
                hit["similarity"] >= 0.25
                and len(overlap) >= max(1, math.ceil(len(terms) * 0.5))
            )
        ):
            answers.setdefault(hit["id"], hit)
    return {"answers": list(answers.values())[:6]}


def draft(state):
    if not state.get("generate", True) or not (MODELS / "qwen.gguf").is_file():
        return {"mode": "extractive"}
    answers = []
    for i, hit in enumerate(state["answers"]):
        answer = summarize(state["query"], hit["text"]) if i < 3 else None
        answers.append({**hit, "generated": answer})
    return {
        "answers": answers,
        "mode": "local-rag" if any(h["generated"] for h in answers) else "extractive",
    }


graph = StateGraph(State)
graph.add_node("retrieve", retrieve)
graph.add_node("extract", extract)
graph.add_edge(START, "retrieve")
graph.add_conditional_edges("retrieve", lambda s: "extract" if s["hits"] else END)
graph.add_node("draft", draft)
graph.add_conditional_edges("extract", lambda s: "draft" if s["answers"] else END)
graph.add_edge("draft", END)
workflow = graph.compile()


def compare(left, right):
    def fields(d):
        result = {}
        counts = Counter()
        for item in rows([d]):
            line = item.page_content
            if line.startswith("Service agreement / Revision "):
                continue
            label, sep, value = line.partition(":")
            if not sep or not value.strip() or len(label) > 72:
                label, value = line, line
            key = label.strip().casefold()
            counts[key] += 1
            result[(key, counts[key])] = dict(
                **item.metadata, label=label.strip(), text=value.strip()
            )
        return result

    a, b = fields(left), fields(right)
    changes = []
    for k in dict.fromkeys([*a, *b]):
        before, after = a.get(k), b.get(k)
        if before and after and before["text"] == after["text"]:
            continue
        kind = "Changed" if before and after else "Added" if after else "Removed"
        label = (before or after)["label"]
        if label == (before or after)["text"]:
            label = "Passage"
        changes.append(dict(label=label, before=before, after=after, kind=kind))
    return changes
