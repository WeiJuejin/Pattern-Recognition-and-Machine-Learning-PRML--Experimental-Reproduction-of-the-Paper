# -*- coding: utf-8 -*-
"""将 report.md 按课程论文模板排版生成 report.docx。

以"附件9 论文格式样张（中文A4版）.docx"为基底保留封面（个人信息留空），
正文格式：
  - 汉字宋体、西文 Times New Roman；正文小四（12pt），行距固定 20 磅，段前段后 0 磅
  - 主标题：黑体三号（16pt）加粗居中，单倍行距，段前 24 磅段后 18 磅
  - 二级标题：黑体小三（15pt）顶左，段前 24 磅段后 6 磅（序号与名称间空一格）
  - 三级标题：黑体四号（14pt）顶左，段前 12 磅段后 6 磅（序号与名称间空一格）
  - 图片居中；图题在图下方，五号（10.5pt），段前 6 磅段后 12 磅
  - 表题为居中五号，置于表上方；表格一律三线表
  - 公式：LaTeX -> MathML -> OMML（微软官方 MML2OMML.XSL 转换），
    以 Word 原生公式（oMath / oMathPara）插入，不用图片；
    独立公式居中；含行内公式的段落行距取单倍（避免固定行距裁剪公式）

用法：python tools/make_docx.py [report.md] [report.docx] [模板.docx]
"""
import os
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

import latex2mathml.converter
from lxml import etree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XSL_PATHS = [
    r"C:\Program Files\Microsoft Office\root\Office16\MML2OMML.XSL",
    r"C:\Program Files (x86)\Microsoft Office\root\Office16\MML2OMML.XSL",
]
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
EA_BODY = "宋体"
EA_HEAD = "黑体"
LATIN = "Times New Roman"

_xsl = None
for _p in XSL_PATHS:
    if os.path.exists(_p):
        _xsl = etree.XSLT(etree.parse(_p))
        break
if _xsl is None:
    raise RuntimeError("未找到 MML2OMML.XSL（Microsoft Office 自带），无法生成 Word 原生公式")


# ---------------- 公式：LaTeX -> MathML -> OMML ----------------
def normalize_tex(tex: str) -> str:
    tex = tex.strip()
    tex = tex.replace(r"\operatorname", r"\mathrm")
    tex = tex.replace(r"\boxed{", "{")
    tex = re.sub(r"\\[Bb]igg?[mn]?", "", tex)
    tex = tex.replace(r"\|", r"\Vert ")
    return tex


def tex_to_omml(tex: str, display: bool = False) -> str:
    mathml = latex2mathml.converter.convert(normalize_tex(tex))
    omml = str(_xsl(etree.fromstring(mathml.encode("utf-8"))))
    omml = re.sub(r"<\?xml[^>]*\?>\s*", "", omml)
    if display:
        return f'<m:oMathPara xmlns:m="{M_NS}">{omml}</m:oMathPara>'
    return omml


def append_math(par, tex: str, display: bool = False):
    """把 Word 原生公式（OMML）追加到段落。display=True 为独立显示公式。"""
    par._p.append(parse_xml(tex_to_omml(tex, display=display)))


# ---------------- 字体与段落工具 ----------------
def set_fonts(run, east=EA_BODY, latin=LATIN, size=12.0, bold=False):
    run.font.name = latin
    run._element.rPr.rFonts.set(qn("w:eastAsia"), east)
    run.font.size = Pt(size)
    run.font.bold = bold


def spacing(par, before=0.0, after=0.0, line=None):
    pf = par.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if line is not None:
        pf.line_spacing = line  # Pt -> 固定值；float -> 倍数


INLINE_RE = re.compile(r"(\$[^$]+\$)|(\*\*[^*]+\*\*)|(`[^`]+`)|(\*[^*]+\*)")


def add_rich_text(par, text, size=12.0, bold_all=False, east=EA_BODY):
    """行内富文本：**粗体**、*斜体*、`代码`、$公式$（Word 原生公式）。含公式返回 True。"""
    has_math = False
    pos = 0
    for m in INLINE_RE.finditer(text):
        if m.start() > pos:
            r = par.add_run(text[pos:m.start()])
            set_fonts(r, east=east, size=size, bold=bold_all)
        tok = m.group(0)
        if tok.startswith("$"):
            has_math = True
            append_math(par, tok.strip("$"), display=False)
        elif tok.startswith("**"):
            r = par.add_run(tok[2:-2])
            set_fonts(r, east=east, size=size, bold=True)
        elif tok.startswith("`"):
            r = par.add_run(tok[1:-1])
            r.font.name = "Consolas"
            r._element.rPr.rFonts.set(qn("w:eastAsia"), east)
            r.font.size = Pt(size - 1)
        else:
            r = par.add_run(tok[1:-1])
            r.font.italic = True
            set_fonts(r, east=east, size=size, bold=bold_all)
        pos = m.end()
    if pos < len(text):
        r = par.add_run(text[pos:])
        set_fonts(r, east=east, size=size, bold=bold_all)
    return has_math


def add_formula_block(doc, tex):
    """独立公式：居中段落 + oMathPara（Word 原生显示公式，自动居中排版）。"""
    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    spacing(par, 3, 3)
    par.paragraph_format.line_spacing = 1.0
    append_math(par, tex, display=True)
    return par


def add_table_caption(doc, text):
    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    spacing(par, 6, 3)
    add_rich_text(par, text.replace("**", ""), size=10.5, bold_all=True)


def add_image_with_caption(doc, path, caption):
    full = os.path.join(ROOT, path) if not os.path.isabs(path) else path
    if os.path.exists(full):
        par = doc.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        spacing(par, 6, 0)
        par.paragraph_format.line_spacing = 1.0
        run = par.add_run()
        from PIL import Image
        with Image.open(full) as im:
            w_px, h_px = im.size
        aspect = h_px / max(1, w_px)
        width_in = 5.9 if aspect <= 0.72 else (4.4 if aspect <= 0.95 else 4.0)
        run.add_picture(full, width=Inches(width_in))
    else:
        print(f"[warn] 图片缺失: {full}")
    if caption:
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        spacing(cap, 6, 12)  # 图题：五号，段前6磅段后12磅
        add_rich_text(cap, caption, size=10.5, bold_all=False)


def three_line_table(doc, header, rows):
    t = doc.add_table(rows=1 + len(rows), cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblPr = t._tbl.tblPr
    old = tblPr.find(qn("w:tblBorders"))
    if old is not None:
        tblPr.remove(old)
    borders = OxmlElement("w:tblBorders")
    for name, val, sz in (("top", "single", 12), ("left", "none", 0), ("bottom", "single", 12),
                          ("right", "none", 0), ("insideH", "none", 0), ("insideV", "none", 0)):
        el = OxmlElement(f"w:{name}")
        el.set(qn("w:val"), val)
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "auto")
        borders.append(el)
    tblPr.append(borders)
    for cell in t.rows[0].cells:
        tcPr = cell._tc.get_or_add_tcPr()
        tb = OxmlElement("w:tcBorders")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "6")
        bottom.set(qn("w:space"), "0")
        bottom.set(qn("w:color"), "auto")
        tb.append(bottom)
        tcPr.append(tb)
    for j, cell_text in enumerate(header):
        p = t.rows[0].cells[j].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        spacing(p, 1, 1)
        p.paragraph_format.line_spacing = 1.0
        add_rich_text(p, cell_text.replace("**", ""), size=10.5, bold_all=True)
    for i, row in enumerate(rows):
        for j, cell_text in enumerate(row[:len(header)]):
            p = t.rows[i + 1].cells[j].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            spacing(p, 1, 1)
            p.paragraph_format.line_spacing = 1.0
            add_rich_text(p, cell_text, size=10.5, bold_all=False)
    return t


def add_heading(doc, text, level):
    par = doc.add_paragraph()
    if level == 1:  # 主标题：黑体三号加粗居中，单倍行距，段前24段后18
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        spacing(par, 24, 18, line=1.0)
        r = par.add_run(text)
        set_fonts(r, east=EA_HEAD, size=16.0, bold=True)
    elif level == 2:  # 二级标题：黑体小三顶左，段前24段后6
        spacing(par, 24, 6, line=1.0)
        r = par.add_run(text)
        set_fonts(r, east=EA_HEAD, size=15.0, bold=False)
    else:  # 三级标题：黑体四号顶左，段前12段后6
        spacing(par, 12, 6, line=1.0)
        r = par.add_run(text)
        set_fonts(r, east=EA_HEAD, size=14.0, bold=False)
    return par


def add_body(doc, text):
    par = doc.add_paragraph()
    spacing(par, 0, 0, line=Pt(20))  # 正文：小四、固定20磅
    par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if re.match(r"^\[\d+\]", text.strip()):
        par.paragraph_format.first_line_indent = Pt(0)
    else:
        par.paragraph_format.first_line_indent = Pt(24)
    has_math = add_rich_text(par, text, size=12.0)
    if has_math:  # 行内公式段改单倍行距，避免固定行距裁剪公式
        par.paragraph_format.line_spacing = 1.0
    return par


def delete_paragraph(par):
    el = par._element
    el.getparent().remove(el)


# ---------------- 主转换 ----------------
def convert(md_path, docx_path, template_path):
    with open(md_path, encoding="utf-8") as f:
        lines = f.read().split("\n")

    doc = Document(template_path)
    for p in list(doc.paragraphs[14:]):
        delete_paragraph(p)
    br = doc.add_paragraph()
    spacing(br, 0, 0)
    run = br.add_run()
    run.add_break(WD_BREAK.PAGE)

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("```"):
            j = i + 1
            code = []
            while j < n and not lines[j].strip().startswith("```"):
                code.append(lines[j])
                j += 1
            for cl in code:
                p = doc.add_paragraph()
                spacing(p, 0, 0, line=1.0)
                r = p.add_run(cl)
                r.font.name = "Consolas"
                r._element.rPr.rFonts.set(qn("w:eastAsia"), EA_BODY)
                r.font.size = Pt(9)
            i = j + 1
            continue
        if (stripped.startswith("$$") and stripped.endswith("$$") and len(stripped) > 4) or \
                re.match(r"^\\\[(.+)\\\]$", stripped):
            tex = stripped[2:-2] if stripped.startswith("$$") else \
                re.match(r"^\\\[(.+)\\\]$", stripped).group(1)
            add_formula_block(doc, tex)
            i += 1
            continue
        m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", stripped)
        if m:
            add_image_with_caption(doc, m.group(2), m.group(1) or None)
            i += 1
            continue
        if stripped.startswith("|") and i + 1 < n and re.match(
                r"^\s*\|[\s:\-|]+\|\s*$", lines[i + 1]):
            header = [c.strip() for c in stripped.strip("|").split("|")]
            rows = []
            j = i + 2
            while j < n and lines[j].strip().startswith("|"):
                rows.append([c.strip() for c in lines[j].strip().strip("|").split("|")])
                j += 1
            k = j
            while k < n and not lines[k].strip():
                k += 1
            table_caption = None
            if k < n and re.match(r"^\*\*表.*\*\*$", lines[k].strip()):
                table_caption = lines[k].strip()
            if table_caption:
                add_table_caption(doc, table_caption.strip("*"))
            three_line_table(doc, header, rows)
            sp = doc.add_paragraph()
            spacing(sp, 0, 0, line=1.0)
            sp.paragraph_format.space_after = Pt(3)
            i = (k + 1) if table_caption else j
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", stripped)
        if m:
            level = len(m.group(1))
            text = m.group(2).strip()
            text = re.sub(r"^((?:\d+(?:\.\d+)*|摘\s*要)\s*)\s+", r"\1 ", text)
            text = re.sub(r"\s+", " ", text)
            add_heading(doc, text, level)
            i += 1
            continue
        add_body(doc, stripped)
        i += 1

    doc.save(docx_path)
    print(f"saved {docx_path}")


if __name__ == "__main__":
    md = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "report.md")
    dx = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "report.docx")
    tpl = sys.argv[3] if len(sys.argv) > 3 else os.path.join(
        ROOT, "附件9 论文格式样张（中文A4版）.docx")
    convert(md, dx, tpl)
