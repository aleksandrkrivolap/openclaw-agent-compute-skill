"""Extract invoice fields from a simple text-layer PDF into JSON (Python stdlib only).

Scope: uncompressed or FlateDecode content streams with literal-string Tj/TJ text.
This is a deterministic demo payload, not a general-purpose PDF parser (no OCR,
no font encodings, no encryption).
"""

import argparse
import json
import re
import zlib
from decimal import Decimal, InvalidOperation
from pathlib import Path

MAX_BYTES = 5 * 1024 * 1024
STREAM_RE = re.compile(rb"<<(.*?)>>\s*stream\r?\n(.*?)\r?\nendstream", re.S)
STRING_RE = re.compile(rb"\((?:\\.|[^\\)])*\)")
ESCAPES = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f",
           b"(": b"(", b")": b")", b"\\": b"\\"}


def unescape(raw):
    out, i = bytearray(), 0
    while i < len(raw):
        if raw[i:i + 1] == b"\\" and i + 1 < len(raw):
            octal = re.match(rb"[0-7]{1,3}", raw[i + 1:i + 4])
            if octal:
                out.append(int(octal.group(), 8) & 0xFF)
                i += 1 + len(octal.group())
                continue
            nxt = raw[i + 1:i + 2]
            out += ESCAPES.get(nxt, nxt)
            i += 2
        else:
            out += raw[i:i + 1]
            i += 1
    return out.decode("latin-1")


def text_lines(data):
    if not data.startswith(b"%PDF-"):
        raise ValueError("not a PDF file")
    lines = []
    for header, body in STREAM_RE.findall(data):
        if b"/FlateDecode" in header:
            decoder = zlib.decompressobj()
            body = decoder.decompress(body, MAX_BYTES)
            if decoder.unconsumed_tail:
                raise ValueError("content stream too large")
        elif b"/Filter" in header:
            continue  # unsupported filter: skip rather than guess
        for chunk in re.split(rb"T\*|Td|TD|ET", body):
            parts = [unescape(s[1:-1]) for s in STRING_RE.findall(chunk)]
            if parts:
                lines.append("".join(parts).strip())
    if not lines:
        raise ValueError("no extractable text layer found")
    return lines


def money(value, field):
    try:
        amount = Decimal(value.strip())
    except InvalidOperation as error:
        raise ValueError(f"invalid {field}: {value!r}") from error
    if not amount.is_finite() or amount < 0 or amount != amount.quantize(Decimal("0.01")):
        raise ValueError(f"invalid {field}: {value!r}")
    return amount


def parse(lines):
    record, items = {}, []
    for line in lines:
        key, sep, value = line.partition(":")
        if not sep:
            continue
        key, value = key.strip().lower(), value.strip()
        if key == "item":
            fields = [f.strip() for f in value.split("|")]
            if len(fields) != 3 or not fields[0] or not fields[1].isdigit():
                raise ValueError(f"malformed item line: {line!r}")
            qty, unit = int(fields[1]), money(fields[2], "unit price")
            items.append({"description": fields[0], "quantity": qty,
                          "unit_price_usd": f"{unit:.2f}",
                          "line_total_usd": f"{qty * unit:.2f}"})
        elif key in ("invoice", "date", "vendor"):
            record[key] = value
    missing = [k for k in ("invoice", "date", "vendor") if not record.get(k)]
    if missing or not items:
        raise ValueError(f"missing fields: {', '.join(missing) or 'items'}")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", record["date"]):
        raise ValueError(f"invalid date: {record['date']!r}")
    total = sum(Decimal(i["line_total_usd"]) for i in items)
    return {"invoice_id": record["invoice"], "date": record["date"],
            "vendor": record["vendor"], "items": items, "total_usd": f"{total:.2f}"}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.input.stat().st_size > MAX_BYTES:
            raise ValueError("input PDF too large")
        result = parse(text_lines(args.input.read_bytes()))
        # Exclusive creation prevents accidentally overwriting an existing artifact.
        with args.output.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    except (ValueError, OSError, zlib.error) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
