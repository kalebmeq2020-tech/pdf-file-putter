# iCare MC Platform — Reverse-Engineered Architecture Documentation

This repository contains a 3-part technical documentation set for the iCare MC
pediatric primary-care platform, delivered both as editable Markdown sources and
as compiled, styled PDFs.

## Compiled PDFs (`build_pdf/pdf/`)

| # | Document | Pages |
|---|----------|-------|
| 1 | `01_API_and_Integration_Architecture.pdf` | 14 |
| 2 | `02_Backend_and_Database_Architecture.pdf` | 13 |
| 3 | `03_User_Interface_Architecture.pdf` | 10 |

Each PDF features a full-bleed gradient cover, table of contents, styled tables,
code blocks, confidence-tag badges, callouts, and Mermaid diagrams rendered as
inline vector (SVG) graphics.

## Sources (`build_pdf/`)

- `01_api.md`, `02_backend.md`, `03_ui.md` — Markdown source documents
- `style.css` — WeasyPrint print stylesheet (A4, page headers/footers, theme)
- `build.py` — build script (Markdown → HTML → PDF, with Mermaid → SVG)
- `puppeteer.json` — headless-Chromium flags for Mermaid rendering in sandbox

## Building

```bash
# Python deps
pip install weasyprint markdown

# Mermaid CLI (optional — enables diagram rendering; falls back to code blocks)
npm install -g @mermaid-js/mermaid-cli

# Compile a document
cd build_pdf
python3 build.py 01_api.md pdf/01_API_and_Integration_Architecture.pdf
python3 build.py 02_backend.md pdf/02_Backend_and_Database_Architecture.pdf
python3 build.py 03_ui.md pdf/03_User_Interface_Architecture.pdf
```
