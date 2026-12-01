// Builds the Word report from the markdown in report/sections/, and its appendix, a separate
// document, from report/appendix/.
//
//   npm install docx            (once, in any folder; then point NODE_PATH at it)
//   node report/build_docx.js            (from m5-pro/; writes both documents)
//   node report/build_docx.js appendix   (writes only the appendix; "report" writes only the report)
//
// Writes report/radix-hash-joins-report.docx and report/radix-hash-joins-appendix.docx, laid out
// like a LaTeX article:
// a serif font, black text, justified paragraphs with an indented first line,
// "Figure 1:" captions (table captions above the table), tables with only
// top, middle and bottom rules, and [1] style references.
//
// The report starts with a cover page and a table of contents; its body pages are numbered from 1.
// The contents page numbers are Word page-reference fields, so Word and LibreOffice fill them in.
//
// It understands the small part of markdown the sections use: ## to ####
// headings, paragraphs, **bold**, *italic*, `code`, [links](url), "- " and
// "1. " lists, pipe tables (<br> starts a new line in a cell), and ![caption](figures/x.png)
// images. A line in italics that starts with "Table" or "Figure" becomes a caption.
// A line <!-- toc: Some label --> adds "Some label" to the contents, pointing at the next paragraph.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, ExternalHyperlink, Table, TableRow, TableCell,
  WidthType, BorderStyle, AlignmentType, LevelFormat, HeadingLevel, Footer, PageNumber,
  Bookmark, InternalHyperlink, PageReference, TabStopType, LeaderType,
} = require("docx");

const HERE = __dirname;
const TITLE = "Radix Hash-Join";
const APPENDIX_TITLE = "Radix Hash-Join: Appendix";
const AUTHORS = "Shreyas Gangurde and Miyyapuram Sai Varun";
const COVER = {
  course: "Advanced Topics in Databases",
  students: ["Shreyas Gangurde (IMT2025117)", "Miyyapuram Sai Varun (BT2024146)"],
  guide: "Prof. Ahana Pradhan",
  repo: "https://github.com/shreyasg-git/radix-hash-joins",
};
const COVER_FONT = "Palatino"; // cover and contents, as in the LaTeX title page
const BODY = "Times New Roman", CODE = "Courier New";
const SIZE = 22, SMALL = 20; // 11 pt body, 10 pt captions and tables (half-points)
const PAGE_W = 11906, MARGIN = 1440, TEXT_W = PAGE_W - 2 * MARGIN; // A4, 1 inch margins (DXA)
const MAX_IMG_W = Math.floor((TEXT_W / 1440) * 96); // pixels at 96 per inch
const MAX_IMG_H = 640;
const INDENT = 330; // first-line indent, 1.5 em at 11 pt (DXA)
const NONE = { style: BorderStyle.NONE, size: 0, color: "auto" };
const rule = (size) => ({ style: BorderStyle.SINGLE, size, color: "000000" });

// Inline markdown -> runs. Code spans are matched first, so a * inside code stays literal.
const TOKEN = /`([^`]+)`|\[([^\]]+)\]\(([^)\s]+)\)|\*\*(.+?)\*\*|\*(.+?)\*/;
function runs(text, styleIn = {}) {
  const { codeSize, ...style } = styleIn; // codeSize: half-points for `code` (tables use a smaller one)
  const out = [];
  let rest = text;
  while (rest.length) {
    const m = TOKEN.exec(rest);
    if (!m) { out.push(new TextRun({ text: rest, ...style })); break; }
    if (m.index) out.push(new TextRun({ text: rest.slice(0, m.index), ...style }));
    if (m[1] !== undefined) {
      out.push(new TextRun({ text: m[1], ...style, font: CODE, size: codeSize || (style.size || SIZE) - 2 }));
    } else if (m[2] !== undefined) {
      out.push(new ExternalHyperlink({ link: m[3], children: runs(m[2], styleIn) }));
    } else if (m[4] !== undefined) {
      out.push(...runs(m[4], { ...styleIn, bold: true }));
    } else {
      out.push(...runs(m[5], { ...styleIn, italics: true }));
    }
    rest = rest.slice(m.index + m[0].length);
  }
  return out;
}

// "Figure 3. Text" -> "Figure 3: Text". Short captions are centred, long ones justified, as in LaTeX.
function caption(text, above) {
  const t = text.replace(/^((?:Table|Figure) [A-Z]?\d+[a-z]?)\.\s*/, "$1: ");
  return new Paragraph({
    alignment: t.length < 95 ? AlignmentType.CENTER : AlignmentType.JUSTIFIED,
    spacing: above ? { before: 240, after: 100 } : { before: 100, after: 280 },
    keepLines: true, keepNext: above,
    children: runs(t, { size: SMALL }),
  });
}

// Pixel size and resolution of a PNG. The resolution comes from its pHYs chunk (the graphs
// from make_paper_figures.py save 200 dots per inch); without one, a pixel counts as 1/96 inch.
function pngSize(file) {
  const b = fs.readFileSync(file);
  let dpi = 96;
  for (let p = 8; p + 12 <= b.length;) {
    const len = b.readUInt32BE(p), type = b.toString("ascii", p + 4, p + 8);
    if (type === "pHYs" && b[p + 16] === 1) { dpi = b.readUInt32BE(p + 8) * 0.0254; break; }
    if (type === "IDAT") break;
    p += 12 + len;
  }
  return { data: b, w: b.readUInt32BE(16), h: b.readUInt32BE(20), dpi };
}

// Each image is shown at the size saved in its file, shrunk only if it is wider or taller than the page allows.
function image(src, alt) {
  const png = pngSize(path.join(HERE, src));
  const data = png.data, w = (png.w * 96) / png.dpi, h = (png.h * 96) / png.dpi;
  const scale = Math.min(MAX_IMG_W / w, MAX_IMG_H / h, 1);
  return [
    new Paragraph({
      alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 200, after: 0 },
      children: [new ImageRun({
        type: "png", data,
        transformation: { width: Math.round(w * scale), height: Math.round(h * scale) },
        altText: { title: alt, description: alt, name: path.basename(src) },
      })],
    }),
    caption(alt, false),
  ];
}

const cellsOf = (line) => line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
const plain = (s) => s.replace(/<br>/g, " ").replace(/[`*]/g, "").replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");
const widest = (s) => Math.max(...s.split("<br>").map((p) => plain(p).length)); // longest line of a cell

// percent: column widths in percent of the text width, from a <!-- widths: 13 24 50 13 --> line before the table.
function table(lines, percent) {
  const head = cellsOf(lines[0]);
  const body = lines.slice(2).map(cellsOf);
  const n = head.length;
  const all = [head, ...body];
  // Each column first gets room for its longest word (up to 22 characters; longer file paths
  // may wrap), so no number or word breaks in the middle. A table that fits at its natural
  // width keeps it and is centred; a wider one fills the line, and the space left over goes
  // to the columns with the most text.
  // A cell of up to 12 characters ("Apple M5", "Rerun on") counts as one word and never wraps.
  const CHAR = 105, PAD = 220; // DXA per character at 10 pt (bold headers are wider), and the cell's side margins
  const longest = (c) => (c.length <= 12 ? c.length : Math.max(0, ...c.split(/\s+/).map((w) => Math.min(w.length, 22))));
  const minW = head.map((_, i) => PAD + CHAR * Math.max(...all.map((r) => longest(plain(r[i] || "")))));
  const text = head.map((_, i) => Math.max(...all.map((r) => widest(r[i] || ""))));
  const natural = text.map((t, i) => Math.max(minW[i], PAD + CHAR * t));
  let widths;
  if (percent) {
    widths = percent.map((p) => Math.round((TEXT_W * p) / 100));
    widths[widths.length - 1] += TEXT_W - widths.reduce((a, b) => a + b, 0);
  } else if (natural.reduce((a, b) => a + b, 0) <= TEXT_W) {
    widths = natural;
  } else {
    const want = text.map((t, i) => Math.max(0, PAD + CHAR * Math.min(t, 70) - minW[i]));
    const room = TEXT_W - minW.reduce((a, b) => a + b, 0);
    const wantSum = want.reduce((a, b) => a + b, 0) || 1;
    widths = room >= 0
      ? minW.map((m, i) => Math.round(m + (room * want[i]) / wantSum))
      : minW.map((m) => Math.round((m * TEXT_W) / (TEXT_W - room)));
    widths[widths.length - 1] += TEXT_W - widths.reduce((a, b) => a + b, 0);
  }
  const total = widths.reduce((a, b) => a + b, 0);
  // Columns of plain numbers are right-aligned. Empty cells do not count either way.
  const numeric = head.map((_, i) => {
    const cells = body.map((r) => plain(r[i] || "").trim()).filter((c) => c);
    return cells.length > 0 && cells.every((c) => /^[-+\d.,\s%×x/()]*\d[-+\d.,\s%×x/()]*$/.test(c));
  });
  // Rules as in LaTeX's booktabs: heavy at the top and bottom, light under the header, no vertical lines.
  // keepNext on every row but the last keeps a table on one page (the tables here have at most 17 rows).
  const row = (cells, k) => {
    const isHead = k === 0, last = k === all.length - 1;
    return new TableRow({
      tableHeader: isHead, cantSplit: true,
      children: Array.from({ length: n }, (_, i) => new TableCell({
        width: { size: widths[i], type: WidthType.DXA },
        borders: { top: isHead ? rule(8) : NONE, bottom: isHead ? rule(4) : last ? rule(8) : NONE, left: NONE, right: NONE },
        margins: { top: 40, bottom: 40, left: 110, right: 110 },
        children: (cells[i] || "").split("<br>").map((part) => new Paragraph({
          alignment: numeric[i] ? AlignmentType.RIGHT : AlignmentType.LEFT,
          spacing: { before: 0, after: 0, line: 240 }, keepNext: !last,
          children: runs(part, { size: SMALL, codeSize: 16, bold: isHead || undefined }),
        })),
      })),
    });
  };
  return new Table({
    width: { size: total, type: WidthType.DXA }, columnWidths: widths, alignment: AlignmentType.CENTER,
    borders: { top: NONE, bottom: NONE, left: NONE, right: NONE, insideHorizontal: NONE, insideVertical: NONE },
    rows: all.map((r, k) => row(r, k)),
  });
}

// The caption line that follows a table, if there is one: [text, index after it].
function captionAfter(lines, i) {
  while (i < lines.length && !lines[i].trim()) i++;
  const m = /^\*((?:Table) [A-Z]?\d+[a-z]?\..*)\*$/.exec((lines[i] || "").trim());
  return m ? [m[1], i + 1] : [null, i];
}

// Justified like LaTeX, except text with a link or a long piece of code: there, justifying
// would open wide gaps between words, so those lines stay ragged on the right.
const align = (text) => (/\]\(|`[^`]{25,}`/.test(text) ? AlignmentType.LEFT : AlignmentType.JUSTIFIED);

// "1. Goal of the project" -> "1  Goal of the project", the way LaTeX numbers sections.
const headingText = (s) => s.replace(/^(\d+(?:\.\d+)*)\.?\s+/, "$1 ").replace(/^(Appendix [A-Z])\.\s+/, "$1\u2003");

// Returns the body paragraphs and the contents entries: { level, text, id, label }. A heading's level
// is 1 to 3; a <!-- toc: --> label sits one level below the heading above it.
function build(dir, title, cover) {
  const files = fs.readdirSync(path.join(HERE, dir)).filter((f) => f.endsWith(".md")).sort();
  const lines = files.flatMap((f) => fs.readFileSync(path.join(HERE, dir, f), "utf8").split("\n").concat([""]));
  const out = cover ? [] : [
    new Paragraph({ heading: HeadingLevel.TITLE, alignment: AlignmentType.CENTER, children: [new TextRun(title)] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 0, after: 480 }, children: [new TextRun({ text: AUTHORS, size: 24 })] }),
  ];
  const toc = [];
  let level = 0, pending = null; // the last heading's level; a label waiting for its paragraph
  let percent = null; // column widths for the next table
  const mark = (children) => {
    if (!pending) return children;
    const b = new Bookmark({ id: pending, children: [new TextRun("")] });
    pending = null;
    return [b, ...children];
  };
  let listId = 0;
  let afterHeading = false; // LaTeX does not indent the first paragraph after a heading
  let inRefs = false;
  for (let i = 0; i < lines.length;) {
    const line = lines[i];
    const t = line.trim();
    if (!t) { i++; continue; }
    const h = /^(#{2,4})\s+(.*)$/.exec(t);
    if (h) {
      const depth = h[1].length - 2;
      if (depth === 0) inRefs = /References/.test(h[2]);
      const text = headingText(h[2]), id = `toc${toc.length + 1}`;
      level = depth + 1;
      toc.push({ level, text, id });
      out.push(new Paragraph({
        heading: [HeadingLevel.HEADING_1, HeadingLevel.HEADING_2, HeadingLevel.HEADING_3][depth],
        children: [new Bookmark({ id, children: runs(text, { size: [29, 24, 22][depth] }) })],
      }));
      afterHeading = true;
      i++; continue;
    }
    const label = /^<!--\s*toc:\s*(.*?)\s*-->$/.exec(t);
    if (label) {
      pending = `toc${toc.length + 1}`;
      toc.push({ level: level + 1, text: label[1], id: pending, label: true });
      i++; continue;
    }
    const w = /^<!--\s*widths:\s*([\d\s]+?)\s*-->$/.exec(t);
    if (w) { percent = w[1].split(/\s+/).map(Number); i++; continue; }
    if (t.startsWith("<!--")) { i++; continue; } // any other comment
    const img = /^!\[(.*)\]\((.+)\)$/.exec(t);
    if (img) { out.push(...image(img[2], img[1])); i++; continue; }
    if (t.startsWith("|")) {
      const block = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) block.push(lines[i++]);
      const [cap, next] = captionAfter(lines, i);
      if (cap) { out.push(caption(cap, true)); i = next; }
      out.push(table(block, percent));
      percent = null;
      out.push(new Paragraph({ spacing: { before: 0, after: 120 }, children: [] }));
      continue;
    }
    if (/^- /.test(t) || /^\d+\. /.test(t)) {
      const numbered = /^\d+\. /.test(t);
      const reference = numbered ? (inRefs ? "refs" : "numbers") : "bullets";
      const instance = ++listId;
      const items = [];
      while (i < lines.length && (numbered ? /^\d+\. /.test(lines[i].trim()) : /^- /.test(lines[i].trim()))) {
        items.push(lines[i].trim().replace(numbered ? /^\d+\.\s+/ : /^-\s+/, ""));
        i++;
      }
      items.forEach((item, k) => out.push(new Paragraph({
        numbering: { reference, level: 0, instance }, alignment: inRefs ? AlignmentType.LEFT : align(item),
        spacing: { before: k === 0 ? 100 : 0, after: k === items.length - 1 ? 140 : 50 }, children: runs(item),
      })));
      continue;
    }
    // A paragraph: this line plus any following plain lines.
    const para = [t];
    i++;
    while (i < lines.length && lines[i].trim() && !/^(#|\||!\[|- |\d+\. |<!--)/.test(lines[i].trim())) para.push(lines[i++].trim());
    const text = para.join(" ");
    const cap = /^\*((?:Table|Figure) [A-Z]?\d+[a-z]?\..*)\*$/.exec(text);
    if (cap) { out.push(caption(cap[1], false)); continue; }
    if (/^\*\*[^*]+\*\*$/.test(text)) {
      // A line that is all bold is a run-in heading, like LaTeX's \paragraph.
      out.push(new Paragraph({ keepNext: true, spacing: { before: 200, after: 60 }, children: mark(runs(text)) }));
      afterHeading = true;
      continue;
    }
    out.push(new Paragraph({
      alignment: align(text), indent: afterHeading ? undefined : { firstLine: INDENT },
      children: mark(runs(text)),
    }));
    afterHeading = false;
  }
  return { body: out, toc };
}

// The cover page, laid out like the LaTeX title page the report was first given.
function coverPage() {
  const line = (text, run, before) => new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { before, after: 0 },
    children: [new TextRun({ text, font: COVER_FONT, ...run })],
  });
  return [
    line(COVER.course, { size: 30 }, 1900),
    line(TITLE, { size: 60, bold: true }, 1100),
    line(COVER.students[0], { size: 26 }, 2100),
    line(COVER.students[1], { size: 26 }, 420),
    line("Under the guidance of", { size: 26 }, 2000),
    line(COVER.guide, { size: 30, bold: true }, 300),
    line("GitHub Repository", { size: 21, bold: true }, 2000),
    new Paragraph({
      alignment: AlignmentType.CENTER, spacing: { before: 240, after: 0 },
      children: [new ExternalHyperlink({ link: COVER.repo, children: [new TextRun({ text: COVER.repo, font: CODE, size: 18 })] })],
    }),
  ];
}

// The table of contents: number, title, dot leader, page number. Each entry links to its heading.
const TOC_LEFT = [0, 0, 300, 640], TOC_NUM = [0, 420, 560, 700]; // DXA, by heading level
function contents(toc) {
  const out = [new Paragraph({
    pageBreakBefore: true, alignment: AlignmentType.CENTER, spacing: { before: 0, after: 420 },
    children: [new TextRun({ text: "Table of Contents", font: COVER_FONT, size: 40, bold: true })],
  })];
  for (const e of toc) {
    const top = e.level === 1 && !e.label;
    const run = { font: COVER_FONT, size: 21, bold: top || undefined };
    const left = e.label ? TOC_LEFT[e.level - 1] + 240 : TOC_LEFT[e.level];
    const text = plain(e.text); // no code font or bold marks in the contents
    const parts = e.label ? [new TextRun({ text, ...run })] : (() => {
      const [, num, title] = /^(\S+)\s+(.*)$/.exec(text);
      return [new TextRun({ text: num, ...run }), new TextRun({ text: "\t" + title, ...run })];
    })();
    out.push(new Paragraph({
      indent: { left }, spacing: { before: top ? 150 : 25, after: 0 },
      tabStops: [{ type: TabStopType.LEFT, position: left + (e.label ? 0 : TOC_NUM[e.level]) },
                 { type: TabStopType.RIGHT, position: TEXT_W, leader: LeaderType.DOT }],
      children: [new InternalHyperlink({ anchor: e.id, children: [
        ...parts, new TextRun({ text: "\t", ...run }), new PageReference(e.id),
      ] })],
    }));
  }
  return out;
}

const heading = (size, before, after) => ({
  run: { font: BODY, size, bold: true, color: "000000" },
  paragraph: { spacing: { before, after }, keepNext: true, keepLines: true },
});

const pageNumberFooter = () => new Footer({ children: [new Paragraph({
  alignment: AlignmentType.CENTER,
  children: [new TextRun({ children: [PageNumber.CURRENT] })],
})] });
const PAGE = { size: { width: PAGE_W, height: 16838 }, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN } };

// front: the cover and contents (no page numbers, except a note under the contents), or null.
const makeDoc = (title, children, front) => new Document({
  creator: "", title,
  styles: {
    default: {
      document: { run: { font: BODY, size: SIZE, color: "000000" }, paragraph: { spacing: { before: 0, after: 0, line: 258 } } },
      title: { run: { font: BODY, size: 34, color: "000000" }, paragraph: { spacing: { before: 240, after: 200 } } },
      heading1: heading(29, 360, 180),
      heading2: heading(24, 280, 120),
      heading3: heading(22, 240, 100),
    },
  },
  numbering: {
    config: [
      { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] },
      { reference: "numbers", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 540, hanging: 360 } } } }] },
      { reference: "refs", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "[%1]", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 500, hanging: 500 } } } }] },
    ],
  },
  sections: [
    ...(front ? [{
      properties: { page: PAGE, titlePage: true },
      footers: {
        first: new Footer({ children: [new Paragraph({ children: [] })] }),
        default: new Footer({ children: [new Paragraph({ children: [new TextRun({
          text: "Page numbers refer to the printed page numbers in the report.", font: COVER_FONT, size: 16,
        })] })] }),
      },
      children: front,
    }] : []),
    {
      properties: { page: { ...PAGE, pageNumbers: { start: 1 } } },
      footers: { default: pageNumberFooter() },
      children,
    },
  ],
});

const ONLY = process.argv[2]; // "report" or "appendix"; nothing means both
for (const [name, dir, title, file] of [["report", "sections", TITLE, "radix-hash-joins-report.docx"],
                                        ["appendix", "appendix", APPENDIX_TITLE, "radix-hash-joins-appendix.docx"]]) {
  if (ONLY && ONLY !== name) continue;
  const out = path.join(HERE, file);
  const cover = name === "report";
  const { body, toc } = build(dir, title, cover);
  Packer.toBuffer(makeDoc(title, body, cover ? [...coverPage(), ...contents(toc)] : null)).then((buf) => {
    fs.writeFileSync(out, buf);
    console.log("wrote", out);
  });
}
