#!/usr/bin/env python3
"""Render Markdown docs to styled PDFs (mermaid rendered to inline SVG when possible)."""
import sys, os, re, subprocess, shutil, base64
import markdown
from weasyprint import HTML, CSS

HERE = os.path.dirname(os.path.abspath(__file__))
CSS_PATH = os.path.join(HERE, "style.css")

def render_mermaid(code, idx, outdir):
    """Try to render mermaid to SVG via mmdc; return <img> tag or fenced fallback."""
    mmdc = shutil.which("mmdc")
    if not mmdc:
        return None
    src = os.path.join(outdir, f"m_{idx}.mmd")
    svg = os.path.join(outdir, f"m_{idx}.svg")
    with open(src, "w") as f:
        f.write(code)
    try:
        cmd = [mmdc, "-i", src, "-o", svg, "-b", "white", "-q"]
        pconf = os.path.join(HERE, "puppeteer.json")
        if os.path.exists(pconf):
            cmd += ["-p", pconf]
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
        with open(svg, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        return f'<div class="diagram"><img style="max-width:100%;" src="data:image/svg+xml;base64,{b64}"/></div>'
    except Exception as e:
        sys.stderr.write(f"mermaid render failed ({idx}): {e}\n")
        return None

def preprocess(md_text, outdir):
    """Replace ```mermaid blocks with rendered SVG (or styled pre fallback)."""
    parts = []
    idx = 0
    pattern = re.compile(r"```mermaid\n(.*?)```", re.DOTALL)
    last = 0
    for m in pattern.finditer(md_text):
        parts.append(md_text[last:m.start()])
        code = m.group(1)
        rendered = render_mermaid(code, idx, outdir)
        if rendered:
            parts.append(rendered)
        else:
            parts.append("```\n" + code + "```")  # plain code block fallback
        idx += 1
        last = m.end()
    parts.append(md_text[last:])
    return "".join(parts)

def build(md_file, pdf_file):
    outdir = os.path.join(HERE, "_tmp")
    os.makedirs(outdir, exist_ok=True)
    with open(md_file) as f:
        md_text = f.read()
    md_text = preprocess(md_text, outdir)
    html_body = markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "toc", "attr_list", "md_in_html"],
    )
    html = f"<!DOCTYPE html><html><head><meta charset='utf-8'></head><body>{html_body}</body></html>"
    HTML(string=html, base_url=HERE).write_pdf(pdf_file, stylesheets=[CSS(CSS_PATH)])
    print(f"Built {pdf_file} ({os.path.getsize(pdf_file)//1024} KB)")

if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
