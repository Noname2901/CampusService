// ЛЗ15 қорғау слайдтарын жасайды: docs/portfolio/CampusService_LZ15_defence.pptx
// Қажет: Node.js 18+ және pptxgenjs 3.12 (репозиторийге кірмейді).
//   npm install --prefix /tmp/deck pptxgenjs@3.12.0
//   NODE_PATH=/tmp/deck/node_modules node docs/portfolio/deck/build.js
// Сандардың дереккөзі: docs/portfolio/plan-vs-fact.md. Сөз мәтіні — docs/portfolio/defence.md.
const path = require("path");
const pptxgen = require("pptxgenjs");

const OUT = path.join(__dirname, "..", "CampusService_LZ15_defence.pptx");

const COL = {
  ink: "0A2E3B", // қою фон
  teal: "0E4D64", // негізгі
  tealSoft: "E6F0F3", // карточка фоны
  amber: "E9A23B", // N/D, допущение
  red: "B8452F", // теріс
  green: "2F7D52", // расталды
  text: "1F2A30",
  muted: "5B6B73",
  white: "FFFFFF",
};
const HEAD = "Cambria";
const BODY = "Calibri";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 × 7.5 дюйм
pres.title = "CampusService — ЛЗ15 қорғау";
pres.author = "CampusService командасы";
pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };

const FOOT = "CampusService · ЛЗ15 · 2026";

pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: COL.white },
  objects: [
    { text: { text: FOOT, options: { x: 0.6, y: 7.0, w: 6, h: 0.3, fontFace: BODY, fontSize: 10, color: COL.muted } } },
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 10.4, h: 0.9, fontFace: HEAD, fontSize: 30, bold: true, color: COL.ink, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "time", type: "body", x: 11.0, y: 0.5, w: 1.75, h: 0.55, fontFace: BODY, fontSize: 14, bold: true, color: COL.teal, align: "right", valign: "middle", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontFace: BODY, fontSize: 10, color: COL.muted, align: "right" },
});

pres.defineSlideMaster({
  title: "DARK",
  background: { color: COL.ink },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.0, w: 11.7, h: 1.4, fontFace: HEAD, fontSize: 48, bold: true, color: COL.white, align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.5, w: 11.7, h: 1.2, fontFace: BODY, fontSize: 22, color: "CFE3EA", align: "left", margin: 0 }, text: "" } },
  ],
});

function content(title, time) {
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText(title, { placeholder: "title" });
  s.addText(time, { placeholder: "time" });
  return s;
}

function card(s, name, x, y, w, h, fill) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { objectName: name, x, y, w, h, fill: { color: fill || COL.tealSoft }, line: { color: fill || COL.tealSoft }, rectRadius: 0.12 });
}

function tag(s, name, text, x, y, color) {
  s.addText(text, { objectName: name, isTextBox: true, x, y, w: 1.9, h: 0.32, fontSize: 11, bold: true, color: COL.white, fill: { color }, align: "center", valign: "middle", margin: 0 });
}

function stat(s, name, x, y, w, value, label, color) {
  card(s, name + "-bg", x, y, w, 2.1);
  s.addText(value, { objectName: name + "-v", isTextBox: true, x: x + 0.25, y: y + 0.25, w: w - 0.5, h: 0.95, fontFace: HEAD, fontSize: 40, bold: true, color: color || COL.teal, margin: 0, valign: "middle" });
  s.addText(label, { objectName: name + "-l", isTextBox: true, x: x + 0.25, y: y + 1.2, w: w - 0.5, h: 0.75, fontSize: 14, color: COL.text, margin: 0, valign: "top" });
}

// 1. Титул
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("CampusService", { placeholder: "title" });
  s.addText("Университет аудиторияларындағы техникалық өтінімдер сервисі · ЛЗ15 қорытынды қорғау, 15 минут", { placeholder: "body" });
  s.addText("https://campusservice.onrender.com", { objectName: "url", isTextBox: true, x: 0.8, y: 5.2, w: 8, h: 0.45, fontSize: 16, color: COL.amber, margin: 0 });
  s.addNotes("0:00. Сәлемдесу, жобаның атауы. Команданы соңында таныстырамыз. Мәтін: docs/portfolio/defence.md, 3-бөлім.");
}

// 2. Мәселе
{
  const s = content("Мәселе: өтінімнің иесі мен мәртебесі жоқ", "0:00–1:00");
  stat(s, "s-week", 0.6, 1.6, 3.85, "20 / апта", "өтінім саны");
  stat(s, "s-min", 4.74, 1.6, 3.85, "12 мин", "бір өтінімді қолмен тіркеу");
  stat(s, "s-vis", 8.88, 1.6, 3.85, "0", "өтінім мәртебесін көретін адам");
  tag(s, "t1", "ДОПУЩЕНИЕ", 2.3, 1.75, COL.amber);
  tag(s, "t2", "ДОПУЩЕНИЕ", 6.44, 1.75, COL.amber);
  s.addText(
    [
      { text: "Мақсат: ", options: { bold: true } },
      { text: "әр өтінімнің бір арнасы, бір жауаптысы және көрінетін мәртебесі болсын." },
    ],
    { objectName: "goal", isTextBox: true, x: 0.6, y: 4.15, w: 12.1, h: 0.6, fontSize: 20, color: COL.text, margin: 0 }
  );
  s.addText("«Нұр» университеті — шартты оқу орны. 20 өтінім мен 12 минут — ЛЗ3 допущениесі. Пилоттық өлшем жүргізілмеген.", { objectName: "src", isTextBox: true, x: 0.6, y: 5.0, w: 12.1, h: 0.5, fontSize: 14, color: COL.muted, margin: 0 });
  s.addNotes("Допущениені факт ретінде айтпаймыз. Дереккөз: finmodel.ods, 02-парақ; product-plan.md, 2-бөлім.");
}

// 3. Демо
{
  const s = content("Тірі демо: өтінімнің толық циклі", "1:00–5:00");
  const steps = [
    ["Студент", "Өтінім береді", "C-101 · PC-07 → NUR-… «Жаңа»", "А терезесі"],
    ["Әкімші", "Тағайындайды", "Кезек → сүзгі → IT маманы", "Ә терезесі"],
    ["IT маманы", "Шешеді", "Кезек → «Маған тағайындалған» → «Шешілді»", "Б терезесі"],
    ["Студент", "Жабады", "Растау → «Жабылды» → есеп", "А терезесі"],
  ];
  const w = 2.75, gap = 0.37;
  steps.forEach((st, i) => {
    const x = 0.6 + i * (w + gap);
    card(s, "step" + i, x, 1.7, w, 3.05);
    s.addShape(pres.shapes.OVAL, { objectName: "num" + i, x: x + 0.25, y: 1.95, w: 0.6, h: 0.6, fill: { color: COL.teal }, line: { color: COL.teal } });
    s.addText(String(i + 1), { objectName: "numt" + i, isTextBox: true, x: x + 0.25, y: 1.95, w: 0.6, h: 0.6, fontSize: 20, bold: true, color: COL.white, align: "center", valign: "middle", margin: 0 });
    s.addText(st[0], { objectName: "role" + i, isTextBox: true, x: x + 0.25, y: 2.75, w: w - 0.5, h: 0.45, fontFace: HEAD, fontSize: 20, bold: true, color: COL.ink, margin: 0 });
    s.addText(st[1], { objectName: "act" + i, isTextBox: true, x: x + 0.25, y: 3.2, w: w - 0.5, h: 0.4, fontSize: 16, bold: true, color: COL.teal, margin: 0 });
    s.addText(st[2], { objectName: "det" + i, isTextBox: true, x: x + 0.25, y: 3.6, w: w - 0.5, h: 0.75, fontSize: 14, color: COL.text, margin: 0, valign: "top" });
    s.addText(st[3], { objectName: "win" + i, isTextBox: true, x: x + 0.25, y: 4.4, w: w - 0.5, h: 0.3, fontSize: 12, color: COL.muted, margin: 0 });
    if (i < 3) s.addText("→", { objectName: "arr" + i, isTextBox: true, x: x + w, y: 2.85, w: gap, h: 0.5, fontSize: 22, bold: true, color: COL.teal, align: "center", margin: 0 });
  });
  s.addText(
    [
      { text: "Production: ", options: { bold: true } },
      { text: "Render, HTTPS, PostgreSQL. Цикл CI-да бір сквозной тестпен өтеді; 03.12.2026-да екі құрылғыда өтті (NUR-2026-00005, иесінің растауы).", options: { breakLine: true } },
      { text: "IT маманы: ", options: { bold: true } },
      { text: "ортақ кезекті көреді, бірақ жұмысқа алу мен шешу — тек өзіне тағайындалғанда (басқасына 403, NFR-05).", options: { breakLine: true } },
      { text: "Запас: ", options: { bold: true } },
      { text: "Б — жергілікті docker compose; В — алдын ала жазылған видео; Г — 4 скриншот." },
    ],
    { objectName: "demo-note", isTextBox: true, x: 0.6, y: 5.15, w: 12.1, h: 1.2, fontSize: 15, color: COL.text, margin: 0, paraSpaceAfter: 6 }
  );
  s.addNotes("Демо сценарийі мен уақыты: defence.md, 2-бөлім. IT маманы ортақ кезекті және кез келген карточканы көреді, бірақ жұмысқа алу мен шешу батырмалары тек өзіне тағайындалған өтінімде; тікелей сұрау 403 (test_only_assigned_specialist_works_on_request). Сайт 20 секундта ашылмаса, бірден запас нұсқаға өтеміз.");
}

// 4. Бизнес-кейс
{
  const s = content("Бизнес-кейс: екі модель, екі жауап", "5:00–7:00");
  card(s, "lz3", 0.6, 1.6, 5.9, 3.3);
  card(s, "lz8", 6.83, 1.6, 5.9, 3.3);
  s.addText("ЛЗ3 қаржы моделі, 3 жыл", { objectName: "lz3-h", isTextBox: true, x: 0.9, y: 1.8, w: 5.3, h: 0.45, fontFace: HEAD, fontSize: 20, bold: true, color: COL.ink, margin: 0 });
  s.addText("+79,6%", { objectName: "lz3-v", isTextBox: true, x: 0.9, y: 2.35, w: 5.3, h: 0.9, fontFace: HEAD, fontSize: 44, bold: true, color: COL.green, margin: 0 });
  s.addText("ROI · TCO 445 519 ₸ · эффект 800 000 ₸ · өтелу 14,8 ай · NPV 211 729 ₸", { objectName: "lz3-d", isTextBox: true, x: 0.9, y: 3.35, w: 5.3, h: 0.8, fontSize: 15, color: COL.text, margin: 0, valign: "top" });
  s.addText("ЛЗ8 бюджетімен, 1-жыл", { objectName: "lz8-h", isTextBox: true, x: 7.13, y: 1.8, w: 5.3, h: 0.45, fontFace: HEAD, fontSize: 20, bold: true, color: COL.ink, margin: 0 });
  s.addText("≈ −90%", { objectName: "lz8-v", isTextBox: true, x: 7.13, y: 2.35, w: 5.3, h: 0.9, fontFace: HEAD, fontSize: 44, bold: true, color: COL.red, margin: 0 });
  s.addText("ROI · бюджет 2 707 100 ₸ / 12 ай · эффект 266 667 ₸/жыл", { objectName: "lz8-d", isTextBox: true, x: 7.13, y: 3.35, w: 5.3, h: 0.8, fontSize: 15, color: COL.text, margin: 0, valign: "top" });
  tag(s, "t-a1", "ДОПУЩЕНИЕ", 4.3, 4.35, COL.amber);
  tag(s, "t-a2", "ДОПУЩЕНИЕ", 10.53, 4.35, COL.amber);
  s.addText(
    [
      { text: "Шешім — жалғастыру. ", options: { bold: true } },
      { text: "Нақты ақша шығыны тек хостинг (есеп ≈ $14,30/ай, факт N/D). Пилотқа дейін 1 апта өлшеу міндетті: өлшемсіз ROI факт ретінде айтылмайды." },
    ],
    { objectName: "decision", isTextBox: true, x: 0.6, y: 5.2, w: 12.1, h: 0.9, fontSize: 16, color: COL.text, margin: 0 }
  );
  s.addNotes("Теріс ROI-ды жасырмаймыз. Екі модельдің кірістері әртүрлі: 800 өтінім/жыл (ЛЗ3) және 12 000 өтінім/жыл (ЛЗ8). Дереккөз: plan-vs-fact.md, 2-бөлім.");
}

// 5. Жоспар → факт
{
  const s = content("Жоспар → факт: екі ірі ауытқу", "7:00–9:00");
  const H = (t) => ({ text: t, options: { bold: true, color: COL.white, fill: { color: COL.teal } } });
  const nd = (t) => ({ text: t, options: { bold: true, color: COL.amber } });
  const bad = (t) => ({ text: t, options: { bold: true, color: COL.red } });
  const rows = [
    [H("Көрсеткіш"), H("Жоспар"), H("Факт"), H("Ауытқу")],
    ["I1: өтінім және кезек", "03.11.2026", "01.12.2026", bad("+28 күн")],
    ["Monte Carlo P85 (14 тарих)", "04.11.2026", "01.12.2026", bad("+27 күн")],
    ["MVP көлемі", "14 тарих", "сквозной тест өтеді; әр тарихқа тест бар", nd("GWT аудиті жоқ")],
    ["R2 (CS-15–CS-18)", "4 тарих", "CS-18 ішінара: авторға хат жоқ", bad("3 жоқ")],
    ["Еңбек / резерв", "100 сағ / 18 сағ", nd("N/D"), nd("N/D")],
    ["Бюджет 12 ай", "2 707 100 ₸", nd("N/D"), nd("N/D")],
    ["UAT", "11 сценарий + сыртқы", "4 / 11, сыртқы жоқ", bad("−7")],
    ["Метрика 12 → 4 мин", "30.11.2026", nd("өлшенбеген"), nd("N/D")],
  ];
  s.addTable(rows, { objectName: "pvf", x: 0.6, y: 1.5, colW: [2.6, 1.9, 2.4, 1.3], fontSize: 14, color: COL.text, border: { type: "solid", pt: 0.75, color: "C9D6DB" }, rowH: 0.48, valign: "middle", margin: [0.04, 0.08, 0.04, 0.08] });
  card(s, "why1", 9.15, 1.5, 3.58, 2.05);
  card(s, "why2", 9.15, 3.75, 3.58, 2.05);
  s.addText([{ text: "1. Мерзім", options: { bold: true, breakLine: true } }, { text: "Код 01.12-де басталды. Болжам методичканың шартты деректерімен жасалған." }], { objectName: "why1-t", isTextBox: true, x: 9.4, y: 1.65, w: 3.1, h: 1.8, fontSize: 14, color: COL.text, margin: 0, valign: "top", paraSpaceAfter: 4 });
  s.addText([{ text: "2. Өлшенбегендер", options: { bold: true, breakLine: true } }, { text: "Еңбек, бюджет, CFR, MTTR, бизнес-метрика — N/D. Өлшеу басынан жоспарланбады." }], { objectName: "why2-t", isTextBox: true, x: 9.4, y: 3.9, w: 3.1, h: 1.8, fontSize: 14, color: COL.text, margin: 0, valign: "top", paraSpaceAfter: 4 });
  s.addText("Толық кесте (23 жол) және тарихтар бойынша тесттер: docs/portfolio/plan-vs-fact.md", { objectName: "pvf-src", isTextBox: true, x: 0.6, y: 6.1, w: 8.2, h: 0.4, fontSize: 12, color: COL.muted, margin: 0 });
  s.addNotes("Тек екі ауытқуды егжей-тегжейлі айтамыз: мерзім және өлшенбеген көрсеткіштер. GitHub күндері UTC бойынша. MVP туралы: «14/14 толық орындалды» демейміз — сквозной тест өтеді, әр тарихқа CI тесті бар, бірақ GWT бойынша аудит пен сыртқы UAT жоқ. CS-18 ішінара: outbox пен 3 қайталау бар; өтінім берушіге мәртебе өзгергенде хат және email келісімі жоқ.");
}

// 6. Ағын және DORA
{
  const s = content("Ағын және DORA: GitHub пен Render", "9:00–11:00");
  s.addChart(
    pres.charts.BAR,
    [{ name: "Біріктірілген PR", labels: ["28.09", "05.10", "12.10", "19.10", "26.10", "02.11", "09.11", "16.11", "23.11", "30.11"], values: [8, 1, 1, 0, 0, 0, 0, 0, 0, 19] }],
    {
      objectName: "pr-weekly", x: 0.6, y: 1.5, w: 6.3, h: 4.1, barDir: "col", chartColors: [COL.teal],
      showTitle: true, title: "Апта сайын біріктірілген PR (дүйсенбіден)", titleFontSize: 14, titleColor: COL.text, titleFontFace: BODY,
      showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 12, dataLabelColor: COL.text, dataLabelFontFace: BODY,
      catAxisLabelColor: COL.muted, valAxisLabelColor: COL.muted, catAxisLabelFontSize: 11, valAxisLabelFontSize: 11, catAxisLabelFontFace: BODY, valAxisLabelFontFace: BODY,
      valGridLine: { color: "E3E9EC", size: 0.5 }, catGridLine: { style: "none" }, showLegend: false,
    }
  );
  const tiles = [
    ["5,5 / күн", "Deploy жиілігі (02–03.12)", COL.teal],
    ["3,5 мин", "Lead time, медиана", COL.teal],
    ["N/D", "CFR және MTTR", COL.amber],
    ["3 / 11", "CI аяқталмай басталған deploy", COL.red],
  ];
  tiles.forEach((t, i) => {
    const x = 7.2 + (i % 2) * 2.8, y = 1.5 + Math.floor(i / 2) * 2.05;
    card(s, "tile" + i, x, y, 2.6, 1.85);
    s.addText(t[0], { objectName: "tile-v" + i, isTextBox: true, x: x + 0.2, y: y + 0.2, w: 2.2, h: 0.8, fontFace: HEAD, fontSize: 30, bold: true, color: t[2], margin: 0, valign: "middle" });
    s.addText(t[1], { objectName: "tile-l" + i, isTextBox: true, x: x + 0.2, y: y + 1.0, w: 2.2, h: 0.7, fontSize: 13, color: COL.text, margin: 0, valign: "top" });
  });
  s.addText("PR циклі 29.11–05.12: медиана 0,2 сағ, p85 2,0 сағ — ревью кезегі жоқ. ЛЗ9 «3 → 5» GitHub-пен расталмады.", { objectName: "flow-note", isTextBox: true, x: 0.6, y: 5.8, w: 12.1, h: 0.5, fontSize: 14, color: COL.text, margin: 0 });
  s.addNotes("Қараша айындағы 6 нөлдік апта — мерзім кешігуінің көрінісі. Дереккөз: docs/pm/dashboard.md (05.12 суреті), docs/dora/dashboard.md.");
}

// 7. Тәуекелдер және «Бағдар»
{
  const s = content("Тәуекелдер және «Бағдар» шешімі", "11:00–13:00");
  const risks = [
    ["R-20 · 16", "Уақыт жетпеуі", "Іске асты: сыртқы UAT, 7.1 скриншоттары қалды", COL.red],
    ["R-16 · 16", "Білім бір адамда", "Іске асты: коммиттер — бір адам + ИИ", COL.red],
    ["R-13 · 8", "Жүктеме", "Тест стенді: NFR-01, 03 өтпеді", COL.amber],
  ];
  risks.forEach((r, i) => {
    const y = 1.5 + i * 1.45;
    card(s, "risk" + i, 0.6, y, 6.6, 1.3);
    s.addText(r[0], { objectName: "risk-id" + i, isTextBox: true, x: 0.85, y: y + 0.15, w: 1.6, h: 1.0, fontFace: HEAD, fontSize: 18, bold: true, color: r[3], margin: 0, valign: "middle" });
    s.addText([{ text: r[1], options: { bold: true, breakLine: true } }, { text: r[2] }], { objectName: "risk-t" + i, isTextBox: true, x: 2.55, y: y + 0.12, w: 4.5, h: 1.06, fontSize: 15, color: COL.text, margin: 0, valign: "middle" });
  });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { objectName: "bagdar-bg", x: 7.5, y: 1.5, w: 5.23, h: 4.2, fill: { color: COL.ink }, line: { color: COL.ink }, rectRadius: 0.12 });
  s.addText("«Бағдар»: енгізбейміз", { objectName: "bagdar-h", isTextBox: true, x: 7.8, y: 1.7, w: 4.7, h: 0.55, fontFace: HEAD, fontSize: 22, bold: true, color: COL.white, margin: 0 });
  s.addText(
    [
      { text: "macro-F1 0,979 — бірақ критерий орындалмады", options: { bullet: true, breakLine: true } },
      { text: "computer санатында ережелерден төмен", options: { bullet: true, breakLine: true } },
      { text: "эталонды тәуелсіз адам белгілемеген", options: { bullet: true, breakLine: true } },
      { text: "статус-есеп: түзетусіз жарамды черновик 0 / 12", options: { bullet: true, breakLine: true } },
      { text: "ADR-0002 Proposed: қайта қарау — тәуелсіз белгілеуден кейін", options: { bullet: true } },
    ],
    { objectName: "bagdar-t", isTextBox: true, x: 7.8, y: 2.35, w: 4.7, h: 3.2, fontSize: 15, color: "DCEBF0", margin: 0, valign: "top", paraSpaceAfter: 6 }
  );
  s.addNotes("20 тәуекелдің тек үшеуін атаймыз. Дереккөз: raid_log.md, ADR-0002, ЛЗ13 журналы.");
}

// 8. Сабақтар
{
  const s = content("Үш басты сабақ", "13:00–14:30");
  const ls = [
    ["Мерзімді өз деректерімізбен болжаймыз", "Бөтен деректегі Monte Carlo P85: 04.11 → факт 01.12. Өз тарихымыз болмаса — «допущение» деп атаймыз."],
    ["Әр жоспарлық санға «кім және қалай өлшейді» деп жазамыз", "Еңбек, бюджет, CFR, MTTR, 12 → 4 мин — N/D. Timesheet, инцидент журналы, төлемдер тізілімі — бірінші аптадан."],
    ["Модель мәтін жазады, скрипт есептейді, адам тексереді", "0 / 12 черновик түзетусіз жарамды. ЛЗ9 кестесі де тексерусіз қате болып шықты."],
  ];
  ls.forEach((l, i) => {
    const y = 1.5 + i * 1.6;
    card(s, "lesson" + i, 0.6, y, 12.13, 1.4);
    s.addShape(pres.shapes.OVAL, { objectName: "lnum" + i, x: 0.85, y: y + 0.35, w: 0.7, h: 0.7, fill: { color: COL.teal }, line: { color: COL.teal } });
    s.addText(String(i + 1), { objectName: "lnumt" + i, isTextBox: true, x: 0.85, y: y + 0.35, w: 0.7, h: 0.7, fontSize: 22, bold: true, color: COL.white, align: "center", valign: "middle", margin: 0 });
    s.addText([{ text: l[0], options: { bold: true, fontSize: 18, color: COL.ink, breakLine: true } }, { text: l[1], options: { fontSize: 15, color: COL.text } }], { objectName: "lesson-t" + i, isTextBox: true, x: 1.85, y: y + 0.12, w: 10.6, h: 1.16, margin: 0, valign: "middle", paraSpaceAfter: 4 });
  });
  s.addText("Барлығы 12 сабақ; командалық ретроспективада расталуы керек: docs/portfolio/lessons-learned.md", { objectName: "ll-src", isTextBox: true, x: 0.6, y: 6.35, w: 12.1, h: 0.4, fontSize: 12, color: COL.muted, margin: 0 });
  s.addNotes("Әр сабақ — мінез-құлықтың өзгерісі, тілек емес.");
}

// 9. Тапсыру
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Не тапсырылды, не қалды", { placeholder: "title" });
  s.addText(
    [
      { text: "Тапсырылды: ", options: { bold: true, color: COL.white } },
      { text: "production сайты · код және 333 тест · CI · 15 позициялық портфолио · runbook", options: { breakLine: true } },
      { text: "15.12.2026 дейін: ", options: { bold: true, color: COL.amber } },
      { text: "v0.1.0 тегі · 7.1 скриншоттары · сыртқы UAT · финалдық ретроспектива" },
    ],
    { placeholder: "body", paraSpaceAfter: 10 }
  );
  s.addText("Рахмет! Сұрақтарыңызды күтемін.", { objectName: "thanks", isTextBox: true, x: 0.8, y: 5.4, w: 11.7, h: 0.6, fontFace: HEAD, fontSize: 26, bold: true, color: COL.white, margin: 0 });
  s.addNotes("13:00–15:00 бөлігінің соңы. Команданы осы жерде таныстыру: Нурсейит, Нұрлыбек, Қуаныш (рөлдері — team-raci.md).");
}

pres.writeFile({ fileName: OUT }).then((f) => console.log("written", f));
