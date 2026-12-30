"""Generate two original, synthetic text PDFs with standard PDF fonts."""

from pathlib import Path

ROOT = Path(__file__).parent / "samples"


def pdf(pages):
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Count {len(pages)} /Kids [{' '.join(f'{4 + i * 2} 0 R' for i in range(len(pages)))}] >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for page, lines in enumerate(pages, 1):
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {len(objects) + 2} 0 R >>".encode()
        )

        def draw(text, y, size):
            return f"BT /F1 {size} Tf 56 {y} Td <{text.encode('latin1').hex()}> Tj ET"

        commands = [
            "0.04 0.21 0.23 rg",
            draw("NORTHSTAR   /   COMMERCIAL OPERATIONS", 728, 12),
            draw(lines[0], 664, 24),
            "0.09 0.56 0.49 rg 56 637 500 3 re f",
            "0.10 0.16 0.22 rg",
        ]
        commands += [draw(line, 590 - i * 37, 13) for i, line in enumerate(lines[1:])]
        commands.append(
            draw(f"SYNTHETIC TRAINING DOCUMENT     /     PAGE {page}", 55, 10)
        )
        stream = "\n".join(commands).encode()
        objects.append(
            f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream"
        )
    output = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    start = len(output)
    output += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        output += f"{offset:010} 00000 n \n".encode()
    output += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
    return bytes(output)


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True)
    for rev, price, days, notice, uptime in [
        ("01", "120,000", 30, 60, "99.5"),
        ("02", "138,000", 45, 90, "99.9"),
    ]:
        pages = [
            [
                f"Service agreement   /   Revision {rev}",
                "Supplier: Meridian Cloud Services",
                "Client: Northstar Retail",
                "Agreement ID: NS-2048",
                "Service: Managed data hosting",
                "Contract term: 12 months",
                f"Annual fee: USD {price}",
                f"Payment terms: Within {days} days of invoice receipt",
                "Billing frequency: Quarterly",
            ],
            [
                "Service commitments",
                f"Uptime guarantee: {uptime}% per month",
                "Incident response: Within 2 hours for critical incidents",
                f"Termination notice: {notice} days in writing",
                "Data retention: 30 days after termination",
                "Renewal: Written approval from both parties is required",
            ],
        ]
        (ROOT / f"Northstar Agreement v{rev}.pdf").write_bytes(pdf(pages))
