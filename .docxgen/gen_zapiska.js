/* Генерация пояснительной записки .docx по ГОСТ 7.32-2017
 * Times New Roman 14pt, полуторный интервал, отступ 1.25 см,
 * поля: левое 3 см, правое 1.5 см, верхнее/нижнее 2 см.
 * Источник: docs/poyasnitelnaya_zapiska.md
 */
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  WidthType, AlignmentType, HeadingLevel, BorderStyle, PageBreak,
  TableOfContents, LevelFormat, convertMillimetersToTwip, Footer,
  PageNumber, TabStopType, TabStopPosition, ShadingType, VerticalAlign,
} = require("docx");

const MD = fs.readFileSync(
  path.join(__dirname, "..", "docs", "poyasnitelnaya_zapiska.md"), "utf8");

const FONT_MAIN = "Times New Roman";
const FONT_MONO = "Courier New";
const SZ_MAIN = 28;   // 14pt = 28 half-points
const SZ_MONO = 24;   // 12pt
const SZ_TABLE = 24;  // 12pt в таблицах
const LINE = 360;     // полуторный интервал (240 * 1.5)
const INDENT = convertMillimetersToTwip(12.5); // 1.25 см

// ---------- разбор markdown ----------
const lines = MD.split(/\r?\n/);

function mdInline(text) {
  // Убираем LaTeX-обёртки формул $$...$$ -> оставляем как есть (формулы вставит студент),
  // обрабатываем **bold**, *italic*, `code`
  return text;
}

function parseInline(text, baseOpts = {}) {
  // Разбивает строку на TextRun-ы: **bold**, *italic*, `code`
  const runs = [];
  let rest = text;
  const re = /(\*\*(.+?)\*\*)|(\*(.+?)\*)|(`([^`]+)`)/;
  while (rest.length) {
    const m = rest.match(re);
    if (!m || m.index === undefined) {
      runs.push(new TextRun({ text: rest, ...baseOpts }));
      break;
    }
    if (m.index > 0) {
      runs.push(new TextRun({ text: rest.slice(0, m.index), ...baseOpts }));
    }
    if (m[2] !== undefined) {
      runs.push(new TextRun({ text: m[2], bold: true, ...baseOpts }));
    } else if (m[4] !== undefined) {
      runs.push(new TextRun({ text: m[4], italics: true, ...baseOpts }));
    } else if (m[6] !== undefined) {
      runs.push(new TextRun({
        text: m[6], font: FONT_MONO, size: SZ_MONO, ...baseOpts,
      }));
    }
    rest = rest.slice(m.index + m[0].length);
  }
  return runs.length ? runs : [new TextRun({ text: "", ...baseOpts })];
}

function escapePipesInCells(cells) {
  return cells;
}

function parseTableRow(line) {
  return line.replace(/^\||\|$/g, "").split("|").map(c => c.trim());
}

const children = [];
let i = 0;
let inCodeBlock = false;
let codeBuffer = [];
let listCounter = 0;
const STUB = "(Место для вставки — заполняется студентом)";

function addHeading(text, level) {
  resetListRuns();
  // ГОСТ: структурные заголовки — прописными, по центру; главы — по центру;
  // подразделы — с абзацного отступа, полужирным.
  const t = text.trim();
  const isStructural = /^(СОДЕРЖАНИЕ|ВВЕДЕНИЕ|ЗАКЛЮЧЕНИЕ|СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ|ПРИЛОЖЕНИЯ|ТИТУЛЬНЫЙ ЛИСТ)$/.test(t);
  const isChapter = /^ГЛАВА \d/.test(t);
  const isAppendix = /^Приложение [АБВ]/.test(t);
  const isSubsection = /^\d+\.\d+\./.test(t);
  const isSubsubsection = /^\d+\.\d+\.\d+\./.test(t);

  let headingLevel, opts;
  if (level === 1 && (isStructural || isChapter || isAppendix)) {
    headingLevel = HeadingLevel.HEADING_1;
    opts = {
      alignment: AlignmentType.CENTER,
      bold: true,
      allCaps: isStructural,
      spacing: { before: 0, after: 360, line: LINE },
      keepNext: true,
      pageBreakBefore: true, // каждый крупный раздел с новой страницы (ГОСТ)
    };
  } else if (level === 1) {
    headingLevel = HeadingLevel.HEADING_1;
    opts = { alignment: AlignmentType.CENTER, bold: true,
             spacing: { before: 360, after: 360, line: LINE }, keepNext: true,
             pageBreakBefore: true };
  } else if (level === 2) {
    headingLevel = HeadingLevel.HEADING_2;
    opts = {
      alignment: AlignmentType.LEFT,
      bold: true,
      indent: { firstLine: INDENT },
      spacing: { before: 360, after: 240, line: LINE },
      keepNext: true,
    };
  } else {
    headingLevel = HeadingLevel.HEADING_3;
    opts = {
      alignment: AlignmentType.LEFT,
      bold: true,
      indent: { firstLine: INDENT },
      spacing: { before: 240, after: 240, line: LINE },
      keepNext: true,
    };
  }
  children.push(new Paragraph({
    heading: headingLevel,
    children: [new TextRun({ text: t, bold: true,
      italics: /Оформляется|Заполняется/.test(t) ? true : false })],
    alignment: opts.alignment,
    spacing: opts.spacing,
    indent: opts.indent,
    pageBreakBefore: opts.pageBreakBefore || false,
    keepNext: true,
  }));
}

function resetListRuns() { lastWasListType = null; }

function addBody(text) {
  resetListRuns();
  // Обычный абзац по ширине, отступ 1.25
  children.push(new Paragraph({
    alignment: AlignmentType.JUSTIFIED,
    indent: { firstLine: INDENT },
    spacing: { after: 0, line: LINE },
    children: parseInline(text),
  }));
}

let listInstanceNum = 0;
let listInstanceBullet = 0;
let lastWasListType = null; // null | "num" | "bullet"

function addListItem(text, ordered) {
  // Нумерованный/маркированный список — через нумерацию docx.
  // Новый инстанс на каждый непрерывный блок: нумерация начинается с 1.
  const kind = ordered ? "num" : "bullet";
  if (lastWasListType !== kind) {
    if (ordered) listInstanceNum += 1; else listInstanceBullet += 1;
    lastWasListType = kind;
  }
  children.push(new Paragraph({
    numbering: ordered
      ? { reference: "gost-num", level: 0, instance: listInstanceNum }
      : { reference: "gost-bullet", level: 0, instance: listInstanceBullet },
    alignment: AlignmentType.JUSTIFIED,
    spacing: { after: 0, line: LINE },
    children: parseInline(text),
  }));
}

function addTableCaption(line) {
  resetListRuns();
  // Подпись таблицы — над таблицей, слева без отступа (ГОСТ 7.32)
  children.push(new Paragraph({
    alignment: AlignmentType.LEFT,
    spacing: { before: 240, after: 120, line: LINE },
    keepNext: true,
    children: [new TextRun({ text: line.trim(), bold: false })],
  }));
}

function addTable(headerCells, rows) {
  const nCols = headerCells.length;
  const totalWidth = convertMillimetersToTwip(165); // ширина текстовой области A4 ~165 мм
  const colWidth = Math.floor(totalWidth / nCols);
  const widths = Array(nCols).fill(colWidth);
  widths[nCols - 1] = totalWidth - colWidth * (nCols - 1); // компенсация остатка

  const borderStyle = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
  const borders = {
    top: borderStyle, bottom: borderStyle, left: borderStyle, right: borderStyle,
    insideHorizontal: borderStyle, insideVertical: borderStyle,
  };

  const headerRow = new TableRow({
    tableHeader: true,
    children: headerCells.map((c, idx) => new TableCell({
      width: { size: widths[idx], type: WidthType.DXA },
      verticalAlign: VerticalAlign.CENTER,
      shading: { type: ShadingType.CLEAR, fill: "FFFFFF" },
      children: [new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { line: 240 },
        children: parseInline(c).map(r => r), // заголовки полужирными не обязательны
      })],
    })),
  });

  const bodyRows = rows.map(cells => new TableRow({
    children: Array.from({ length: nCols }, (_, idx) => new TableCell({
      width: { size: widths[idx], type: WidthType.DXA },
      verticalAlign: VerticalAlign.CENTER,
      children: [new Paragraph({
        alignment: AlignmentType.LEFT,
        spacing: { line: 240 },
        children: parseInline(cells[idx] !== undefined ? cells[idx] : ""),
      })],
    })),
  }));

  children.push(new Table({
    width: { size: totalWidth, type: WidthType.DXA },
    columnWidths: widths,
    borders,
    rows: [headerRow, ...bodyRows],
  }));
  // Пустой абзац после таблицы
  children.push(new Paragraph({ spacing: { after: 120, line: 240 }, children: [] }));
}

function addFormula(text) {
  resetListRuns();
  // Формула по центру; LaTeX-текст оставляем — студент заменит на MathType/редактор формул
  const inner = text.replace(/^\$\$|\$\$$/g, "").trim();
  children.push(new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 120, after: 120, line: LINE },
    children: [new TextRun({ text: inner, italics: true, size: SZ_MAIN })],
  }));
}

function addFigureCaption(line) {
  // Подпись рисунка — по центру, под рисунком
  children.push(new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 240, after: 240, line: LINE },
    children: [new TextRun({ text: line.trim() })],
  }));
}

function addCodeBlock(codeLines) {
  // Листинг: Courier New 12pt, без отступа, по левому краю
  codeLines.forEach(line => {
    children.push(new Paragraph({
      alignment: AlignmentType.LEFT,
      spacing: { after: 0, line: 240 },
      shading: { type: ShadingType.CLEAR, fill: "FFFFFF" },
      children: [new TextRun({
        text: line.length ? line : " ",
        font: FONT_MONO, size: SZ_MONO,
      })],
    }));
  });
  children.push(new Paragraph({ spacing: { after: 120, line: 240 }, children: [] }));
}

function addFigurePlaceholder() {
  children.push(new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 120, after: 60, line: LINE },
    children: [new TextRun({ text: "[Место для рисунка — диаграмма draw.io / скриншот]",
      italics: true, color: "808080" })],
  }));
}

// ---------- основной проход ----------
while (i < lines.length) {
  const line = lines[i];

  // Блоки кода ```
  if (line.trim().startsWith("```")) {
    if (!inCodeBlock) {
      inCodeBlock = true;
      codeBuffer = [];
    } else {
      inCodeBlock = false;
      addCodeBlock(codeBuffer);
    }
    i++;
    continue;
  }
  if (inCodeBlock) {
    codeBuffer.push(line);
    i++;
    continue;
  }

  const t = line.trim();

  if (t === "") { i++; continue; }

  if (t === "---") { i++; continue; }

  // Формулы $$
  if (t.startsWith("$$")) {
    let formula = t;
    if (!t.endsWith("$$") || t.length <= 4) {
      i++;
      while (i < lines.length && !lines[i].trim().endsWith("$$")) {
        formula += " " + lines[i].trim();
        i++;
      }
      if (i < lines.length) formula += " " + lines[i].trim();
    }
    addFormula(formula);
    i++;
    continue;
  }

  // Заголовки
  const h = t.match(/^(#{1,4})\s+(.*)$/);
  if (h) {
    addHeading(h[2], h[1].length);
    i++;
    continue;
  }

  // Подпись таблицы
  if (/^Таблица \d/.test(t)) {
    addTableCaption(t);
    i++;
    // Следующая непустая строка должна быть таблицей
    while (i < lines.length && lines[i].trim() === "") i++;
    if (i < lines.length && lines[i].trim().startsWith("|")) {
      const header = parseTableRow(lines[i].trim());
      i++;
      // Пропустить разделитель |---|---|
      while (i < lines.length && lines[i].trim() === "") i++;
      if (i < lines.length && /^\|[\s:|-]+\|$/.test(lines[i].trim())) i++;
      const rows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        rows.push(parseTableRow(lines[i].trim()));
        i++;
      }
      addTable(header, rows);
    }
    continue;
  }

  // Одиночная таблица без подписи
  if (t.startsWith("|")) {
    const header = parseTableRow(t);
    i++;
    while (i < lines.length && lines[i].trim() === "") i++;
    if (i < lines.length && /^\|[\s:|-]+\|$/.test(lines[i].trim())) i++;
    const rows = [];
    while (i < lines.length && lines[i].trim().startsWith("|")) {
      rows.push(parseTableRow(lines[i].trim()));
      i++;
    }
    addTable(header, rows);
    continue;
  }

  // Подпись рисунка
  if (/^Рисунок \d/.test(t)) {
    addFigurePlaceholder();
    addFigureCaption(t);
    i++;
    continue;
  }

  // Схема ASCII в тексте (блок текста с │ ┌ ─) — уже обработан как код-блок.

  // Цитата
  if (t.startsWith(">")) {
    children.push(new Paragraph({
      alignment: AlignmentType.JUSTIFIED,
      indent: { left: convertMillimetersToTwip(10) },
      spacing: { after: 120, line: LINE },
      children: parseInline(t.replace(/^>\s?/, "")).map(r => r),
    }));
    i++;
    continue;
  }

  // Списки
  const ol = t.match(/^(\d+)\.\s+(.*)$/);
  if (ol) {
    addListItem(ol[2], true);
    i++;
    continue;
  }
  const ul = t.match(/^[-*]\s+(.*)$/);
  if (ul) {
    addListItem(ul[1], false);
    i++;
    continue;
  }

  // Курсивная служебная строка
  if (t.startsWith("*") && t.endsWith("*") && !t.startsWith("**")) {
    children.push(new Paragraph({
      alignment: AlignmentType.CENTER,
      spacing: { before: 120, after: 120, line: LINE },
      children: [new TextRun({ text: t.slice(1, -1), italics: true, color: "595959" })],
    }));
    i++;
    continue;
  }

  addBody(t);
  i++;
}

// ---------- сборка документа ----------
const doc = new Document({
  creator: "Студент",
  title: "Пояснительная записка к курсовой работе",
  description: "Детектор плагиата и система поиска нечетких дубликатов текстов",
  styles: {
    default: {
      document: {
        run: { font: FONT_MAIN, size: SZ_MAIN },
        paragraph: { spacing: { line: LINE } },
      },
      heading1: {
        run: { font: FONT_MAIN, size: SZ_MAIN, bold: true, allCaps: true },
        paragraph: { spacing: { before: 0, after: 360, line: LINE }, keepNext: true,
          outlineLevel: 0 },
      },
      heading2: {
        run: { font: FONT_MAIN, size: SZ_MAIN, bold: true },
        paragraph: { spacing: { before: 360, after: 240, line: LINE }, keepNext: true,
          outlineLevel: 1 },
      },
      heading3: {
        run: { font: FONT_MAIN, size: SZ_MAIN, bold: true },
        paragraph: { spacing: { before: 240, after: 240, line: LINE }, keepNext: true,
          outlineLevel: 2 },
      },
    },
  },
  numbering: {
    config: [
      {
        reference: "gost-num",
        levels: [{
          level: 0, format: LevelFormat.DECIMAL, text: "%1)",
          alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: convertMillimetersToTwip(12.5),
            hanging: convertMillimetersToTwip(5) } } },
        }],
      },
      {
        reference: "gost-bullet",
        levels: [{
          level: 0, format: LevelFormat.BULLET, text: "–",
          alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: convertMillimetersToTwip(12.5),
            hanging: convertMillimetersToTwip(5) } } },
        }],
      },
    ],
  },
  sections: [{
    properties: {
      page: {
        size: { width: convertMillimetersToTwip(210), height: convertMillimetersToTwip(297) },
        margin: {
          top: convertMillimetersToTwip(20),      // 2 см
          bottom: convertMillimetersToTwip(20),   // 2 см
          left: convertMillimetersToTwip(30),     // 3 см (ГОСТ)
          right: convertMillimetersToTwip(15),    // 1.5 см (ГОСТ)
        },
      },
    },
    footers: {
      default: new Footer({
        children: [new Paragraph({
          alignment: AlignmentType.CENTER,
          children: [new TextRun({
            children: [PageNumber.CURRENT],
            font: FONT_MAIN, size: 24,
          })],
        })],
      }),
    },
    children,
  }],
});

Packer.toBuffer(doc).then(buf => {
  const out = path.join(__dirname, "..", "docs", "poyasnitelnaya_zapiska.docx");
  fs.writeFileSync(out, buf);
  console.log("OK:", out, buf.length, "bytes");
});
