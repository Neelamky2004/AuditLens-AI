import os
import json
import sys
import hashlib
import subprocess
from contextlib import asynccontextmanager
from pathlib import Path

for key in (
    "LANGSMITH_TRACING",
    "LANGCHAIN_TRACING",
    "LANGCHAIN_TRACING_V2",
    "LANGSMITH_TRACING_V2",
):
    os.environ[key] = "false"

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from fastapi import FastAPI, HTTPException, UploadFile, Response, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field, ConfigDict
from pipeline import workflow, compare
from review import analyze, html_report
from inference import MODELS, matrix

ROOT = Path(__file__).resolve().parent
MAX_BYTES = 6 * 1024 * 1024
META = "id,name,sample,jsonb_array_length(pages) as count"


def connect():
    return psycopg.connect(
        host="127.0.0.1",
        port=5432,
        dbname="auditlens",
        user="auditlens_app",
        passfile=str(Path(os.environ["LOCALAPPDATA"]) / "AuditLensDB" / "pgpass.conf"),
        row_factory=dict_row,
        connect_timeout=4,
    )


def ingest(name, raw, sample=False):
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "PDF limit is 6 MiB.")
    if not name.lower().endswith(".pdf") or not raw.startswith(b"%PDF-"):
        raise HTTPException(422, "Select a valid PDF.")
    digest = hashlib.sha256(raw).hexdigest()
    try:
        output = subprocess.run(
            [sys.executable, "-I", str(ROOT / "parse_pdf.py")],
            input=raw,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=12,
            check=True,
        )
        pages = json.loads(output.stdout)
    except (subprocess.SubprocessError, ValueError):
        raise HTTPException(
            422,
            "Cannot read this PDF. Use unencrypted, text-based PDFs up to 60 pages.",
        )
    with connect() as db:
        db.execute("LOCK TABLE documents IN SHARE ROW EXCLUSIVE MODE")
        if db.execute("SELECT 1 FROM documents WHERE id=%s", (digest,)).fetchone():
            if sample:
                return
            raise HTTPException(409, "This PDF is already in your library.")
        if db.execute("SELECT count(*) AS n FROM documents").fetchone()["n"] >= 20:
            raise HTTPException(409, "Library limit reached. Remove a document first.")
        return db.execute(
            "INSERT INTO documents(id,name,pages,sample) VALUES (%s,%s,%s,%s) RETURNING "
            + META,
            (digest, Path(name).name[:150], Jsonb(pages), sample),
        ).fetchone()


@asynccontextmanager
async def lifespan(app):
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS documents(
        id text PRIMARY KEY, name text NOT NULL, pages jsonb NOT NULL,
        sample boolean NOT NULL, created timestamptz DEFAULT now())""")
    for path in sorted((ROOT / "samples").glob("*.pdf")):
        ingest(path.name, path.read_bytes(), True)
    yield


app = FastAPI(title="AuditLens AI", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)


@app.middleware("http")
async def local(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        return Response(status_code=403)
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BYTES + 8192:
            return Response(status_code=413)
    return await call_next(request)


@app.get("/api/documents")
def library():
    with connect() as db:
        return db.execute(
            "SELECT " + META + " FROM documents ORDER BY created,name"
        ).fetchall()


@app.post("/api/documents", status_code=201)
def upload(file: UploadFile):
    return ingest(file.filename or "", file.file.read(MAX_BYTES + 1))


@app.delete("/api/documents/{key}", status_code=204)
def delete(key: str):
    with connect() as db:
        if not db.execute(
            "DELETE FROM documents WHERE id=%s AND NOT sample", (key,)
        ).rowcount:
            raise HTTPException(404, "Upload not found or sample protected.")
    matrix.cache_clear()


def load(ids):
    with connect() as db:
        result = db.execute(
            "SELECT id,name,pages,sample FROM documents WHERE id=ANY(%s) ORDER BY created DESC",
            (ids,),
        ).fetchall()
    if len(result) != len(set(ids)):
        raise HTTPException(404, "Document missing. Refresh the library.")
    return result


@app.get("/api/documents/{key}")
def source(key: str):
    return load([key])[0]


class Question(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=320)
    generate: bool = True
    ids: list[str] = Field(min_length=1, max_length=20)


@app.post("/api/ask")
def ask(q: Question):
    try:
        result = workflow.invoke(
            {"query": q.query, "docs": load(q.ids), "generate": q.generate}
        )
    except ValueError as e:
        raise HTTPException(
            422, "Input is too large. Choose fewer files or shorten your question."
        ) from e
    return {
        "mode": result.get("mode", "no-evidence"),
        "answers": result.get("answers", []),
        "hits": result["hits"],
    }


@app.get("/api/compare")
def diff(left: str, right: str):
    if left == right:
        raise HTTPException(422, "Choose two different documents.")
    data = {d["id"]: d for d in load([left, right])}
    changes = compare(data[left], data[right])
    return analyze(changes)


@app.get("/api/report")
def download(left: str, right: str):
    if left == right:
        raise HTTPException(422, "Choose two different documents.")
    data = {d["id"]: d for d in load([left, right])}
    a, b = data[left], data[right]
    return Response(
        html_report(a, b, analyze(compare(a, b))),
        media_type="text/html",
        headers={
            "Content-Disposition": 'attachment; filename="AuditLens-review.html"',
            "Cache-Control": "no-store",
        },
    )


@app.get("/api/models")
def models():
    return {
        "encoder": (MODELS / "mini.onnx").exists(),
        "generator": (MODELS / "qwen.gguf").exists(),
    }


app.mount("/", StaticFiles(directory=ROOT / "dist", html=True), name="dashboard")
