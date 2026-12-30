# AuditLens AI

Comparing two versions of a contract can take time. A small change in a fee or payment deadline is easy to miss when both files are long.

AuditLens AI is a local document review app built to explore this problem. It lets you ask questions about text-based PDFs, compare two documents and review the source behind an answer. The included agreements are fictional.

![AuditLens dashboard showing a comparison of two synthetic agreements](docs/demo.png)

## What you can do

- Upload a text-based PDF and search its contents.
- Ask a question and open the quoted passage on its source page.
- Compare labeled fields in two documents and see financial changes.
- Review rule-based flags and download an HTML report.

The app stores extracted page text in PostgreSQL. It does not retain the original uploaded PDF binary.

## How it works

PyPDF extracts text from each page. LangChain retrieves passages using MiniLM embeddings and keyword matching. LangGraph then routes the evidence to a small local Qwen model, which drafts an answer. Each answer is shown with a quote and page number.

For comparison, the app aligns labeled fields and applies simple rules. For example, the sample annual fee changes from USD 120,000 to USD 138,000. The dashboard calculates the USD 18,000 increase and marks it for review.

```mermaid
flowchart LR
  PDF[PDF] --> API[FastAPI]
  API --> DB[(PostgreSQL)]
  DB --> Search[LangChain retrieval]
  Search --> Graph[LangGraph]
  Graph --> Model[Local Qwen]
  Model --> UI[React dashboard and citations]
  DB --> Compare[Rule-based comparison]
  Compare --> UI
```

## Run it locally

The project was tested on Windows with Python 3.13, Node.js 26 and PostgreSQL 18. PostgreSQL must be running before you start the app.

1. Create a virtual environment and install the Python packages.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Prepare a private folder for the PostgreSQL password file. Run these commands in PowerShell. The first command is for a new folder and stops if it already exists.

   ```powershell
   $privateFolder = Join-Path $env:LOCALAPPDATA "AuditLensDB"
   New-Item -ItemType Directory -Path $privateFolder -ErrorAction Stop
   $userSid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
   icacls $privateFolder /inheritance:r /grant:r "*${userSid}:(OI)(CI)F" "*S-1-5-18:(OI)(CI)F"
   icacls $privateFolder
   ```

   Check the output before continuing. Only your Windows user and SYSTEM should have access. The password file is plaintext, so do not share or commit it.

3. Configure PostgreSQL to accept local connections only. For a fresh local database, run `.\.venv\Scripts\python.exe setup_db.py`. Enter the administrator password only in the masked dialog. The script requires `listen_addresses` to be exactly `127.0.0.1,::1` and rejects host authentication rules other than SCRAM-SHA-256 or MD5. It creates the application role, database and password file. If the role, database or passfile already exists, stop and resolve the conflict before retrying. If setup fails partway, inspect what was created before trying again.

4. Run `npm ci` and `npm run build`.
5. Review and run `download-models.ps1` to download the model files. They are excluded from Git. See the [MiniLM model card](https://huggingface.co/Xenova/all-MiniLM-L6-v2) and [Qwen model repository](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) for attribution and license details. The pinned llama-cpp-python wheel is for Windows, Python 3.13 and CPU use.
6. Start the app.

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8765
   ```

Open http://127.0.0.1:8765. The API documentation is at http://127.0.0.1:8765/docs.

## Testing and results

Run `.\.venv\Scripts\python.exe -m pytest -q` for the backend tests. The browser test in `tests/browser.cjs` needs Playwright, Microsoft Edge and a running app. An existing Playwright installation must be available through `NODE_PATH`.

The recorded evaluation uses nine questions about the included synthetic agreements.

| Check | Result |
| --- | --- |
| Expected passage in the semantic top three | 7/7 answerable questions |
| Expected evidence and source page | 7/7 answerable questions |
| Expected fact in the generated answer | 7/7 answerable questions |
| No answer when evidence was absent | 2/2 unanswerable questions |

These questions were used during development. They are a small smoke test, not an independent measure of accuracy. Run `.\.venv\Scripts\python.exe evaluate.py` to reproduce them.

## Limits

PDF extraction was an important challenge because the order of text in a PDF may not match its visual layout. Scanned PDFs need OCR, which this project does not include. Complex tables may also be extracted incorrectly.

Uploads are limited to 6 MiB, 60 pages and 20 documents. Retrieval and generated answers can be wrong. The risk flags are prompts for a person to review, not legal conclusions. Check the original documents before making decisions.

This is a single-user app without authentication. Keep it on localhost. Extracted text remains in PostgreSQL until deleted, and downloaded reports contain document content.
