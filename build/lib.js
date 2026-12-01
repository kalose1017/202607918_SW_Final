// docx 공통 헬퍼
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun, Header, Footer,
  AlignmentType, HeadingLevel, BorderStyle, WidthType, ShadingType, PageNumber, PageOrientation,
  LevelFormat, VerticalAlign, PageBreak,
} = require("docx");

const FONT = { ascii: "Malgun Gothic", eastAsia: "Malgun Gothic", hAnsi: "Malgun Gothic", cs: "Malgun Gothic" };
const MONO = { ascii: "Consolas", eastAsia: "Malgun Gothic", hAnsi: "Consolas", cs: "Consolas" };
const NAVY = "1F3A5F", TEAL = "0F766E", GRAY = "64748B", LIGHT = "E8EEF7", LINE = "B8C2D0";

const A4 = { width: 11906, height: 16838 };

// **굵게** 표기를 지원하는 런 생성
function runs(text, base = {}) {
  const out = [];
  String(text).split(/(\*\*[^*]+\*\*)/g).forEach((seg) => {
    if (!seg) return;
    if (seg.startsWith("**") && seg.endsWith("**")) out.push(new TextRun({ text: seg.slice(2, -2), bold: true, ...base }));
    else out.push(new TextRun({ text: seg, ...base }));
  });
  return out;
}

function P(text, o = {}) {
  return new Paragraph({
    alignment: o.align,
    spacing: { before: o.before ?? 0, after: o.after ?? 100, line: o.line ?? 300 },
    indent: o.indent,
    keepNext: o.keepNext,
    children: runs(text, { size: o.size ?? 21, color: o.color, italics: o.italics }),
  });
}
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: t })] });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t })] });
const H3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text: t })] });

function bullets(items, o = {}) {
  return items.map((t) => new Paragraph({
    numbering: { reference: "bul", level: o.level ?? 0 },
    spacing: { before: 0, after: 60, line: 290 },
    children: runs(t, { size: o.size ?? 21 }),
  }));
}
function numbered(items, ref = "num") {
  return items.map((t) => new Paragraph({
    numbering: { reference: ref, level: 0 },
    spacing: { before: 0, after: 60, line: 290 },
    children: runs(t, { size: 21 }),
  }));
}

const border = { style: BorderStyle.SINGLE, size: 4, color: LINE };
const borders = { top: border, bottom: border, left: border, right: border };

function cell(text, width, o = {}) {
  const lines = String(text).split("\n");
  return new TableCell({
    width: { size: width, type: WidthType.DXA },
    borders,
    verticalAlign: o.valign ?? VerticalAlign.CENTER,
    shading: o.fill ? { fill: o.fill, type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: { top: 60, bottom: 60, left: 90, right: 90 },
    children: lines.map((ln) => new Paragraph({
      alignment: o.align,
      spacing: { before: 0, after: 20, line: 255 },
      children: runs(ln, { size: o.size ?? 18, color: o.color, bold: o.bold }),
    })),
  });
}

function table(widths, header, rows, o = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  const trs = [];
  if (header) {
    trs.push(new TableRow({
      tableHeader: true, cantSplit: true,
      children: header.map((h, i) => cell(h, widths[i], { fill: NAVY, color: "FFFFFF", bold: true, align: AlignmentType.CENTER, size: o.size })),
    }));
  }
  rows.forEach((r, ri) => {
    trs.push(new TableRow({
      cantSplit: true,
      children: r.map((c, i) => cell(c, widths[i], {
        fill: o.zebra === false ? undefined : (ri % 2 === 1 ? "F5F7FA" : undefined),
        align: (o.center || []).includes(i) ? AlignmentType.CENTER : undefined,
        bold: (o.bold || []).includes(i),
        size: o.size,
        valign: o.valign,
      })),
    }));
  });
  return new Table({ width: { size: total, type: WidthType.DXA }, columnWidths: widths, rows: trs });
}

// 2열 항목 표 (항목 | 내용)
function kv(widths, rows, o = {}) {
  const trs = rows.map(([k, v]) => new TableRow({
    cantSplit: true,
    children: [cell(k, widths[0], { fill: LIGHT, bold: true, size: o.size }), cell(v, widths[1], { size: o.size, valign: VerticalAlign.TOP })],
  }));
  return new Table({ width: { size: widths[0] + widths[1], type: WidthType.DXA }, columnWidths: widths, rows: trs });
}

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
function img(file, maxW, maxH, alt) {
  const { w, h } = pngSize(file);
  const s = Math.min(maxW / w, maxH / h);
  return new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 60, after: 60 },
    keepNext: true,
    children: [new ImageRun({
      type: "png", data: fs.readFileSync(file),
      transformation: { width: Math.round(w * s), height: Math.round(h * s) },
      altText: { title: alt, description: alt, name: alt },
    })],
  });
}
const caption = (t) => new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { before: 40, after: 160 },
  children: [new TextRun({ text: t, size: 18, color: GRAY, italics: true })],
});
const spacer = (n = 120) => new Paragraph({ spacing: { before: 0, after: n }, children: [] });
const pageBreak = () => new Paragraph({ children: [new PageBreak()] });
const mono = (t) => new Paragraph({
  spacing: { before: 0, after: 0, line: 250 },
  children: [new TextRun({ text: t, font: MONO, size: 17 })],
});

function footer(title) {
  return new Footer({
    children: [new Paragraph({
      alignment: AlignmentType.CENTER,
      border: { top: { style: BorderStyle.SINGLE, size: 4, color: LINE, space: 4 } },
      children: [
        new TextRun({ text: title + "  |  ", size: 16, color: GRAY }),
        new TextRun({ children: [PageNumber.CURRENT], size: 16, color: GRAY }),
      ],
    })],
  });
}

function section(children, title, o = {}) {
  const margin = o.margin ?? 1440;
  return {
    properties: {
      page: {
        size: { width: A4.width, height: A4.height, orientation: o.landscape ? PageOrientation.LANDSCAPE : PageOrientation.PORTRAIT },
        margin: { top: margin, bottom: margin, left: margin, right: margin, footer: 500 },
      },
    },
    footers: o.noFooter ? undefined : { default: footer(title) },
    children,
  };
}

function cover(title, subtitle, info) {
  const kvRows = info;
  return [
    spacer(2600),
    new Paragraph({
      alignment: AlignmentType.LEFT, spacing: { after: 120 },
      children: [new TextRun({ text: subtitle, size: 26, color: TEAL, bold: true })],
    }),
    new Paragraph({
      alignment: AlignmentType.LEFT, spacing: { after: 240 },
      border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: NAVY, space: 8 } },
      children: [new TextRun({ text: title, size: 60, bold: true, color: NAVY })],
    }),
    spacer(1400),
    kv([2200, 6826], kvRows, { size: 20 }),
  ];
}

function build(file, sections, title) {
  const doc = new Document({
    creator: "프로젝트 팀",
    title,
    styles: {
      default: { document: { run: { font: FONT, size: 21 } } },
      paragraphStyles: [
        { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
          run: { font: FONT, size: 32, bold: true, color: NAVY },
          paragraph: { spacing: { before: 360, after: 160 }, keepNext: true, outlineLevel: 0,
            border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: NAVY, space: 4 } } } },
        { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
          run: { font: FONT, size: 26, bold: true, color: NAVY },
          paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 1 } },
        { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
          run: { font: FONT, size: 22, bold: true, color: TEAL },
          paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 2 } },
      ],
    },
    numbering: {
      config: [
        { reference: "bul", levels: [
          { level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } },
          { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 1000, hanging: 270 } } } },
        ] },
        { reference: "num", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 320 } } } }] },
        { reference: "num2", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 320 } } } }] },
        { reference: "num3", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 320 } } } }] },
      ],
    },
    sections,
  });
  return Packer.toBuffer(doc).then((buf) => { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, buf); console.log("written", file, buf.length); });
}

module.exports = { P, H1, H2, H3, bullets, numbered, table, kv, img, caption, spacer, pageBreak, mono, section, cover, build, runs, A4, NAVY, TEAL, GRAY };
