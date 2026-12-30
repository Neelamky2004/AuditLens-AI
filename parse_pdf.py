import io
import json
import sys
from pypdf import PdfReader


def extract(raw):
    if not raw.startswith(b"%PDF-"):
        raise ValueError
    reader = PdfReader(io.BytesIO(raw))
    if reader.is_encrypted or not 1 <= len(reader.pages) <= 60:
        raise ValueError
    pages = []
    for page in reader.pages:
        text = page.extract_text().replace("\x00", "").strip()
        if len(text) > 50000:
            raise ValueError
        pages.append(text)
    if not any(pages) or sum(map(len, pages)) > 500000:
        raise ValueError
    return pages


if __name__ == "__main__":
    try:
        print(json.dumps(extract(sys.stdin.buffer.read())))
    except Exception:
        sys.exit(1)
