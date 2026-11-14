#!/usr/bin/env bash
# Verify the PDF -> JSON demo: golden output matches, bad input fails without writing.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

# 0) Committed input.pdf is reproducible from make_pdf.py.
python3 -I "$here/make_pdf.py" "$tmp/regen.pdf"
cmp "$here/input.pdf" "$tmp/regen.pdf"

# 1) Happy path: output matches the golden file byte-for-byte and is valid JSON.
python3 -I "$here/extract.py" "$here/input.pdf" "$tmp/invoice.json"
diff -u "$here/expected.json" "$tmp/invoice.json"
python3 -I -m json.tool "$tmp/invoice.json" > /dev/null

# 2) Existing artifact is never overwritten.
if python3 -I "$here/extract.py" "$here/input.pdf" "$tmp/invoice.json" 2>/dev/null; then
  echo "FAIL: overwrote existing artifact" >&2; exit 1
fi

# 3) Non-PDF input fails and writes nothing.
printf 'not a pdf\n' > "$tmp/bad.pdf"
if python3 -I "$here/extract.py" "$tmp/bad.pdf" "$tmp/bad.json" 2>/dev/null; then
  echo "FAIL: accepted non-PDF input" >&2; exit 1
fi
[ ! -e "$tmp/bad.json" ] || { echo "FAIL: wrote output for invalid input" >&2; exit 1; }

echo "pdf-json demo: PASS"
