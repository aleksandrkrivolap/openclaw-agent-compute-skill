"""Regenerate input.pdf: a tiny synthetic invoice with a Flate-compressed text layer."""

import sys
import zlib
from pathlib import Path

LINES = [
    "Invoice: INV-1042",
    "Date: 2026-11-14",
    "Vendor: Example Compute Co (Demo)",
    "Item: GPU minutes | 120 | 0.50",
    "Item: Artifact storage | 10 | 1.25",
    "Item: Report export | 1 | 7.50",
]


def escape(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build():
    ops = ["BT", "/F1 11 Tf", "72 720 Td", "14 TL"]
    ops += [f"({escape(line)}) Tj T*" for line in LINES]
    ops.append("ET")
    content = zlib.compress("\n".join(ops).encode("latin-1"), 9)
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(content) + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return bytes(out)


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("input.pdf")
    target.write_bytes(build())
