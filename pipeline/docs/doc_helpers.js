// Shared helpers for the Meituan-Drop Word files (docx-js).
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, HeadingLevel, LevelFormat, BorderStyle, Footer, Header, PageNumber, PageBreak, VerticalAlign,
} = require("docx");
const V2 = process.env.V2DIR || path.join(__dirname, "..");      // the pipeline folder: every JSON and PNG the documents read
// ------------------------------------------------------------------ page geometry and style
const PAGE_W = 11906, PAGE_H = 16838, MARGIN = 1134;          // A4, 2 cm margins
const CW = PAGE_W - 2 * MARGIN;                                // content width in DXA (9638)
const PX = (dxa) => Math.round((dxa / 1440) * 96);             // DXA -> image pixels at 96 dpi
const FONT = "Arial", MONO = "Consolas";
const INK = "212529", MUTED = "5C636A", RULE = "CED4DA";
const SEV = {
  stop: { label: "STOP", fill: "C92A2A", text: "FFFFFF", note: "Blocks the mission as designed" },
  fix: { label: "FIX FIRST", fill: "E8590C", text: "FFFFFF", note: "Fix before the first locker flight" },
  done: { label: "FIXED IN CAD", fill: "2B8A3E", text: "FFFFFF", note: "Changed in the design; confirm by test" },
  watch: { label: "WATCH", fill: "F59F00", text: "212529", note: "Check during build and tuning" },
  decide: { label: "DECIDE", fill: "1C7ED6", text: "FFFFFF", note: "A choice for the two of you" },
};

const T = (text, o = {}) => new TextRun({ text, font: o.mono ? MONO : FONT, size: o.size || 21, bold: !!o.bold, italics: !!o.italics, color: o.color || INK });
const P = (runs, o = {}) => new Paragraph({
  children: (typeof runs === "string" ? [T(runs, o)] : runs), spacing: { before: o.before ?? 0, after: o.after ?? 120, line: o.line || 276 },
  alignment: o.align || AlignmentType.LEFT, keepNext: !!o.keepNext, indent: o.indent,
});
// rich text: **bold** segments
const R = (s, o = {}) => P(s.split(/(\*\*[^*]+\*\*)/).filter(Boolean).map((seg) => seg.startsWith("**") ? T(seg.slice(2, -2), { ...o, bold: true }) : T(seg, o)), o);
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: t, font: FONT })], pageBreakBefore: true });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t, font: FONT })] });
const H3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text: t, font: FONT })] });
const B = (s, lvl = 0) => new Paragraph({ numbering: { reference: "bullets", level: lvl }, spacing: { after: 60, line: 268 },
  children: s.split(/(\*\*[^*]+\*\*)/).filter(Boolean).map((seg) => seg.startsWith("**") ? T(seg.slice(2, -2), { bold: true }) : T(seg)) });

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20), data: b };
}
function img(file, widthDxa) {
  const f = path.join(V2, file); const s = pngSize(f);
  const w = PX(widthDxa), h = Math.round(w * s.h / s.w);
  return new ImageRun({ type: "png", data: s.data, transformation: { width: w, height: h }, altText: { title: file, description: file, name: file } });
}
let figN = 0;
function figure(file, caption, widthFrac = 1.0) {
  figN += 1;
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 }, children: [img(file, Math.round(CW * widthFrac))] }),
    new Paragraph({ alignment: AlignmentType.LEFT, spacing: { after: 200 }, children: [T(`Figure ${figN}. `, { bold: true, size: 18, color: MUTED }), T(caption, { size: 18, color: MUTED })] }),
  ];
}
function pairFigure(fa, fb, caption) {
  figN += 1;
  const half = Math.floor(CW / 2);
  const cell = (f) => new TableCell({ width: { size: half, type: WidthType.DXA }, borders: noBorders(), children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [img(f, half - 120)] })] });
  return [
    new Table({ width: { size: half * 2, type: WidthType.DXA }, columnWidths: [half, half], rows: [new TableRow({ children: [cell(fa), cell(fb)] })] }),
    new Paragraph({ spacing: { before: 60, after: 200 }, children: [T(`Figure ${figN}. `, { bold: true, size: 18, color: MUTED }), T(caption, { size: 18, color: MUTED })] }),
  ];
}
const noBorders = () => ({ top: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" }, bottom: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" },
  left: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" }, right: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" } });
const thin = { style: BorderStyle.SINGLE, size: 4, color: RULE };
const cellBorders = { top: thin, bottom: thin, left: thin, right: thin };

function table(header, rows, widths, o = {}) {
  const tot = widths.reduce((a, b) => a + b, 0);
  const mk = (txt, w, head, i) => new TableCell({
    width: { size: w, type: WidthType.DXA }, borders: cellBorders, verticalAlign: VerticalAlign.CENTER,
    shading: head ? { type: ShadingType.CLEAR, color: "auto", fill: "343A40" } : (o.zebra && i % 2 ? { type: ShadingType.CLEAR, color: "auto", fill: "F1F3F5" } : undefined),
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    children: String(txt).split("\n").map((line) => new Paragraph({ spacing: { after: 0, line: 252 }, alignment: (o.right && o.right.includes(widths.indexOf(w)) && !head) ? AlignmentType.RIGHT : AlignmentType.LEFT,
      children: line.split(/(\*\*[^*]+\*\*)/).filter(Boolean).map((seg) => seg.startsWith("**") ? T(seg.slice(2, -2), { bold: true, size: 18, color: head ? "FFFFFF" : INK }) : T(seg, { size: 18, bold: head, color: head ? "FFFFFF" : INK })) })),
  });
  return new Table({
    width: { size: tot, type: WidthType.DXA }, columnWidths: widths,
    rows: [new TableRow({ tableHeader: true, children: header.map((h, j) => mk(h, widths[j], true, 0)) }),
      ...rows.map((r, i) => new TableRow({ cantSplit: true, children: r.map((c, j) => mk(c, widths[j], false, i)) }))],
  });
}
const gap = (n = 120) => new Paragraph({ spacing: { after: n }, children: [] });

// shaded box: kind "how" (plain mechanism) or "math" (the numbers, monospace)
function box(kind, title, lines) {
  // "warn": what changed / corrections (orange)
  const fill = { math: "F1F3F5", warn: "FFF4E6" }[kind] || "E7F5FF", bar = { math: "868E96", warn: "E8590C" }[kind] || "1C7ED6";
  const kids = [new Paragraph({ spacing: { after: 80 }, children: [T(title, { bold: true, size: 19, color: { math: "495057", warn: "D9480F" }[kind] || "1864AB" })] })];
  for (const l of lines) {
    if (kind === "math") kids.push(new Paragraph({ spacing: { after: 20, line: 240 }, children: [T(l, { mono: true, size: 17 })] }));
    else kids.push(R(l, { size: 19, after: 80 }));
  }
  return [new Table({
    width: { size: CW, type: WidthType.DXA }, columnWidths: [CW],
    rows: [new TableRow({ cantSplit: true, children: [new TableCell({
      width: { size: CW, type: WidthType.DXA }, shading: { type: ShadingType.CLEAR, color: "auto", fill },
      borders: { top: { style: BorderStyle.NONE, size: 0, color: fill }, bottom: { style: BorderStyle.NONE, size: 0, color: fill }, right: { style: BorderStyle.NONE, size: 0, color: fill },
        left: { style: BorderStyle.SINGLE, size: 24, color: bar } },
      margins: { top: 120, bottom: 100, left: 200, right: 200 }, children: kids })] })],
  }), gap(160)];
}

// concern header: coloured tag + title + who decides
let cN = 0;
function concern(sev, title, who) {
  cN += 1;
  const s = SEV[sev];
  const tagW = 1700;
  return [new Table({
    width: { size: CW, type: WidthType.DXA }, columnWidths: [tagW, CW - tagW],
    rows: [new TableRow({ cantSplit: true, children: [
      new TableCell({ width: { size: tagW, type: WidthType.DXA }, shading: { type: ShadingType.CLEAR, color: "auto", fill: s.fill }, borders: noBorders(), verticalAlign: VerticalAlign.CENTER,
        margins: { top: 80, bottom: 80, left: 120, right: 120 },
        children: [new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 0 }, children: [T(s.label, { bold: true, size: 18, color: s.text })] }),
          new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 0 }, children: [T(`Concern ${cN}`, { size: 15, color: s.text })] })] }),
      new TableCell({ width: { size: CW - tagW, type: WidthType.DXA }, shading: { type: ShadingType.CLEAR, color: "auto", fill: "F8F9FA" }, borders: noBorders(), verticalAlign: VerticalAlign.CENTER,
        margins: { top: 80, bottom: 80, left: 200, right: 160 },
        children: [new Paragraph({ spacing: { after: 20 }, children: [T(title, { bold: true, size: 24 })] }),
          new Paragraph({ spacing: { after: 0 }, children: [T(`${s.note}.  Who decides: ${who}`, { size: 17, color: MUTED })] })] }),
    ] })],
  }), gap(100)];
}
const label = (t) => new Paragraph({ keepNext: true, spacing: { before: 80, after: 60 }, children: [T(t.toUpperCase(), { bold: true, size: 16, color: "868E96" })] });


module.exports = { V2, CW, PX, FONT, MONO, INK, MUTED, RULE, SEV, T, P, R, H1, H2, H3, B, img, figure, pairFigure, noBorders, table, gap, box, concern, label,
  PAGE_W, PAGE_H, MARGIN, counters: () => ({ figN, cN }) };
