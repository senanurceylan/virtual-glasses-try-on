# scripts/belge_olustur.sh tarafından çağrılır: Markdown → basılabilir HTML → Chrome ile PDF ve python-docx ile DOCX.
# Kullanım: python belge_olustur.py <md> <pdf> <docx> <svg_png_klasörü> [başlık]
import html as htmllib
import os
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import markdown
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

MD, PDF, DOCX, PNGDIR = map(Path, sys.argv[1:5])
TITLE = sys.argv[5] if len(sys.argv) > 5 else MD.stem
BASE = MD.parent.resolve()
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

src = MD.read_text(encoding="utf-8")


def fix_lists(text):
    """Python-Markdown listeden önce boş satır ister (GitHub istemez): gerektiğinde boş satır ekle."""
    out, fence, prev = [], False, ""
    item = re.compile(r"^(\s*(?:>\s?)?)\s*(?:[-*+]|\d+\.)\s")
    for ln in text.split("\n"):
        if ln.lstrip().startswith("```"):
            fence = not fence
        if not fence and item.match(ln) and prev.strip() and prev.strip() != ">" and not item.match(prev) \
                and not prev.startswith((" ", "\t")) and not prev.lstrip().startswith("|"):
            out.append(item.match(ln).group(1).rstrip() if ln.lstrip().startswith(">") else "")
        out.append(ln)
        prev = ln
    return "\n".join(out)


src = fix_lists(src)
body = markdown.markdown(src, extensions=["tables", "fenced_code", "sane_lists"])

CSS = """
@page { size: A4; margin: 2.2cm 2cm 2.2cm 2cm; }
body { font-family: 'Times New Roman', Times, serif; font-size: 11.5pt; line-height: 1.45; color: #111; }
h1 { font-size: 20pt; text-align: center; margin: 0 0 12pt; }
h2 { font-size: 15pt; margin: 20pt 0 8pt; border-bottom: 1px solid #999; padding-bottom: 3pt; page-break-after: avoid; }
h3 { font-size: 12.5pt; margin: 14pt 0 6pt; page-break-after: avoid; }
p, li { text-align: justify; }
code { font-family: Menlo, Consolas, monospace; font-size: 9.5pt; background: #f2f2f2; padding: 0 2px; }
pre { background: #f5f5f5; border: 1px solid #ddd; padding: 6pt; font-size: 9pt; white-space: pre-wrap; page-break-inside: avoid; }
pre code { background: none; padding: 0; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 9.5pt; page-break-inside: auto; }
th, td { border: 1px solid #999; padding: 3pt 5pt; vertical-align: top; text-align: left; }
th { background: #e8e8e8; }
tr { page-break-inside: avoid; }
img { max-width: 100%; max-height: 23cm; object-fit: contain; display: block; margin: 8pt auto; page-break-inside: avoid; }
td img { max-height: 9cm; width: auto; }
blockquote { border-left: 3px solid #888; margin: 8pt 0; padding: 2pt 10pt; color: #333; background: #fafafa; }
hr { border: none; border-top: 1px solid #bbb; margin: 14pt 0; }
"""
html = f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><base href="file://{BASE}/">
<title>{htmllib.escape(TITLE)}</title><style>{CSS}</style></head><body>{body}</body></html>"""
tmp = PDF.with_suffix(".tmp.html")
tmp.write_text(html, encoding="utf-8")
subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
                f"--print-to-pdf={PDF}", f"file://{tmp.resolve()}"], check=True, capture_output=True)
tmp.unlink()
print("pdf", PDF, PDF.stat().st_size)

# ------------------------------------------------------------------ DOCX
doc = Document()
st = doc.styles["Normal"]
st.font.name = "Times New Roman"
st.font.size = Pt(11)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
for s in doc.sections:
    s.left_margin = s.right_margin = Cm(2)
    s.top_margin = s.bottom_margin = Cm(2.2)
CONTENT_W = Cm(17)


def resolve_img(srcpath):
    p = (BASE / srcpath).resolve()
    if p.suffix.lower() == ".svg":
        png = PNGDIR / (p.stem + ".png")
        return png if png.exists() else None
    return p if p.exists() else None


class Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.par = None
        self.fmt = []  # 'b', 'i', 'code'
        self.lists = []  # ('ul'|'ol')
        self.table = None
        self.row = None
        self.cell = None
        self.pre = False
        self.quote = False
        self.href = None

    # --- yardımcılar
    def new_par(self, style=None):
        container = self.cell if self.cell is not None else doc
        if self.cell is not None:
            self.par = self.cell.paragraphs[-1] if not self.cell.paragraphs[-1].text and not self.cell._cell_used else self.cell.add_paragraph()
            self.cell._cell_used = True
        else:
            self.par = container.add_paragraph(style=style) if style else container.add_paragraph()
        if self.quote and self.cell is None:
            self.par.paragraph_format.left_indent = Cm(0.8)
        return self.par

    def run(self, text):
        if self.par is None:
            self.new_par()
        r = self.par.add_run(text)
        if "b" in self.fmt:
            r.bold = True
        if "i" in self.fmt or self.quote:
            r.italic = True
        if "code" in self.fmt or self.pre:
            r.font.name = "Menlo"
            r.font.size = Pt(8.5 if self.pre else 9.5)
        return r

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("h1", "h2", "h3", "h4"):
            lvl = {"h1": 0, "h2": 1, "h3": 2, "h4": 3}[tag]
            self.par = doc.add_heading(level=lvl)
        elif tag == "p":
            self.new_par()
        elif tag in ("strong", "b"):
            self.fmt.append("b")
        elif tag in ("em", "i"):
            self.fmt.append("i")
        elif tag == "code":
            self.fmt.append("code")
        elif tag == "pre":
            self.pre = True
            self.new_par()
            self.par.paragraph_format.left_indent = Cm(0.5)
        elif tag in ("ul", "ol"):
            self.lists.append(tag)
        elif tag == "li":
            style = "List Bullet" if self.lists and self.lists[-1] == "ul" else "List Number"
            if len(self.lists) > 1:
                style += " 2"
            if self.cell is not None:
                self.new_par()
                self.run("• ")
            else:
                self.par = doc.add_paragraph(style=style)
        elif tag == "blockquote":
            self.quote = True
        elif tag == "table":
            self.table = {"rows": []}
        elif tag == "tr":
            self.row = []
            self.table["rows"].append(self.row)
        elif tag in ("td", "th"):
            self.row.append({"th": tag == "th", "html": []})
            self.cellbuf = self.row[-1]["html"]
        elif tag == "img":
            p = resolve_img(a.get("src", ""))
            if self.table is not None:
                self.cellbuf.append(("img", p))
                return
            if p:
                para = doc.add_paragraph()
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                from docx.image.image import Image as DImg
                im = DImg.from_file(str(p))
                w = CONTENT_W if "diyagram" in str(p) or "figures" in str(p) else Cm(15)
                if im.px_height / im.px_width * w.cm > 22:
                    para.add_run().add_picture(str(p), height=Cm(22))
                else:
                    para.add_run().add_picture(str(p), width=w)
            self.par = None
        elif tag == "hr":
            self.par = None
        elif tag == "br":
            self.run("\n")

    def handle_endtag(self, tag):
        if tag in ("strong", "b", "em", "i", "code") and self.fmt:
            self.fmt.pop()
        elif tag in ("p", "h1", "h2", "h3", "h4", "li"):
            self.par = None
        elif tag == "pre":
            self.pre = False
            self.par = None
        elif tag in ("ul", "ol") and self.lists:
            self.lists.pop()
        elif tag == "blockquote":
            self.quote = False
        elif tag == "table":
            self.flush_table()
            self.table = None

    def handle_data(self, data):
        if self.table is not None and self.row is not None and self.row and hasattr(self, "cellbuf"):
            self.cellbuf.append(("text", data, tuple(self.fmt)))
            return
        if not self.pre:
            data = re.sub(r"\s+", " ", data)
            if self.par is None and not data.strip():
                return
        self.run(data)

    def flush_table(self):
        rows = self.table["rows"]
        ncol = max(len(r) for r in rows)
        t = doc.add_table(rows=len(rows), cols=ncol)
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, r in enumerate(rows):
            for j, c in enumerate(r):
                cell = t.cell(i, j)
                para = cell.paragraphs[0]
                for item in c["html"]:
                    if item[0] == "img":
                        if item[1]:
                            para.add_run().add_picture(str(item[1]), width=Cm(7))
                        continue
                    txt = re.sub(r"\s+", " ", item[1])
                    run = para.add_run(txt)
                    run.font.size = Pt(9)
                    if c["th"] or "b" in item[2]:
                        run.bold = True
                    if "code" in item[2]:
                        run.font.name = "Menlo"
                        run.font.size = Pt(8.5)
                    if "i" in item[2]:
                        run.italic = True
                if c["th"]:
                    shd = OxmlElement("w:shd")
                    shd.set(qn("w:val"), "clear")
                    shd.set(qn("w:fill"), "E8E8E8")
                    cell._tc.get_or_add_tcPr().append(shd)
        doc.add_paragraph()
        self.par = None


class _Cell:
    pass


b = Builder()
b.feed(body)
doc.core_properties.title = TITLE
doc.save(DOCX)
print("docx", DOCX, DOCX.stat().st_size)
