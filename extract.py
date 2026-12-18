#!/usr/bin/env python3
"""Extract the text of a PDF into a plaintext file."""

import argparse
from pathlib import Path


def page_text(page, layout):
    kwargs = {"extraction_mode": "layout"} if layout else {}
    text = page.extract_text(**kwargs) or ""
    return "\n".join(line.rstrip() for line in text.splitlines()).strip()


def main():
    parser = argparse.ArgumentParser(
        description="Extract the text of a PDF into a plaintext file."
    )
    parser.add_argument("pdf", type=Path, help="PDF to read")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Text file to write (default: the PDF path with a .txt suffix)",
    )
    parser.add_argument(
        "--layout",
        action="store_true",
        help="Keep approximate positions on the page instead of reading order",
    )
    args = parser.parse_args()

    try:
        from pypdf import PdfReader
    except ImportError:
        raise SystemExit(
            "pypdf is required. Install it with: python3 -m pip install pypdf"
        )

    pdf = args.pdf
    if not pdf.is_file():
        raise SystemExit(f"No PDF at {pdf}")

    reader = PdfReader(pdf)
    if reader.is_encrypted and reader.decrypt("") == 0:
        raise SystemExit(f"{pdf} is encrypted.")

    pages = [page_text(page, args.layout) for page in reader.pages]
    text = "\n\n".join(page for page in pages if page) + "\n"

    out = args.output or pdf.with_suffix(".txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"Wrote {len(pages)} pages to {out}")


if __name__ == "__main__":
    main()
