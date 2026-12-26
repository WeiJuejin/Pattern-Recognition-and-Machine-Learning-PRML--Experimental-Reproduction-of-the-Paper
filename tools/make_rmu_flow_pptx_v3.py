# -*- coding: utf-8 -*-
"""
图 X（v3 图形化重设计）：RMU——ViT 残差更新的逐层诊断示意图
对应论文 report_revised_v9 第 4.1 节。

设计原则（相对 v2）：
- 图形优先：模型结构图、残差跳连、三条诊断分支示意图、真实数据柱状图承担主要信息；
  文字仅保留标题/关键词/必要问句/关键数字（整体文字量较 v2 再降约 60%）。
- 区域 A 动机极简：残差更新示意 + 两个"≠"视觉对比 + 一句研究目标 + 已有研究关键词。
- 区域 B 经典结构图：整网水平链（Block0–5 重复模块 + 下方括号"逐层诊断对象"）
  + 展开的 Pre-LN Transformer Block（两条清晰恒等路径）。
- 区域 C 三分支图形化诊断：A 更新向量示意 / B 双 Probe 路径 / C 完整网 vs 跳层网，
  汇聚于 Layer-wise RMU Analysis。
- 区域 D 关键结果：三组小型柱状图，全部使用论文已报告数值
  （表 3：R、U^local、ΔCE；无虚构数据点）。
- 全部为 PowerPoint 原生形状/文本框/连接线，可单独编辑。

数据来源：论文表 3（R^block、U^local、U^global ΔCE）与图 2–5 文字，未添加论文外数值。
"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.dml.color import RGBColor
from pptx.oxml.ns import qn

def _set_dash(conn, val='dash'):
    ln = conn.line._get_or_add_ln()
    old = ln.find(qn('a:prstDash'))
    if old is not None:
        ln.remove(old)
    d = ln.makeelement(qn('a:prstDash'), {'val': val})
    # prstDash 需位于 headEnd/tailEnd 之前
    he = ln.find(qn('a:headEnd')); te = ln.find(qn('a:tailEnd'))
    if he is not None:
        he.addprevious(d)
    elif te is not None:
        te.addprevious(d)
    else:
        ln.append(d)

# ---------------------------------------------------------------- palette
INK      = RGBColor(0x26, 0x31, 0x3B)
PRIMARY  = RGBColor(0x24, 0x46, 0x6B)
GRAY     = RGBColor(0x6B, 0x77, 0x84)
HAIR     = RGBColor(0xDD, 0xE3, 0xEA)
BOXLINE  = RGBColor(0xC9, 0xD2, 0xDB)
WHITE    = RGBColor(0xFF, 0xFF, 0xFF)
A_BLUE   = RGBColor(0x4A, 0x7B, 0xA6)
A_FILL   = RGBColor(0xF0, 0xF5, 0xFA)
B_TEAL   = RGBColor(0x3E, 0x8E, 0x7E)
B_FILL   = RGBColor(0xEE, 0xF6, 0xF3)
C_ORANGE = RGBColor(0xC9, 0x7E, 0x45)
C_FILL   = RGBColor(0xFB, 0xF3, 0xEA)
ARROWC   = RGBColor(0x7A, 0x87, 0x94)
LINEC    = RGBColor(0x4A, 0x55, 0x60)
BAND     = RGBColor(0xED, 0xF2, 0xF8)
BANDLINE = RGBColor(0xC7, 0xD3, 0xE0)
ELEM_BG  = RGBColor(0xE9, 0xEF, 0xF5)
LN_BG    = RGBColor(0xF0, 0xF3, 0xF7)

CJK = "Microsoft YaHei"
MATH = "Times New Roman"

# ---------------------------------------------------------------- helpers
def _set_ea(run, ea=CJK):
    rPr = run._r.get_or_add_rPr()
    e = rPr.find(qn('a:ea'))
    if e is None:
        e = rPr.makeelement(qn('a:ea'), {})
        rPr.insert_element_before(e, 'a:cs', 'a:sym', 'a:hlinkClick',
                                  'a:hlinkMouseOver', 'a:rtl', 'a:extLst')
    e.set('typeface', ea)

def style_run(r, size=9, bold=False, italic=False, color=INK, font=CJK, baseline=None):
    f = r.font
    f.size = Pt(size); f.bold = bold; f.italic = italic
    f.color.rgb = color; f.name = font
    _set_ea(r, CJK)
    if baseline is not None:
        r._r.get_or_add_rPr().set('baseline', baseline)

def add_para(tf, first=False, align=PP_ALIGN.LEFT, line=1.05, before=0.0, after=0.0):
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.alignment = align
    p.line_spacing = line
    p.space_before = Pt(before); p.space_after = Pt(after)
    return p

def rich(p, parts, size=9, color=INK, bold=False, font=CJK):
    for text, o in parts:
        o = o or {}
        sz = o.get('size', size)
        kind = o.get('kind', 'n')
        if kind in ('sub', 'sup'):
            r = p.add_run(); r.text = text
            style_run(r, size=round(sz*0.62, 1), bold=o.get('bold', False),
                      italic=o.get('italic', o.get('m', False)), color=o.get('color', color),
                      font=MATH if o.get('m', False) else o.get('font', font),
                      baseline='-25000' if kind == 'sub' else '30000')
        else:
            r = p.add_run(); r.text = text
            style_run(r, size=sz, bold=o.get('bold', bold),
                      italic=o.get('italic', o.get('m', False)),
                      color=o.get('color', color),
                      font=MATH if o.get('m', False) else o.get('font', font))
    return p

def T(text, o=None, **kw):
    d = dict(o or {}); d.update(kw); d['kind'] = 'n'
    return (text, d)
def M(text, o=None, **kw):
    d = dict(o or {}); d.update(kw); d.setdefault('m', True); d['kind'] = 'n'
    return (text, d)
def SUB(text, o=None, **kw):
    d = dict(o or {}); d.update(kw); d['kind'] = 'sub'
    return (text, d)
def SUP(text, o=None, **kw):
    d = dict(o or {}); d.update(kw); d['kind'] = 'sup'
    return (text, d)

def box(shapes, x, y, w, h, fill=WHITE, line=BOXLINE, lw=0.75, round_=0.08):
    shp = shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    try: shp.adjustments[0] = round_
    except Exception: pass
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid(); shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line; shp.line.width = Pt(lw)
    shp.shadow.inherit = False
    return shp

def txbox(shapes, x, y, w, h, anchor=MSO_ANCHOR.TOP, mgl=0.04, mgt=0.01):
    tb = shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(mgl); tf.margin_right = Inches(mgl)
    tf.margin_top = Inches(mgt); tf.margin_bottom = Inches(mgt)
    return tf

def chipbox(shapes, x, y, w, h, parts, fill=WHITE, line=BOXLINE, lw=0.9, size=9,
            round_=0.12, bold=False, color=INK):
    """小节点：居中文字的紧凑框"""
    shp = box(shapes, x, y, w, h, fill=fill, line=line, lw=lw, round_=round_)
    tfc = shp.text_frame
    tfc.word_wrap = False; tfc.vertical_anchor = MSO_ANCHOR.MIDDLE
    tfc.margin_left = Inches(0.02); tfc.margin_right = Inches(0.02)
    tfc.margin_top = Inches(0); tfc.margin_bottom = Inches(0)
    p = add_para(tfc, first=True, align=PP_ALIGN.CENTER, line=1.0)
    rich(p, parts, size=size, color=color, bold=bold)
    return shp

def line_seg(shapes, x1, y1, x2, y2, color=LINEC, w=1.0, head=False, dash=None):
    conn = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    conn.line.color.rgb = color; conn.line.width = Pt(w)
    if dash: _set_dash(conn, dash)
    conn.shadow.inherit = False
    if head:
        ln = conn.line._get_or_add_ln()
        tail = ln.makeelement(qn('a:tailEnd'), {'type': 'triangle', 'w': 'med', 'len': 'med'})
        ln.append(tail)
    return conn

def dot(shapes, cx, cy, d=0.10, color=LINEC, line=None, lw=1.0):
    shp = shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx - d/2), Inches(cy - d/2), Inches(d), Inches(d))
    if color is None:
        shp.fill.background()
    else:
        shp.fill.solid(); shp.fill.fore_color.rgb = color
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line; shp.line.width = Pt(lw)
    shp.shadow.inherit = False
    return shp

def right_arrow_small(shapes, x, cy, w=0.22, h=0.14, color=ARROWC):
    shp = shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(cy - h/2), Inches(w), Inches(h))
    shp.adjustments[0] = 0.60; shp.adjustments[1] = 0.42
    shp.fill.solid(); shp.fill.fore_color.rgb = color
    shp.line.fill.background(); shp.shadow.inherit = False
    return shp

def section_header(shapes, x, y, num, text, note=None, note_w=7.2, rule=True):
    tf = txbox(shapes, x, y, 4.2, 0.24, MSO_ANCHOR.MIDDLE, mgl=0.02)
    p = add_para(tf, first=True, line=1.0)
    rich(p, [T(num + "  ", dict(size=9.5, bold=True, color=GRAY)),
             T(text, dict(size=10.5, bold=True, color=PRIMARY))], size=10.5)
    hdr_w = 0.40 + len(text) * 0.155 + 0.22
    if note:
        tf = txbox(shapes, x + hdr_w + 0.12, y, note_w, 0.24, MSO_ANCHOR.MIDDLE, mgl=0.02)
        p = add_para(tf, first=True, line=1.0)
        rich(p, note, size=8.5, color=GRAY)
    else:
        line_seg(shapes, x + hdr_w + 0.1, y + 0.12, 12.93, y + 0.12, color=HAIR, w=0.75)

def bar(shapes, x, base_y, w, h, color):
    shp = shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(base_y - h), Inches(w), Inches(h))
    shp.fill.solid(); shp.fill.fore_color.rgb = color
    shp.line.fill.background(); shp.shadow.inherit = False
    return shp

# ---------------------------------------------------------------- document
prs = Presentation()
prs.slide_width = Emu(12192000)
prs.slide_height = Emu(6858000)
slide = prs.slides.add_slide(prs.slide_layouts[6])
S = slide.shapes

LX, RX = 0.45, 12.93
CW = RX - LX
G3W, G3GAP = 4.00, 0.24
GX = [LX, LX + G3W + G3GAP, LX + 2 * (G3W + G3GAP)]

# ================================================================ 标题
tf = txbox(S, LX, 0.04, CW, 0.46, MSO_ANCHOR.MIDDLE)
p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
rich(p, [T("图 X　本文研究问题、实验设计与 RMU 逐层诊断框架", dict(size=15.5, bold=True, color=PRIMARY))], size=15.5)
p = add_para(tf, align=PP_ALIGN.CENTER, line=1.0, before=1)
rich(p, [T("对应论文第 4.1 节 ｜ CIFAR-10 · 6 层 Pre-LN ViT · 3 随机种子", dict(size=8.5, color=GRAY))], size=8.5)

# ================================================================ A 研究动机（极简视觉化）
AY = 0.60
# --- seg1 已有研究关键词
tf = txbox(S, LX, AY + 0.06, 2.30, 0.70, MSO_ANCHOR.TOP, mgl=0.02)
p = add_para(tf, first=True, line=1.0)
rich(p, [T("已有研究", dict(size=9.5, bold=True, color=PRIMARY))], size=9.5)
p = add_para(tf, line=1.15, before=2)
rich(p, [T("优化 · 信息传递", dict(size=8.5, color=GRAY))], size=8.5)
p = add_para(tf, line=1.15)
rich(p, [T("路径集成 · 残差流结构", dict(size=8.5, color=GRAY))], size=8.5)
right_arrow_small(S, 2.88, AY + 0.38)

# --- seg2 残差更新示意
b1x = 3.18
chipbox(S, b1x, AY + 0.16, 0.55, 0.34,
        [M("x", dict(size=9.5, italic=True)), SUB("l", dict(size=9.5))], lw=1.0)
line_seg(S, b1x + 0.62, AY + 0.33, b1x + 2.02, AY + 0.33, color=LINEC, w=1.4, head=True)
tf = txbox(S, b1x + 0.62, AY + 0.06, 1.40, 0.18, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
rich(p, [T("残差 Block", dict(size=8, color=GRAY))], size=8)
chipbox(S, b1x + 2.10, AY + 0.16, 0.72, 0.34,
        [M("x", dict(size=9.5, italic=True)), SUB("l+1", dict(size=9.5))], lw=1.0)
tf = txbox(S, b1x, AY + 0.54, 2.90, 0.22, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
rich(p, [T("更新  ", dict(size=8.5, color=GRAY)),
         M("Δx", dict(size=9, italic=True)), SUB("l", dict(size=9)),
         T(" = ", dict(size=9)), M("x", dict(size=9)), SUB("l+1", dict(size=9)),
         T(" − ", dict(size=9)), M("x", dict(size=9)), SUB("l", dict(size=9))], size=9)
right_arrow_small(S, 6.24, AY + 0.38)

# --- seg3 幅度≈ 增益≠
b2x = 6.56
# 上行：两个相近的更新 Δ（B4 vs B5）
line_seg(S, b2x + 0.10, AY + 0.20, b2x + 0.55, AY + 0.20, color=A_BLUE, w=2.2, head=True)
tf = txbox(S, b2x + 0.55, AY + 0.09, 0.32, 0.16, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tf, first=True, line=1.0)
rich(p, [M("Δ", dict(size=8, italic=True)), SUB("4", dict(size=8))], size=8)
tf = txbox(S, b2x + 0.84, AY + 0.10, 0.24, 0.20, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
rich(p, [T("≈", dict(size=10, bold=True, color=GRAY))], size=10)
line_seg(S, b2x + 1.10, AY + 0.20, b2x + 1.55, AY + 0.20, color=A_BLUE, w=2.2, head=True)
tf = txbox(S, b2x + 1.55, AY + 0.09, 0.32, 0.16, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tf, first=True, line=1.0)
rich(p, [M("Δ", dict(size=8, italic=True)), SUB("5", dict(size=8))], size=8)
# 下行：两个不等的增益小柱（与上方 Δ 箭头一一对应）
bar(S, b2x + 0.18, AY + 0.68, 0.20, 0.30, B_TEAL)
bar(S, b2x + 1.22, AY + 0.68, 0.20, 0.10, B_TEAL)
tf = txbox(S, b2x + 0.70, AY + 0.36, 0.36, 0.34, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
rich(p, [T("≠", dict(size=13, bold=True, color=INK))], size=13)
tf = txbox(S, b2x + 0.10, AY + 0.70, 2.35, 0.16, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
rich(p, [T("幅度相近，增益可差数倍", dict(size=8, color=GRAY))], size=8)
right_arrow_small(S, 8.90, AY + 0.38)

# --- seg4 局部 ≠ 全局
b3x = 9.22
# 局部：单个 block + probe
chipbox(S, b3x, AY + 0.10, 0.62, 0.26, [T("Block ", dict(size=8)),
                                         M("ℓ", dict(size=8, italic=True))], fill=A_FILL, line=A_BLUE, lw=1.0)
line_seg(S, b3x + 0.68, AY + 0.23, b3x + 1.02, AY + 0.23, color=B_TEAL, w=1.2, head=True)
bar(S, b3x + 1.08, AY + 0.30, 0.18, 0.24, B_TEAL)
tf = txbox(S, b3x + 1.30, AY + 0.12, 0.85, 0.24, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tf, first=True, line=1.0)
rich(p, [T("局部 Probe", dict(size=8, color=GRAY))], size=8)
# 全局：链 + 跳层（间距放大，虚线 U 形绕行）
dots_y = AY + 0.54
dot_sp = 0.155
for k in range(6):
    dx_ = b3x + 0.06 + k * dot_sp
    if k == 2:
        dot(S, dx_, dots_y, d=0.10, color=None, line=C_ORANGE, lw=1.2)
    else:
        dot(S, dx_, dots_y, d=0.10, color=LINEC)
for k in range(5):
    if k == 1:   # 1→2、2→3 由绕行虚线代替
        continue
    line_seg(S, b3x + 0.06 + k * dot_sp + 0.055, dots_y,
             b3x + 0.06 + (k+1) * dot_sp - 0.055, dots_y, color=LINEC, w=0.9)
# 跳层虚线绕行：从第2点上方绕过第3点到第4点
bx1 = b3x + 0.06 + 1 * dot_sp
bx2 = b3x + 0.06 + 3 * dot_sp
line_seg(S, bx1, dots_y - 0.065, bx1, dots_y - 0.19, color=C_ORANGE, w=1.0, dash='dash')
line_seg(S, bx1, dots_y - 0.19, bx2, dots_y - 0.19, color=C_ORANGE, w=1.0, dash='dash')
line_seg(S, bx2, dots_y - 0.19, bx2, dots_y - 0.065, color=C_ORANGE, w=1.0, dash='dash', head=True)
line_seg(S, b3x + 0.92, dots_y, b3x + 1.12, dots_y, color=C_ORANGE, w=1.2, head=True)
bar(S, b3x + 1.18, dots_y + 0.05, 0.18, 0.08, C_ORANGE)
tf = txbox(S, b3x + 1.40, dots_y - 0.12, 0.90, 0.24, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tf, first=True, line=1.0)
rich(p, [T("全局跳层", dict(size=8, color=GRAY))], size=8)
tf = txbox(S, b3x + 2.32, AY + 0.14, 0.35, 0.44, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
rich(p, [T("≠", dict(size=13, bold=True, color=INK))], size=13)

# --- 研究目标行
tf = txbox(S, LX, AY + 0.86, CW, 0.24, MSO_ANCHOR.MIDDLE, mgl=0.02)
p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
rich(p, [T("研究目标：", dict(size=10.5, bold=True, color=PRIMARY)),
         T("逐层诊断残差更新及其任务相关作用", dict(size=10.5, bold=True, color=INK))], size=10.5)

# ================================================================ B 模型结构
section_header(S, LX, 1.68, "01", "实验对象与模型",
    note=[T("Pre-LN ｜ 6 Blocks ｜ dim 128 · 4 Heads · MLP 512", {})], note_w=7.2, rule=False)

# --- 整网水平链
CHY, CHH = 1.96, 0.44
chain_defs = [
    ([T("输入图像", dict(size=8, bold=True))], [T("32×32", dict(size=7.5, color=GRAY))], 0.82),
    ([T("Patch Embed", dict(size=8, bold=True))], [T("4×4", dict(size=7.5, color=GRAY))], 0.98),
    ([T("CLS + 64 Patches", dict(size=8, bold=True))], [T("65 tokens", dict(size=7.5, color=GRAY))], 1.28),
    ([T("Block 0", dict(size=8, bold=True))], None, 0.60),
    ([T("Block 1", dict(size=8, bold=True))], None, 0.60),
    ([T("Block 2", dict(size=8, bold=True))], None, 0.60),
    ([T("Block 3", dict(size=8, bold=True))], None, 0.60),
    ([T("Block 4", dict(size=8, bold=True))], None, 0.60),
    ([T("Block 5", dict(size=8, bold=True))], None, 0.60),
    ([T("Final LN", dict(size=8, bold=True))], None, 0.62),
    ([T("Linear Head", dict(size=8, bold=True))], None, 0.88),
    ([T("10 类输出", dict(size=8, bold=True))], [T("CIFAR-10", dict(size=7.5, color=GRAY))], 0.78),
]
tot = sum(w for _, _, w in chain_defs) + 11 * 0.12
cxx = LX + (CW - tot) / 2
blk_first_x, blk_last_x = None, None
for i, (main, sub, w_) in enumerate(chain_defs):
    is_blk = main[0][0].startswith("Block")
    if is_blk:
        if blk_first_x is None: blk_first_x = cxx
        blk_last_x = cxx + w_
        shp = box(S, cxx, CHY, w_, CHH, fill=ELEM_BG, line=PRIMARY, lw=1.0, round_=0.14)
    else:
        shp = box(S, cxx, CHY, w_, CHH, fill=WHITE, line=BOXLINE, lw=0.9, round_=0.14)
    tfc = shp.text_frame
    tfc.word_wrap = True; tfc.vertical_anchor = MSO_ANCHOR.MIDDLE
    tfc.margin_left = Inches(0.01); tfc.margin_right = Inches(0.01)
    tfc.margin_top = Inches(0); tfc.margin_bottom = Inches(0)
    p = add_para(tfc, first=True, align=PP_ALIGN.CENTER, line=1.0)
    rich(p, main, size=8)
    if sub:
        p = add_para(tfc, align=PP_ALIGN.CENTER, line=1.0)
        rich(p, sub, size=7.5)
    if i < len(chain_defs) - 1:
        line_seg(S, cxx + w_ + 0.015, CHY + CHH/2, cxx + w_ + 0.105, CHY + CHH/2,
                 color=ARROWC, w=1.1, head=True)
    cxx += w_ + 0.12

# 括号：逐层诊断对象
br_y = CHY + CHH + 0.07
line_seg(S, blk_first_x, br_y, blk_last_x, br_y, color=PRIMARY, w=1.1)
line_seg(S, blk_first_x, br_y - 0.05, blk_first_x, br_y, color=PRIMARY, w=1.1)
line_seg(S, blk_last_x, br_y - 0.05, blk_last_x, br_y, color=PRIMARY, w=1.1)
tf = txbox(S, blk_first_x, br_y + 0.01, blk_last_x - blk_first_x, 0.18, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
rich(p, [T("逐层诊断对象（Block0–Block5）", dict(size=8.5, bold=True, color=PRIMARY))], size=8.5)

# --- 展开 Pre-LN Transformer Block
gstart, gtot = LX + 2.0, 8.6
dy, dEh = 2.98, 0.50
elems = [("xl", 0.52), ("LN", 0.62), ("MSA", 1.70), ("add", 0.30),
         ("LN", 0.62), ("MLP", 1.70), ("add", 0.30), ("xl1", 0.62)]
gaw = (gtot - sum(w for _, w in elems)) / 7
pos = []
xx = gstart
for name, w_ in elems:
    pos.append((name, xx, w_)); xx += w_ + gaw
dcy = dy + dEh / 2

def ex(name, idx=0):
    return [q for q in pos if q[0] == name][idx]

for name, x0, w_ in pos:
    if name == "add":
        dot(S, x0 + w_/2, dcy, d=0.32, color=INK)
        tfc = txbox(S, x0 + w_/2 - 0.14, dcy - 0.125, 0.28, 0.25, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
        p = add_para(tfc, first=True, align=PP_ALIGN.CENTER, line=1.0)
        rich(p, [T("+", dict(size=14, bold=True, color=WHITE))], size=14)
    else:
        lab = {"xl": [M("x", dict(size=11, italic=True)), SUB("l", dict(size=11))],
               "xl1": [M("x", dict(size=11, italic=True)), SUB("l+1", dict(size=11))],
               "LN": [T("LN", dict(size=9.5, bold=True))],
               "MSA": [T("Multi-Head", dict(size=8.5, bold=True))],
               "MLP": [T("MLP", dict(size=10, bold=True))]}[name]
        fillc = LN_BG if name == "LN" else (ELEM_BG if name in ("MSA", "MLP") else WHITE)
        shp = box(S, x0, dy, w_, dEh, fill=fillc, line=PRIMARY, lw=1.0, round_=0.10)
        tfc = shp.text_frame
        tfc.word_wrap = True; tfc.vertical_anchor = MSO_ANCHOR.MIDDLE
        tfc.margin_left = Inches(0.02); tfc.margin_right = Inches(0.02)
        tfc.margin_top = Inches(0); tfc.margin_bottom = Inches(0)
        p = add_para(tfc, first=True, align=PP_ALIGN.CENTER, line=0.95)
        rich(p, lab, size=9)
        if name == "MSA":
            p = add_para(tfc, align=PP_ALIGN.CENTER, line=0.95)
            rich(p, [T("Self-Attention", dict(size=8.5, bold=True))], size=8.5)

for i in range(len(pos) - 1):
    _, x0, w_ = pos[i]
    _, nx0, _ = pos[i + 1]
    line_seg(S, x0 + w_ + 0.02, dcy, nx0 - 0.02, dcy, color=LINEC, w=1.1, head=True)

_, axl, axlw = ex("xl", 0)
_, aad1, aad1w = ex("add", 0)
_, aad2, aad2w = ex("add", 1)
add1_cx, add2_cx = aad1 + aad1w/2, aad2 + aad2w/2
xl_cx = axl + axlw/2
b1y, b2y = dy + dEh + 0.22, dy + dEh + 0.40
# 恒等路径①
line_seg(S, xl_cx, dy + dEh + 0.01, xl_cx, b1y, color=LINEC, w=1.1)
line_seg(S, xl_cx, b1y, add1_cx, b1y, color=LINEC, w=1.1)
line_seg(S, add1_cx, b1y, add1_cx, dy + dEh + 0.02, color=LINEC, w=1.1, head=True)
# 恒等路径②
brx = aad1 + aad1w + gaw * 0.5
dot(S, brx, dcy, d=0.055)
line_seg(S, brx, dcy + 0.03, brx, b2y, color=LINEC, w=1.1)
line_seg(S, brx, b2y, add2_cx, b2y, color=LINEC, w=1.1)
line_seg(S, add2_cx, b2y, add2_cx, dy + dEh + 0.02, color=LINEC, w=1.1, head=True)
tfz = txbox(S, brx + 0.05, dy + dEh + 0.01, 0.36, 0.14, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tfz, first=True, align=PP_ALIGN.LEFT, line=1.0)
rich(p, [M("z", dict(size=9.5, italic=True)), SUB("l", dict(size=9.5))], size=9.5)
tfl = txbox(S, xl_cx + 0.09, b1y - 0.13, 1.75, 0.14, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tfl, first=True, line=1.0)
rich(p, [T("恒等路径①（不经过 LN）", dict(size=8, color=GRAY))], size=8)
tfl2 = txbox(S, brx + 0.06, b2y - 0.13, 0.95, 0.14, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tfl2, first=True, line=1.0)
rich(p, [T("恒等路径②", dict(size=8, color=GRAY))], size=8)
tfz2 = txbox(S, gstart + gtot + 0.10, dy + 0.10, 2.13, 0.34, MSO_ANCHOR.MIDDLE, mgl=0.02)
p = add_para(tfz2, first=True, line=1.12)
rich(p, [T("LN 在残差分支内部\n", dict(size=8.5, color=GRAY))], size=8.5)
p = add_para(tfz2, line=1.12)
rich(p, [T("恒等路径不经过 LN", dict(size=8.5, color=GRAY))], size=8.5)

# ================================================================ C RMU 三维诊断
section_header(S, LX, 4.14, "02", "RMU 三维逐层诊断",
    note=[T("输入：Frozen ViT（参数冻结）→ 对 Block0–Block5 逐层分析", {})], note_w=7.0, rule=False)

PY, PH = 4.42, 1.42
acc = [A_BLUE, B_TEAL, C_ORANGE]
fills = [A_FILL, B_FILL, C_FILL]
heads = [
    ("A", "残差更新幅度", "Residual Update Magnitude"),
    ("B", "局部 Probe 增益", "Local Probe Gain"),
    ("C", "全局推理依赖性", "Global Inference Dependence"),
]
formulas = [
    [M("R", dict(size=11)), SUB("l", dict(size=11)),
     T(" = ‖", dict(size=11, font=MATH)),
     M("x", dict(size=11)), SUB("l+1", dict(size=11)), T(" − ", dict(size=11)),
     M("x", dict(size=11)), SUB("l", dict(size=11)),
     T("‖", dict(size=11, font=MATH)), SUB("2", dict(size=11)),
     T(" / ‖", dict(size=11, font=MATH)),
     M("x", dict(size=11)), SUB("l", dict(size=11)),
     T("‖", dict(size=11, font=MATH)), SUB("2", dict(size=11))],
    [M("U", dict(size=11)), SUB("l", dict(size=11)), SUP("local", dict(size=11)),
     T(" = CE", dict(size=11)), SUB("l", dict(size=11)), SUP("in", dict(size=11)),
     T(" − CE", dict(size=11)), SUB("l", dict(size=11)), SUP("out", dict(size=11))],
    [M("U", dict(size=11)), SUB("l", dict(size=11)), SUP("global", dict(size=11)),
     T(" = CE", dict(size=11)), SUB("l", dict(size=11)), SUP("skip", dict(size=11)),
     T(" − CE", dict(size=11)), SUP("full", dict(size=11))],
]
meanings = [
    [T("衡量表示变化的规模", dict(size=8.5, color=GRAY))],
    [T("衡量局部线性可读出能力（Probe 独立训练，主干冻结）", dict(size=8.5, color=GRAY))],
    [T("衡量整体推理依赖（跳层改变后续 Block 输入）", dict(size=8.5, color=GRAY))],
]
for i in range(3):
    x = GX[i]
    box(S, x, PY, G3W, PH, fill=fills[i], line=acc[i], lw=1.0)
    badge = box(S, x + 0.10, PY + 0.07, 0.24, 0.24, fill=acc[i], line=None, round_=0.18)
    tfb = badge.text_frame
    tfb.word_wrap = False; tfb.vertical_anchor = MSO_ANCHOR.MIDDLE
    tfb.margin_left = Inches(0); tfb.margin_right = Inches(0)
    tfb.margin_top = Inches(0); tfb.margin_bottom = Inches(0)
    p = add_para(tfb, first=True, align=PP_ALIGN.CENTER, line=1.0)
    rich(p, [T(heads[i][0], dict(size=10.5, bold=True, color=WHITE))], size=10.5)
    tf = txbox(S, x + 0.40, PY + 0.07, G3W - 0.44, 0.24, MSO_ANCHOR.MIDDLE, mgl=0.02)
    p = add_para(tf, first=True, line=1.0)
    rich(p, [T(heads[i][1], dict(size=10, bold=True, color=INK)),
             T("  " + heads[i][2], dict(size=7, color=GRAY))], size=10)
    # ---- 分支示意图
    ix, iy = x + 0.18, PY + 0.36
    if i == 0:
        chipbox(S, ix, iy, 0.50, 0.28, [M("x", dict(size=8.5, italic=True)), SUB("l", dict(size=8.5))],
                lw=0.9, round_=0.12)
        line_seg(S, ix + 0.56, iy + 0.14, ix + 1.66, iy + 0.14, color=A_BLUE, w=2.4, head=True)
        tf = txbox(S, ix + 0.56, iy + 0.14, 1.10, 0.16, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
        p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
        rich(p, [M("Δx", dict(size=8, italic=True, color=A_BLUE)), SUB("l", dict(size=8, color=A_BLUE))],
             size=8, color=A_BLUE)
        chipbox(S, ix + 1.72, iy, 0.66, 0.28,
                [M("x", dict(size=8.5, italic=True)), SUB("l+1", dict(size=8.5))], lw=0.9, round_=0.12)
        tf = txbox(S, ix + 2.46, iy - 0.01, 1.30, 0.32, MSO_ANCHOR.MIDDLE, mgl=0.02)
        p = add_para(tf, first=True, line=1.15)
        rich(p, [T("‖Δ‖ 越大\n", dict(size=8, color=GRAY))], size=8)
        p = add_para(tf, line=1.15)
        rich(p, [T("变化越大", dict(size=8, color=GRAY))], size=8)
    elif i == 1:
        rows = [
            ([M("x", dict(size=8, italic=True)), SUB("l", dict(size=8)),
              T(" CLS", dict(size=8))], "CE", SUPF := "in", B_TEAL),
            ([M("x", dict(size=8, italic=True)), SUB("l+1", dict(size=8)),
              T(" CLS", dict(size=8))], "CE", "out", B_TEAL),
        ]
        for r, (feat, ce, sup_, cbar) in enumerate(rows):
            ry = iy + r * 0.34
            chipbox(S, ix, ry, 1.00, 0.24, feat, lw=0.9, round_=0.14)
            line_seg(S, ix + 1.04, ry + 0.12, ix + 1.24, ry + 0.12, color=GRAY, w=1.0, head=True)
            chipbox(S, ix + 1.28, ry, 0.78, 0.24, [T("Linear Probe", dict(size=7.5))],
                    fill=WHITE, line=B_TEAL, lw=1.0, round_=0.14)
            line_seg(S, ix + 2.10, ry + 0.12, ix + 2.30, ry + 0.12, color=GRAY, w=1.0, head=True)
            chipbox(S, ix + 2.34, ry, 0.62, 0.24,
                    [T(ce, dict(size=8)), SUB("l", dict(size=8)), SUP(sup_, dict(size=8))],
                    fill=B_FILL, line=B_TEAL, lw=0.9, round_=0.14)
            if r == 0:
                tf = txbox(S, ix + 3.00, ry, 0.85, 0.24, MSO_ANCHOR.MIDDLE, mgl=0.02)
                p = add_para(tf, first=True, line=1.0)
                rich(p, [T("输入侧", dict(size=7.5, color=GRAY))], size=7.5)
            else:
                tf = txbox(S, ix + 3.00, ry, 0.85, 0.24, MSO_ANCHOR.MIDDLE, mgl=0.02)
                p = add_para(tf, first=True, line=1.0)
                rich(p, [T("输出侧", dict(size=7.5, color=GRAY))], size=7.5)
    else:
        rows = [("full", False), ("skip", True)]
        for r, (lab, skip) in enumerate(rows):
            ry = iy + r * 0.34
            tf = txbox(S, ix, ry, 0.52, 0.24, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
            p = add_para(tf, first=True, line=1.0)
            rich(p, [T(lab, dict(size=7.5, italic=True, color=GRAY))], size=7.5)
            base_x = ix + 0.55
            for k in range(6):
                dx_ = base_x + k * 0.155
                if skip and k == 2:
                    dot(S, dx_, ry + 0.12, d=0.11, color=None, line=C_ORANGE, lw=1.2)
                else:
                    dot(S, dx_, ry + 0.12, d=0.11, color=PRIMARY)
                if k < 5 and not (skip and k in (1, 2)):
                    line_seg(S, dx_ + 0.055, ry + 0.12, base_x + (k+1) * 0.155 - 0.055,
                             ry + 0.12, color=PRIMARY, w=1.0)
            if skip:
                # 虚线绕过第 3 个块：从第 2 点上方到第 4 点上方
                bx1 = base_x + 1 * 0.155
                bx2 = base_x + 3 * 0.155
                line_seg(S, bx1, ry + 0.12 - 0.065, bx1, ry + 0.12 - 0.20,
                         color=C_ORANGE, w=1.0, dash='dash')
                line_seg(S, bx1, ry + 0.12 - 0.20, bx2, ry + 0.12 - 0.20,
                         color=C_ORANGE, w=1.0, dash='dash')
                line_seg(S, bx2, ry + 0.12 - 0.20, bx2, ry + 0.12 - 0.065,
                         color=C_ORANGE, w=1.0, dash='dash',
                         head=True)
            line_seg(S, base_x + 5 * 0.155 + 0.06, ry + 0.12, base_x + 5 * 0.155 + 0.24,
                     ry + 0.12, color=PRIMARY, w=1.0, head=True)
            chipbox(S, base_x + 5 * 0.155 + 0.28, ry, 0.52, 0.24,
                    [T("Head", dict(size=7.5))], lw=0.9, round_=0.14)
        tf = txbox(S, ix + 2.22, iy + 0.22, 0.80, 0.24, MSO_ANCHOR.MIDDLE, mgl=0.02)
        p = add_para(tf, first=True, line=1.0)
        rich(p, [T("不重训练", dict(size=7.5, color=GRAY))], size=7.5)
    # 公式
    tf = txbox(S, x + 0.14, PY + 1.00, G3W - 0.20, 0.24, MSO_ANCHOR.MIDDLE, mgl=0.02)
    p = add_para(tf, first=True, line=1.0)
    rich(p, formulas[i], size=11, color=INK)
    # 含义
    tf = txbox(S, x + 0.14, PY + 1.22, G3W - 0.20, 0.18, MSO_ANCHOR.MIDDLE, mgl=0.02)
    p = add_para(tf, first=True, line=1.0)
    rich(p, meanings[i], size=8.5)

# 汇聚 + 汇总带
sum_y = PY + PH + 0.10
for i in range(3):
    cx_ = GX[i] + G3W / 2
    line_seg(S, cx_, PY + PH + 0.01, cx_, sum_y - 0.02, color=ARROWC, w=1.2, head=True)
box(S, LX, sum_y, CW, 0.26, fill=BAND, line=BANDLINE, lw=0.75)
tf = txbox(S, LX, sum_y, CW, 0.26, MSO_ANCHOR.MIDDLE, mgl=0.06)
p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
rich(p, [T("Layer-wise RMU Analysis", dict(size=9.5, bold=True, color=PRIMARY)),
         T("　·　更新幅度 / 局部可读出 / 全局推理依赖　·　互补，不可相互替代",
           dict(size=9, color=INK))], size=9.5)

# ================================================================ D 关键结果（小图表）
section_header(S, LX, 6.28, "03", "关键结果",
    note=[T("3 种子均值，数据取自论文表 3 / 图 4–5　·　补充：Block0 相对幅度 6.07（其余 0.52–0.87），部分源于其输入 CLS 范数较小（≈1.34）", {})],
    note_w=9.0, rule=False)
DY, DH = 6.54, 0.74          # 图表区 6.54–7.28
plot_base = DY + 0.58        # 基线

# ---- 图 1：幅度相近 ≠ 增益相近
c1x = GX[0]
tf = txbox(S, c1x, DY, G3W, 0.20, MSO_ANCHOR.MIDDLE, mgl=0.02)
p = add_para(tf, first=True, line=1.0)
rich(p, [T("幅度相近 ≠ 增益相近（≈3.1×）", dict(size=9.5, bold=True, color=INK)),
         T("  (柱高按组内最大值归一)", dict(size=7, color=GRAY))], size=9.5)
g1 = [("0.52", 0.52/0.57), ("0.57", 1.0)]
g2 = [("0.100", 1.0), ("0.032", 0.032)]
barxs = [c1x + 0.55, c1x + 0.82, c1x + 1.95, c1x + 2.22]
for (val, frac), bx, c in zip(g1 + g2, barxs[:2] + barxs[2:], [A_BLUE]*2 + [B_TEAL]*2):
    bh = max(frac * 0.30, 0.022)
    bar(S, bx, plot_base, 0.22, bh, c)
    tf = txbox(S, bx - 0.10, plot_base - bh - 0.15, 0.42, 0.14, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
    p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
    rich(p, [T(val, dict(size=7, bold=True, color=c))], size=7)
    tf = txbox(S, bx - 0.10, plot_base + 0.01, 0.42, 0.13, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
    p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
    rich(p, [T("B4" if bx in (barxs[0], barxs[2]) else "B5", dict(size=7, color=GRAY))], size=7)
line_seg(S, c1x + 0.45, plot_base, c1x + 3.10, plot_base, color=HAIR, w=0.9)
tf = txbox(S, c1x + 0.02, DY + 0.42, 0.50, 0.15, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tf, first=True, align=PP_ALIGN.RIGHT, line=1.0)
rich(p, [T("幅度 R", dict(size=7.5, bold=True, color=A_BLUE))], size=7.5)
tf = txbox(S, c1x + 1.06, DY + 0.42, 0.85, 0.15, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
p = add_para(tf, first=True, align=PP_ALIGN.RIGHT, line=1.0)
rich(p, [T("Probe 增益", dict(size=7.5, bold=True, color=B_TEAL))], size=7.5)

# ---- 图 2：跳层敏感性
c2x = GX[1]
tf = txbox(S, c2x, DY, G3W, 0.20, MSO_ANCHOR.MIDDLE, mgl=0.02)
p = add_para(tf, first=True, line=1.0)
rich(p, [T("跳过任一 Block 均使验证 CE 上升", dict(size=9.5, bold=True, color=INK)),
         T("  ΔCE = CE", dict(size=7, color=GRAY)), SUB("l", dict(size=7, color=GRAY)),
         SUP("skip", dict(size=7, color=GRAY)),
         T(" − CE", dict(size=7, color=GRAY)), SUP("full", dict(size=7, color=GRAY))],
     size=9.5)
vals2 = [3.23, 0.99, 0.43, 0.30, 0.27, 0.14]
for k, v in enumerate(vals2):
    bx = c2x + 0.40 + k * 0.40
    bh = max(v / 3.23 * 0.30, 0.02)
    bar(S, bx, plot_base, 0.24, bh, C_ORANGE)
    tf = txbox(S, bx - 0.09, plot_base - bh - 0.15, 0.42, 0.14, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
    p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
    rich(p, [T(f"{v:.2f}", dict(size=7, bold=True, color=C_ORANGE))], size=7)
    tf = txbox(S, bx - 0.09, plot_base + 0.01, 0.42, 0.13, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
    p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
    rich(p, [T(f"B{k}", dict(size=7, color=GRAY))], size=7)
line_seg(S, c2x + 0.30, plot_base, c2x + 3.30, plot_base, color=HAIR, w=0.9)

# ---- 图 3：排序一致
c3x = GX[2]
tf = txbox(S, c3x, DY, G3W, 0.20, MSO_ANCHOR.MIDDLE, mgl=0.02)
p = add_para(tf, first=True, line=1.0)
rich(p, [T("排序一致，含义不同", dict(size=9.5, bold=True, color=INK))], size=9.5)
u_loc = [0.764, 0.320, 0.241, 0.158, 0.100, 0.032]
u_glb = vals2
for r, (vals, c, lab) in enumerate([(u_loc, B_TEAL, "Local"), (u_glb, C_ORANGE, "Global")]):
    ry = DY + 0.30 + r * 0.20
    mx = max(vals)
    tf = txbox(S, c3x + 0.02, ry, 0.55, 0.15, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
    p = add_para(tf, first=True, line=1.0)
    rich(p, [T(lab, dict(size=7.5, bold=True, color=c))], size=7.5)
    for k, v in enumerate(vals):
        bx = c3x + 0.62 + k * 0.23
        bh = max(v / mx * 0.155, 0.015)
        bar(S, bx, ry + 0.15, 0.15, bh, c)
line_seg(S, c3x + 0.58, DY + 0.665, c3x + 2.12, DY + 0.665, color=HAIR, w=0.9)
for k in range(6):
    tf = txbox(S, c3x + 0.53 + k * 0.23, DY + 0.67, 0.26, 0.12, MSO_ANCHOR.MIDDLE, mgl=0, mgt=0)
    p = add_para(tf, first=True, align=PP_ALIGN.CENTER, line=1.0)
    rich(p, [T(f"B{k}", dict(size=7, color=GRAY))], size=7)
chip = box(S, c3x + 2.35, DY + 0.28, 1.00, 0.24, fill=BAND, line=BANDLINE, lw=0.75, round_=0.4)
tfc = chip.text_frame
tfc.word_wrap = False; tfc.vertical_anchor = MSO_ANCHOR.MIDDLE
tfc.margin_left = Inches(0.02); tfc.margin_right = Inches(0.02)
tfc.margin_top = Inches(0); tfc.margin_bottom = Inches(0)
p = add_para(tfc, first=True, align=PP_ALIGN.CENTER, line=1.0)
rich(p, [T("ρ = 1.000", dict(size=9, bold=True, color=PRIMARY))], size=9)
tf = txbox(S, c3x + 2.35, DY + 0.55, 1.55, 0.18, MSO_ANCHOR.MIDDLE, mgl=0.02)
p = add_para(tf, first=True, line=1.0)
rich(p, [T("Same ranking ≠ Same meaning", dict(size=7, color=GRAY))], size=7)

# ================================================================ 结论关键词行
tf = txbox(S, LX, 7.32, CW, 0.16, MSO_ANCHOR.MIDDLE, mgl=0.02)
p = add_para(tf, first=True, line=1.0)
rich(p, [T("结论　", dict(size=8.5, bold=True, color=PRIMARY)),
         T("层级差异 · 幅度不能单独代表局部增益 · 局部/全局排序一致但含义不同", dict(size=8.5, color=INK)),
         T("　　边界　", dict(size=8.5, bold=True, color=C_ORANGE)),
         T("逐层诊断框架非独立因果贡献 · 不直接支持剪枝 · 未验证跨架构普适", dict(size=8.5, color=INK))],
     size=8.5)

OUT = r"D:\模式识别与机器基础\期末论文\图X_研究问题与RMU诊断框架_v3.pptx"
prs.save(OUT)
print("saved:", OUT)
