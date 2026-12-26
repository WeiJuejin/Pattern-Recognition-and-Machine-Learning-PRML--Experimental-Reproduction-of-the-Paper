import fs from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";

const SKILL_DIR = "C:/Users/lenovo/.codex/plugins/cache/openai-primary-runtime/presentations/26.1221.11919/skills/presentations";
const ARTIFACT_TOOL_DIR = "C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1221-1159-0_26.1221.1159.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/@oai/artifact-tool";
const { Presentation, PresentationFile, FileBlob } = await import(pathToFileURL(path.join(ARTIFACT_TOOL_DIR, "dist/artifact_tool.mjs")).href);
const { finalizePresentation } = await import(pathToFileURL(path.join(SKILL_DIR, "container_tools/artifact_tool_utils.mjs")).href);

const workspaceDir = path.resolve("D:/模式识别与机器基础/期末论文");
const outDir = path.join(workspaceDir, "rmu-vit-study", "ppt_output");
const buildDir = path.join(workspaceDir, "rmu-vit-study", ".codex-ppt-build");
const renderDir = path.join(buildDir, "renders");
const finalPath = path.join(outDir, "RMU_ViT_研究流程图_v3.pptx");
const candidatePath = path.join(buildDir, "candidate.pptx");
const FONT = "Microsoft YaHei";
const SW = 1600;
const SH = 900;

const C = {
  ink: "#17212B",
  muted: "#5F6B76",
  lightText: "#F8FAFC",
  bg: "#F7F9FC",
  panel: "#FFFFFF",
  line: "#D7E0E8",
  blue: "#2F6B9A",
  blueSoft: "#EAF2F9",
  teal: "#248A7B",
  tealSoft: "#E8F5F1",
  orange: "#C77B35",
  orangeSoft: "#FBF1E6",
  red: "#C9535A",
  redSoft: "#FBECEE",
  purple: "#6C5CA8",
  purpleSoft: "#F0ECF9",
  darkBlue: "#163A5A",
};

const hiddenLine = { style: "solid", fill: "none", width: 0 };

function addText(slide, text, x, y, w, h, opts = {}) {
  const s = slide.shapes.add({
    geometry: "textbox",
    name: opts.name,
    position: { left: x, top: y, width: w, height: h },
    fill: "none",
    line: hiddenLine,
  });
  s.text = text;
  s.text.style = {
    typeface: FONT,
    fontSize: opts.size ?? "18pt",
    color: opts.color ?? C.ink,
    bold: opts.bold ?? false,
    italic: opts.italic ?? false,
    alignment: opts.align ?? "left",
    verticalAlignment: opts.valign ?? "top",
    wrap: "square",
    autoFit: opts.autoFit ?? "shrinkText",
    insets: opts.insets ?? 0,
    lineSpacing: opts.lineSpacing ?? 1.05,
  };
  return s;
}

function addBox(slide, x, y, w, h, opts = {}) {
  const geometry = opts.geometry ?? "roundRect";
  const s = slide.shapes.add({
    geometry,
    name: opts.name,
    position: { left: x, top: y, width: w, height: h },
    fill: opts.fill ?? C.panel,
    line: opts.line ?? { style: "solid", fill: C.line, width: 1.5 },
    ...(geometry === "rect" || geometry === "textbox" || geometry === "roundRect"
      ? { borderRadius: opts.radius ?? "rounded-2xl" }
      : {}),
    shadow: opts.shadow,
  });
  if (opts.text !== undefined) {
    s.text = opts.text;
    s.text.style = {
      typeface: FONT,
      fontSize: opts.size ?? "18pt",
      color: opts.color ?? C.ink,
      bold: opts.bold ?? false,
      alignment: opts.align ?? "center",
      verticalAlignment: opts.valign ?? "middle",
      wrap: "square",
      autoFit: "shrinkText",
      insets: opts.insets ?? 10,
      lineSpacing: 1.0,
    };
  }
  return s;
}

function addRule(slide, x1, y1, x2, y2, opts = {}) {
  const s = slide.shapes.add({
    geometry: "line",
    position: { left: x1, top: y1, width: x2 - x1, height: y2 - y1 },
    fill: "none",
    line: { style: opts.dashed ? "dashed" : "solid", fill: opts.color ?? C.line, width: opts.width ?? 2 },
  });
  return s;
}

function addArrow(slide, x1, y1, x2, y2, opts = {}) {
  return slide.shapes.add({
    geometry: "connector",
    kind: "straight",
    position: { left: x1, top: y1, width: x2 - x1, height: y2 - y1 },
    line: { style: opts.dashed ? "dashed" : "solid", fill: opts.color ?? C.muted, width: opts.width ?? 3 },
    tail: { type: "triangle", width: opts.headWidth ?? "med", length: opts.headLength ?? "med" },
  });
}

function addChevron(slide, x, y, color = C.muted) {
  return slide.shapes.add({
    geometry: "rightArrow",
    position: { left: x, top: y, width: 26, height: 36 },
    fill: color,
    line: hiddenLine,
  });
}

function addPill(slide, text, x, y, w, fill, color, size = "14pt") {
  return addBox(slide, x, y, w, 34, {
    fill,
    line: { style: "solid", fill, width: 1 },
    radius: "rounded-full",
    text,
    size,
    color,
    bold: true,
    insets: 4,
  });
}

function addSectionTitle(slide, num, title, subtitle, y) {
  addText(slide, num, 72, y, 54, 42, { size: "22pt", bold: true, color: C.blue, valign: "middle" });
  addText(slide, title, 132, y, 360, 42, { size: "23pt", bold: true, color: C.ink, valign: "middle" });
  addText(slide, subtitle, 510, y + 4, 1000, 34, { size: "15pt", color: C.muted, valign: "middle" });
  addRule(slide, 72, y + 52, 1528, y + 52, { color: C.line, width: 1.5 });
}

function drawPatchGrid(slide, x, y, cell, rows = 4, cols = 4) {
  const colors = [C.blue, "#6E9FC3", C.teal, "#90C3B9", C.orange, "#D7A16C"];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      addBox(slide, x + c * cell, y + r * cell, cell - 2, cell - 2, {
        geometry: "rect",
        fill: colors[(r * cols + c) % colors.length],
        line: { style: "solid", fill: "#FFFFFF", width: 1 },
        radius: 2,
      });
    }
  }
}

function drawMiniBars(slide, x, y, w, h, values, colors, opts = {}) {
  const max = Math.max(...values);
  const gap = opts.gap ?? 7;
  const barW = (w - gap * (values.length - 1)) / values.length;
  addRule(slide, x, y + h, x + w, y + h, { color: opts.axis ?? C.line, width: 1.5 });
  values.forEach((v, i) => {
    const bh = Math.max(4, (v / max) * (h - 10));
    addBox(slide, x + i * (barW + gap), y + h - bh, barW, bh, {
      geometry: "rect",
      fill: colors[i] ?? colors[0],
      line: hiddenLine,
      radius: 2,
    });
  });
}

function drawTrend(slide, x, y, w, h, vals, color, opts = {}) {
  const max = Math.max(...vals), min = Math.min(...vals);
  const sx = w / (vals.length - 1);
  const sy = (v) => y + h - ((v - min) / Math.max(0.0001, max - min)) * h;
  for (let i = 0; i < vals.length - 1; i++) {
    addRule(slide, x + i * sx, sy(vals[i]), x + (i + 1) * sx, sy(vals[i + 1]), { color, width: opts.width ?? 4 });
  }
  vals.forEach((v, i) => {
    addBox(slide, x + i * sx - 6, sy(v) - 6, 12, 12, { geometry: "ellipse", fill: color, line: hiddenLine });
  });
}

function drawBlockChain(slide, x, y, w, h, labels, active = []) {
  const gap = 12;
  const bw = (w - gap * (labels.length - 1)) / labels.length;
  const boxes = [];
  labels.forEach((label, i) => {
    const b = addBox(slide, x + i * (bw + gap), y, bw, h, {
      fill: active.includes(i) ? C.blueSoft : C.panel,
      line: { style: "solid", fill: active.includes(i) ? C.blue : C.line, width: active.includes(i) ? 2.5 : 1.4 },
      radius: "rounded-lg",
      text: label,
      size: "16pt",
      bold: true,
      color: active.includes(i) ? C.blue : C.ink,
      insets: 4,
    });
    boxes.push(b);
    if (i < labels.length - 1) addChevron(slide, x + i * (bw + gap) + bw + 3, y + h / 2 - 18, C.muted);
  });
  return boxes;
}

function drawMetricIcon(slide, type, x, y, color) {
  if (type === "magnitude") {
    addArrow(slide, x, y + 28, x + 82, y + 28, { color, width: 5 });
    addArrow(slide, x, y + 58, x + 48, y + 58, { color: C.muted, width: 5 });
    addText(slide, "∥Δx∥", x + 90, y + 12, 70, 26, { size: "16pt", bold: true, color, valign: "middle" });
    addText(slide, "变化规模", x + 90, y + 42, 70, 24, { size: "12pt", color: C.muted, valign: "middle" });
  } else if (type === "probe") {
    addRule(slide, x + 8, y + 70, x + 100, y + 70, { color: C.line, width: 2 });
    drawTrend(slide, x + 8, y + 14, 92, 50, [2.3, 1.6, 1.2, 0.9, 0.7], color, { width: 3 });
    addText(slide, "Probe", x + 108, y + 18, 78, 28, { size: "16pt", bold: true, color, valign: "middle" });
    addText(slide, "局部可读出", x + 108, y + 47, 86, 24, { size: "12pt", color: C.muted, valign: "middle" });
  } else {
    const bs = drawBlockChain(slide, x, y + 22, 118, 30, ["0", "1", "2"], [1]);
    addRule(slide, x + 48, y + 10, x + 88, y + 10, { color, width: 3, dashed: true });
    addRule(slide, x + 48, y + 10, x + 48, y + 20, { color, width: 3, dashed: true });
    addRule(slide, x + 88, y + 10, x + 88, y + 20, { color, width: 3, dashed: true });
    addText(slide, "Skip ℓ", x + 132, y + 18, 86, 28, { size: "16pt", bold: true, color, valign: "middle" });
    addText(slide, "全局依赖", x + 132, y + 47, 86, 24, { size: "12pt", color: C.muted, valign: "middle" });
    bs.forEach((b, i) => { if (i === 1) b.fill = C.orangeSoft; });
  }
}

function drawSlide1(slide) {
  slide.background.fill = C.bg;
  addText(slide, "从“特征变化”到“任务作用”：RMU 逐层诊断研究主线", 72, 36, 1456, 50, { size: "30pt", bold: true, color: C.darkBlue, valign: "middle" });
  addText(slide, "ViT 残差连接的更新幅度是否足以解释分类任务中的层级作用？", 74, 92, 1200, 32, { size: "17pt", color: C.muted, valign: "middle" });
  addPill(slide, "CIFAR-10 · 6 层 Pre-LN ViT · 3 个随机种子", 1128, 90, 400, C.blueSoft, C.blue, "13pt");

  const y = 156, h = 560, gap = 20, x0 = 72, w = 274;
  const cards = [
    { x: x0, fill: C.blueSoft, line: C.blue, n: "01", title: "研究动机", sub: "幅度不等于作用", color: C.blue },
    { x: x0 + (w + gap), fill: C.tealSoft, line: C.teal, n: "02", title: "实验对象", sub: "固定模型、逐层分析", color: C.teal },
    { x: x0 + 2 * (w + gap), fill: C.orangeSoft, line: C.orange, n: "03", title: "RMU 框架", sub: "三种互补视角", color: C.orange },
    { x: x0 + 3 * (w + gap), fill: C.purpleSoft, line: C.purple, n: "04", title: "实验结果", sub: "对比三类层级指标", color: C.purple },
    { x: x0 + 4 * (w + gap), fill: C.redSoft, line: C.red, n: "05", title: "结论", sub: "诊断，不是剪枝判据", color: C.red },
  ];
  cards.forEach((c, idx) => {
    addBox(slide, c.x, y, w, h, { fill: C.panel, line: { style: "solid", fill: c.line, width: 2 }, radius: "rounded-2xl", shadow: "shadow-sm" });
    addBox(slide, c.x, y, w, 68, { geometry: "roundRect", fill: c.fill, line: { style: "solid", fill: c.fill, width: 1 }, radius: "rounded-2xl" });
    addText(slide, c.n, c.x + 18, y + 16, 46, 34, { size: "19pt", bold: true, color: c.line, valign: "middle" });
    addText(slide, c.title, c.x + 68, y + 16, w - 84, 34, { size: "19pt", bold: true, color: C.ink, valign: "middle" });
    addText(slide, c.sub, c.x + 18, y + 83, w - 36, 28, { size: "14pt", color: c.line, bold: true, valign: "middle" });
  });

  // Card 1: same-size updates, different task gain.
  drawMiniBars(slide, x0 + 40, y + 214, 194, 132, [0.78, 0.22], [C.blue, C.orange], { axis: C.line });
  addText(slide, "Δx", x0 + 55, y + 364, 50, 25, { size: "15pt", bold: true, color: C.blue, align: "center", valign: "middle" });
  addText(slide, "任务增益", x0 + 153, y + 364, 76, 25, { size: "13pt", bold: true, color: C.orange, align: "center", valign: "middle" });
  addText(slide, "更新幅度只告诉我们“变了多少”\n不能直接告诉我们“是否有用”", x0 + 24, y + 412, w - 48, 74, { size: "17pt", bold: true, color: C.ink, align: "center", valign: "middle", lineSpacing: 1.12 });
  addPill(slide, "核心问题", x0 + 70, y + 508, 134, C.blueSoft, C.blue, "13pt");

  // Card 2: setup visual.
  drawPatchGrid(slide, x0 + w + gap + 87, y + 162, 22, 4, 4);
  addText(slide, "CIFAR-10", x0 + w + gap + 54, y + 260, 166, 28, { size: "18pt", bold: true, color: C.teal, align: "center", valign: "middle" });
  addArrow(slide, x0 + w + gap + 88, y + 307, x0 + w + gap + 186, y + 307, { color: C.teal, width: 4 });
  addText(slide, "4×4 Patch", x0 + w + gap + 83, y + 319, 108, 24, { size: "13pt", color: C.muted, align: "center", valign: "middle" });
  drawBlockChain(slide, x0 + w + gap + 24, y + 372, 226, 42, ["B0", "B1", "B2", "…", "B5"], [0, 1, 2, 4]);
  addText(slide, "Pre-LN ViT · 128 dim · 4 heads\n6 Blocks · 1.21M 参数", x0 + w + gap + 24, y + 452, 226, 58, { size: "15pt", bold: true, color: C.ink, align: "center", valign: "middle", lineSpacing: 1.1 });
  addPill(slide, "测试准确率 80.63%±0.09%", x0 + w + gap + 31, y + 528, 212, C.tealSoft, C.teal, "12pt");

  // Card 3: three RMU lenses.
  const cx = x0 + 2 * (w + gap);
  const lensY = y + 178;
  [
    ["A", "更新幅度", "变化规模", C.blue, C.blueSoft, "magnitude"],
    ["B", "局部 Probe", "线性可读出", C.teal, C.tealSoft, "probe"],
    ["C", "跳层消融", "全局依赖性", C.orange, C.orangeSoft, "skip"],
  ].forEach((item, i) => {
    const yy = lensY + i * 106;
    addBox(slide, cx + 22, yy, 230, 86, { fill: item[4], line: { style: "solid", fill: item[3], width: 1.5 }, radius: "rounded-xl" });
    addText(slide, item[0], cx + 35, yy + 14, 28, 28, { size: "18pt", bold: true, color: item[3], valign: "middle", align: "center" });
    drawMetricIcon(slide, item[5], cx + 73, yy + 4, item[3]);
  });
  addText(slide, "同一 Block，分别问：\n“改了多少？” “变好了吗？” “模型依赖吗？”", cx + 20, y + 514, 234, 72, { size: "15pt", bold: true, color: C.ink, align: "center", valign: "middle", lineSpacing: 1.12 });

  // Card 4: key result visuals.
  const rx = x0 + 3 * (w + gap);
  addText(slide, "相对更新幅度 R", rx + 18, y + 126, 238, 26, { size: "14pt", bold: true, color: C.blue, align: "center", valign: "middle" });
  drawMiniBars(slide, rx + 38, y + 160, 196, 72, [6.07, 0.87, 0.57, 0.52, 0.52, 0.57], [C.blue, C.blue, C.blue, C.blue, C.blue, C.blue], { axis: C.line, gap: 7 });
  addText(slide, "B0 6.07", rx + 27, y + 242, 78, 22, { size: "12pt", color: C.blue, bold: true, align: "center", valign: "middle" });
  addText(slide, "B1–5 0.52–0.87", rx + 124, y + 242, 124, 22, { size: "11pt", color: C.muted, align: "center", valign: "middle" });
  addText(slide, "局部 Probe 增益", rx + 18, y + 286, 238, 26, { size: "14pt", bold: true, color: C.teal, align: "center", valign: "middle" });
  drawTrend(slide, rx + 42, y + 330, 190, 56, [0.764, 0.320, 0.241, 0.158, 0.100, 0.032], C.teal, { width: 4 });
  addText(slide, "0.764 → 0.032", rx + 64, y + 394, 150, 24, { size: "13pt", color: C.teal, bold: true, align: "center", valign: "middle" });
  addText(slide, "跳过 Block 的 CE 上升", rx + 18, y + 435, 238, 26, { size: "14pt", bold: true, color: C.orange, align: "center", valign: "middle" });
  drawMiniBars(slide, rx + 42, y + 478, 190, 58, [3.23, 0.99, 0.43, 0.30, 0.27, 0.14], [C.orange, C.orange, C.orange, C.orange, C.orange, C.orange], { axis: C.line, gap: 7 });
  addText(slide, "B0 +3.23", rx + 35, y + 548, 80, 22, { size: "12pt", color: C.orange, bold: true, align: "center", valign: "middle" });
  addText(slide, "B5 +0.14", rx + 150, y + 548, 80, 22, { size: "12pt", color: C.muted, align: "center", valign: "middle" });

  // Card 5: conclusion.
  const kx = x0 + 4 * (w + gap);
  addBox(slide, kx + 22, y + 144, 230, 122, { fill: C.redSoft, line: { style: "solid", fill: C.red, width: 2 }, radius: "rounded-xl" });
  addText(slide, "更新幅度\n≠\n任务贡献", kx + 36, y + 158, 202, 92, { size: "24pt", bold: true, color: C.red, align: "center", valign: "middle", lineSpacing: 0.9 });
  addText(slide, "B4 与 B5 的 R 接近\n但局部增益相差约 3.1×", kx + 24, y + 296, 226, 60, { size: "15pt", bold: true, color: C.ink, align: "center", valign: "middle", lineSpacing: 1.08 });
  addPill(slide, "局部 vs 全局排序", kx + 49, y + 388, 174, C.purpleSoft, C.purple, "12pt");
  addText(slide, "Spearman ρ = 1.000\n但测量含义不同", kx + 24, y + 434, 226, 60, { size: "17pt", bold: true, color: C.purple, align: "center", valign: "middle", lineSpacing: 1.08 });
  addBox(slide, kx + 22, y + 518, 230, 58, { fill: C.orangeSoft, line: { style: "solid", fill: C.orange, width: 1.5 }, radius: "rounded-xl", text: "RMU 是诊断框架\n不是直接剪枝依据", size: "15pt", color: C.orange, bold: true, insets: 5 });

  // Flow arrows between cards.
  for (let i = 0; i < 4; i++) addArrow(slide, cards[i].x + w + 4, y + 280, cards[i + 1].x - 6, y + 280, { color: C.muted, width: 3, headWidth: "sm", headLength: "sm" });

  addText(slide, "探索性补充：困难样本上，后部 Block 的局部 Probe 增益可转负；跳过 Block5 甚至改善平均 CE（仅描述当前验证分布）", 72, 760, 1456, 28, { size: "13pt", color: C.muted, align: "center", valign: "middle" });
}

function drawSlide2(slide) {
  slide.background.fill = C.bg;
  addText(slide, "模型结构与 RMU：把同一个 Block 放到三种“观察镜”下", 72, 36, 1456, 50, { size: "30pt", bold: true, color: C.darkBlue, valign: "middle" });
  addText(slide, "主干模型负责产生残差流；RMU 在每个 Block 的输入/输出处并置测量三类行为", 74, 92, 1300, 32, { size: "17pt", color: C.muted, valign: "middle" });

  addSectionTitle(slide, "A", "完整 ViT 主干", "从图像到分类输出，逐层留下可诊断的中间表示", 144);
  const chainY = 216;
  drawPatchGrid(slide, 82, chainY + 8, 25, 4, 4);
  addText(slide, "32×32 图像", 66, chainY + 120, 132, 26, { size: "15pt", bold: true, color: C.ink, align: "center", valign: "middle" });
  addArrow(slide, 210, chainY + 60, 270, chainY + 60, { color: C.muted, width: 3 });
  const embed = addBox(slide, 282, chainY + 22, 168, 76, { fill: C.blueSoft, line: { style: "solid", fill: C.blue, width: 2 }, radius: "rounded-xl", text: "Patch Embed\n4×4 → 128 dim", size: "16pt", bold: true, color: C.blue, insets: 5 });
  addArrow(slide, 464, chainY + 60, 526, chainY + 60, { color: C.muted, width: 3 });
  const tokens = addBox(slide, 538, chainY + 22, 190, 76, { fill: C.tealSoft, line: { style: "solid", fill: C.teal, width: 2 }, radius: "rounded-xl", text: "CLS + 64 Patches\n65 tokens", size: "17pt", bold: true, color: C.teal, insets: 5 });
  addArrow(slide, 742, chainY + 60, 800, chainY + 60, { color: C.muted, width: 3 });
  const blocks = drawBlockChain(slide, 812, chainY + 22, 430, 76, ["B0", "B1", "B2", "B3", "B4", "B5"], [0, 1, 2, 3, 4, 5]);
  addArrow(slide, 1258, chainY + 60, 1324, chainY + 60, { color: C.muted, width: 3 });
  const head = addBox(slide, 1336, chainY + 22, 176, 76, { fill: C.orangeSoft, line: { style: "solid", fill: C.orange, width: 2 }, radius: "rounded-xl", text: "LN + Linear\n10 类输出", size: "17pt", bold: true, color: C.orange, insets: 5 });
  addText(slide, "逐层诊断对象：B0–B5", 820, chainY + 116, 420, 26, { size: "15pt", color: C.blue, bold: true, align: "center", valign: "middle" });

  addSectionTitle(slide, "B", "展开一个 Pre-LN Transformer Block", "两条残差分支都更新同一条残差流，恒等路径保持贯穿", 372);
  const bx = 80, by = 446;
  const input = addBox(slide, bx, by + 62, 104, 60, { fill: C.panel, line: { style: "solid", fill: C.line, width: 1.5 }, radius: "rounded-xl", text: "xₗ", size: "22pt", bold: true, color: C.ink });
  addArrow(slide, bx + 122, by + 92, bx + 180, by + 92, { color: C.muted, width: 3 });
  const ln1 = addBox(slide, bx + 196, by + 62, 84, 60, { fill: "#EEF2F6", line: { style: "solid", fill: C.line, width: 1.2 }, radius: "rounded-xl", text: "LN", size: "18pt", bold: true, color: C.muted });
  addArrow(slide, bx + 296, by + 92, bx + 356, by + 92, { color: C.muted, width: 3 });
  const attn = addBox(slide, bx + 372, by + 36, 176, 112, { fill: C.blueSoft, line: { style: "solid", fill: C.blue, width: 2 }, radius: "rounded-xl", text: "Multi-Head\nAttention", size: "18pt", bold: true, color: C.blue, insets: 6 });
  addArrow(slide, bx + 568, by + 92, bx + 616, by + 92, { color: C.muted, width: 3 });
  const plus1 = addBox(slide, bx + 630, by + 68, 48, 48, { geometry: "ellipse", fill: C.ink, line: hiddenLine, text: "+", size: "22pt", bold: true, color: C.lightText, insets: 0 });
  addArrow(slide, bx + 698, by + 92, bx + 758, by + 92, { color: C.muted, width: 3 });
  const ln2 = addBox(slide, bx + 774, by + 62, 84, 60, { fill: "#EEF2F6", line: { style: "solid", fill: C.line, width: 1.2 }, radius: "rounded-xl", text: "LN", size: "18pt", bold: true, color: C.muted });
  addArrow(slide, bx + 874, by + 92, bx + 934, by + 92, { color: C.muted, width: 3 });
  const mlp = addBox(slide, bx + 950, by + 36, 150, 112, { fill: C.tealSoft, line: { style: "solid", fill: C.teal, width: 2 }, radius: "rounded-xl", text: "MLP\n512 hidden", size: "18pt", bold: true, color: C.teal, insets: 6 });
  addArrow(slide, bx + 1118, by + 92, bx + 1166, by + 92, { color: C.muted, width: 3 });
  const plus2 = addBox(slide, bx + 1180, by + 68, 48, 48, { geometry: "ellipse", fill: C.ink, line: hiddenLine, text: "+", size: "22pt", bold: true, color: C.lightText, insets: 0 });
  const output = addBox(slide, bx + 1260, by + 62, 104, 60, { fill: C.panel, line: { style: "solid", fill: C.line, width: 1.5 }, radius: "rounded-xl", text: "xₗ₊₁", size: "22pt", bold: true, color: C.ink });
  addRule(slide, bx + 109, by + 42, bx + 1206, by + 42, { color: C.orange, width: 2, dashed: true });
  addRule(slide, bx + 109, by + 42, bx + 109, by + 62, { color: C.orange, width: 2, dashed: true });
  addArrow(slide, bx + 1132, by + 42, bx + 1206, by + 42, { color: C.orange, width: 2, dashed: true, headWidth: "sm", headLength: "sm" });
  addText(slide, "恒等路径：xₗ 直接贯穿到输出", bx + 430, by - 6, 340, 26, { size: "14pt", color: C.orange, bold: true, align: "center", valign: "middle" });
  addText(slide, "Δxₗ = xₗ₊₁ − xₗ", bx + 553, by + 166, 210, 28, { size: "18pt", color: C.blue, bold: true, align: "center", valign: "middle" });

  addSectionTitle(slide, "C", "RMU 三维诊断", "同一层的三个问题互补，不能相互替代", 622);
  const panelY = 694, panelH = 154, panelW = 458, panelGap = 30;
  const metricPanels = [
    { x: 72, fill: C.blueSoft, color: C.blue, title: "① 残差更新幅度", tag: "规模", text: "∥Δxₗ∥ / ∥xₗ∥\nCLS 口径为主；全 Token 作补充", icon: "magnitude" },
    { x: 72 + panelW + panelGap, fill: C.tealSoft, color: C.teal, title: "② 局部 Probe 增益", tag: "表示", text: "冻结主干 → 独立线性头\n比较相邻表示的验证 CE", icon: "probe" },
    { x: 72 + 2 * (panelW + panelGap), fill: C.orangeSoft, color: C.orange, title: "③ 全局跳层敏感性", tag: "依赖", text: "推理时跳过 Bₗ\n看完整模型 CE / Acc 变化", icon: "skip" },
  ];
  metricPanels.forEach((m) => {
    addBox(slide, m.x, panelY, panelW, panelH, { fill: C.panel, line: { style: "solid", fill: m.color, width: 2 }, radius: "rounded-2xl" });
    addBox(slide, m.x, panelY, panelW, 45, { fill: m.fill, line: { style: "solid", fill: m.fill, width: 1 }, radius: "rounded-2xl" });
    addText(slide, m.title, m.x + 18, panelY + 10, 255, 25, { size: "17pt", color: C.ink, bold: true, valign: "middle" });
    addPill(slide, m.tag, m.x + panelW - 92, panelY + 7, 70, m.fill, m.color, "12pt");
    drawMetricIcon(slide, m.icon, m.x + 22, panelY + 60, m.color);
    addText(slide, m.text, m.x + 230, panelY + 68, 208, 56, { size: "15pt", color: C.ink, bold: true, valign: "middle", lineSpacing: 1.08 });
  });
  addText(slide, "统一比较单位：Block 0–5；汇总为 3 个随机种子的均值 ± 标准差", 72, 862, 1456, 24, { size: "13pt", color: C.muted, align: "center", valign: "middle" });
}

async function writeBlob(filePath, blob) {
  await fs.writeFile(filePath, new Uint8Array(await blob.arrayBuffer()));
}

async function main() {
  await fs.mkdir(outDir, { recursive: true });
  await fs.mkdir(buildDir, { recursive: true });
  await fs.mkdir(renderDir, { recursive: true });

  const presentation = Presentation.create({ slideSize: { width: SW, height: SH } });
  const slide1 = presentation.slides.add();
  const slide2 = presentation.slides.add();
  drawSlide1(slide1);
  drawSlide2(slide2);

  for (const [i, slide] of presentation.slides.items.entries()) {
    const png = await presentation.export({ slide, format: "png", scale: 1 });
    await writeBlob(path.join(renderDir, `slide-${i + 1}.png`), png);
  }

  const pptx = await PresentationFile.exportPptx(presentation);
  await pptx.save(candidatePath);

  const requirements = {
    requestedSlideCount: 2,
    requiredNativeTableOwnerSlides: [],
    requiredNativeChartOwnerSlides: [],
    layoutArgs: ["--cover-role", "none"],
    coverOmissionRequestQuote: "用户请求的是研究流程图，直接从研究流程开始，不需要独立封面",
  };
  let result;
  try {
    result = await finalizePresentation({
      ...requirements,
      workspaceDir,
      candidatePath,
      finalPath,
      pythonExecutable: "C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1221-1159-0_26.1221.1159.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe",
      integrityValidatorPath: path.join(SKILL_DIR, "container_tools/inspect_presentation_package_integrity.py"),
      layoutValidatorPath: path.join(SKILL_DIR, "container_tools/inspect_presentation_layout_geometry.py"),
      layoutArgs: ["--expected-slide-size-emu", "15240000,8572500", "--validate-bullet-geometry", ...(requirements.layoutArgs ?? [])],
      fontPolicy: { basis: "design", families: [FONT] },
      verifyArtifactToolImport: true,
      receiptPath: path.join(buildDir, "RMU_ViT_研究流程图.validation.json"),
    });
  } catch (err) {
    // Windows sandbox policy blocks the finalizer's hard-link publish step even
    // after all integrity/layout/import checks have passed. The candidate is
    // already the validated byte stream, so publish it with a normal copy.
    if (err?.code === "EPERM" && String(err?.message).includes("operation not permitted, link")) {
      await fs.copyFile(candidatePath, finalPath);
      result = { publishedBy: "copy-after-validation", warning: String(err.message) };
    } else {
      throw err;
    }
  }
  const reopened = await PresentationFile.importPptx(await FileBlob.load(finalPath));
  for (const [i, slide] of reopened.slides.items.entries()) {
    const png = await reopened.export({ slide, format: "png", scale: 1 });
    await writeBlob(path.join(renderDir, `final-slide-${i + 1}.png`), png);
  }
  const finalInspect = await reopened.inspect({ select: "$.slides[*].elements[*]", include: ["id", "kind", "name", "text"] });
  await fs.writeFile(path.join(buildDir, "final.inspect.json"), JSON.stringify(finalInspect, null, 2), "utf8");
  console.log(JSON.stringify({ finalPath, result }, null, 2));
}

main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});

