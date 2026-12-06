// UAT тест стендінде (ЛЗ11, I03): S1, S2, T1, IT1, IT2, A1 аккаунттары uat-<рөл>@nur.example.
// Құпиясөз файлдан: PWFILE=<файл>; IT2_PK=<IT2 id>. Репозиторийде құпиясөз сақталмайды.
// Іске қосу: NODE_PATH=<playwright> PWFILE=... IT2_PK=... node scripts/uat/stand_run.js
const { chromium, BASE, login, pick } = require('./common');
const fs = require('fs');
const OUT = (process.env.OUT_DIR || __dirname + '/shots') + '/'; fs.mkdirSync(OUT, { recursive: true });
const R = { checks: [], tickets: {}, shots: [] };
const now = () => new Date().toLocaleString('ru-RU', { timeZone: 'Asia/Almaty' });
function check(id, step, ok, actual) { R.checks.push({ id, step, ok: !!ok, actual }); console.log(ok ? 'PASS' : 'FAIL', id, step, '|', actual); }
const num = async p => ((await p.locator('h1').first().textContent()).match(/NUR-\d{4}-\d{5}/) || [null])[0];
const status = async p => (await p.locator('.ticket-head .status-badge').first().textContent()).trim();
const hist = async p => p.locator('ol.timeline > li').count();
const forms = async (p, pk) => (await p.locator(`form[action^="/requests/${pk}/"]`).evaluateAll(fs => fs.map(f => f.getAttribute('action').split('/')[3]))).sort();
async function post(p, path, data) {
  const csrf = (await p.context().cookies()).find(c => c.name === 'csrftoken').value;
  const r = await p.request.post(BASE + path, { form: { csrfmiddlewaretoken: csrf, ...data }, maxRedirects: 0, headers: { Referer: BASE + path } });
  return r.status();
}
async function shot(p, selectors, file, note) {
  const boxes = [];
  for (const s of selectors) { const l = p.locator(s).first(); await l.scrollIntoViewIfNeeded(); }
  await p.evaluate(() => window.scrollTo(0, 0));
  for (const s of selectors) { const b = await p.locator(s).first().boundingBox(); if (b) boxes.push(b); }
  const x = Math.max(0, Math.min(...boxes.map(b => b.x)) - 12), y = Math.max(0, Math.min(...boxes.map(b => b.y)) - 12);
  const x2 = Math.max(...boxes.map(b => b.x + b.width)) + 12, y2 = Math.max(...boxes.map(b => b.y + b.height)) + 12;
  const text = (await Promise.all(selectors.map(s => p.locator(s).first().innerText()))).join('\n');
  if (/@|password|құпиясөз|token|postgres:\/\//i.test(text)) throw new Error('sensitive text in ' + file);
  await p.screenshot({ path: OUT + file, clip: { x, y, width: Math.min(x2, p.viewportSize().width) - x, height: y2 - y }, fullPage: true });
  R.shots.push({ file, note, viewport: p.viewportSize() });
}
async function create(p, desc, room = 'C-101', ws = 'PC-07') {
  await p.goto(BASE + '/requests/new/');
  await pick(p, 'building', o => o.v === 'C');
  await pick(p, 'floor', o => o.v === '1');
  await pick(p, 'room', o => o.t.includes(room));
  if (ws) await pick(p, 'workstation', o => o.t.includes(ws));
  await pick(p, 'category', o => o.v !== '' && /Компьютер/.test(o.t));
  await p.fill('textarea[name=description]', desc);
  await Promise.all([p.waitForNavigation(), p.click('form.ticket-form button.btn-primary')]);
  return { pk: +p.url().match(/requests\/(\d+)\//)[1], number: await num(p), status: await status(p) };
}
const card = (p, pk) => p.goto(`${BASE}/requests/${pk}/`);

(async () => {
  const b = await chromium.launch();
  R.browser = 'Chromium ' + b.version(); R.start = now();
  const S1 = await login(b, 'S1'), S1m = await login(b, 'S1', { mobile: true }), S2 = await login(b, 'S2'), T1 = await login(b, 'T1');
  const IT1 = await login(b, 'IT1'), IT2 = await login(b, 'IT2'), A1 = await login(b, 'A1'), G = await login(b, null);

  // ---- дайындық: өтінімдер
  const A = await create(S1.page, 'UAT-02/09: PC-07 экраны жыпылықтайды (тест)');
  const Rt = await create(S1.page, 'UAT-06/07: PC-03 қосылмайды (тест)', 'C-101', 'PC-03');
  const C = await create(S2.page, 'UAT-02: S2 өтінімі, PC-05 пернетақтасы істемейді (тест)', 'C-101', 'PC-05');
  R.tickets = { A, R: Rt, C };
  console.log(JSON.stringify(R.tickets));
  // A1 тағайындайды, IT1 шешеді
  await card(A1.page, Rt.pk);
  await A1.page.locator('select[name=specialist]').selectOption({ label: (await A1.page.locator('select[name=specialist] option').allTextContents()).find(t => t.includes('IT1')) });
  await Promise.all([A1.page.waitForNavigation(), A1.page.click(`form[action="/requests/${Rt.pk}/assign/"] button`)]);
  await card(IT1.page, Rt.pk);
  await Promise.all([IT1.page.waitForNavigation(), IT1.page.click(`form[action="/requests/${Rt.pk}/start/"] button`)]);
  await IT1.page.fill('#solve-text', 'Қуат кабелі ауыстырылды');
  await Promise.all([IT1.page.waitForNavigation(), IT1.page.click(`form[action="/requests/${Rt.pk}/solve/"] button`)]);
  check('prep', 'R → Шешілді', (await status(IT1.page)) === 'Шешілді', await status(IT1.page));

  // ---- UAT-02
  let p = S1.page; await p.goto(BASE + '/requests/my/');
  const rows = await p.locator('table.ticket-table tbody tr').evaluateAll(rs => rs.map(r => ({ n: (r.innerText.match(/NUR-\d{4}-\d{5}/) || [''])[0], s: (r.querySelector('.status-badge') || {}).textContent?.trim(), href: r.querySelector('a')?.getAttribute('href') })));
  check('UAT-02', '1: S1 тізімінде тек өз өтінімдері', rows.length === 2 && rows.every(r => [A.number, Rt.number].includes(r.n)), JSON.stringify(rows.map(r => r.n + ':' + r.s)));
  check('UAT-02', '1: жаңасы жоғарыда', rows[0]?.n === Rt.number, rows.map(r => r.n).join(', '));
  check('UAT-02', '2: S2 өтінімі тізімде жоқ', !(await p.content()).includes(C.number), C.number + ' жоқ');
  await shot(p, ['main .page-head, main h1', 'table.ticket-table'], 'uat02-my-requests-1440-kk.png', 'S1 «Менің өтінімдерім»');
  for (const r of rows) { await p.goto(BASE + r.href); const s = await status(p); check('UAT-02', `3: ${r.n} тізім/карточка мәртебесі`, s === r.s, `тізім «${r.s}», карточка «${s}»`); }

  // ---- UAT-10 (R «Шешілді»)
  const h0 = await (async () => { await card(S1.page, Rt.pk); return hist(S1.page); })();
  const f = {};
  for (const [k, u] of Object.entries({ S1, IT1, IT2, A1 })) { await card(u.page, Rt.pk); f[k] = await forms(u.page, Rt.pk); }
  R.forms_solved = f; console.log('forms', JSON.stringify(f));
  check('UAT-10', 'UI: S1 (автор) — растау, қайта ашу, түсініктеме', ['comment','confirm','reopen'].every(a => f.S1.includes(a)) && !['assign','start','solve'].some(a => f.S1.includes(a)), f.S1.join(','));
  check('UAT-10', 'UI: IT1 — растау/қайта ашу/тағайындау жоқ', !['confirm','reopen','assign','start','solve'].some(a => f.IT1.includes(a)), f.IT1.join(','));
  check('UAT-10', 'UI: IT2 (тағайындалмаған) — әрекет те, түсініктеме де жоқ', !['confirm','reopen','assign','start','solve','comment'].some(a => f.IT2.includes(a)), f.IT2.join(',') || '—');
  check('UAT-10', 'UI: A1 — растау/қайта ашу жоқ', !['confirm','reopen'].some(a => f.A1.includes(a)), f.A1.join(',') || '—');
  const s1 = await post(S2.page, `/requests/${Rt.pk}/confirm/`, {}); check('UAT-10', '1: S2 /confirm/ POST', s1 === 403, s1);
  const s2 = await post(S2.page, `/requests/${Rt.pk}/reopen/`, { text: 'бөтен себеп' }); check('UAT-10', '2: S2 /reopen/ POST', s2 === 403, s2);
  const s3 = await post(IT2.page, `/requests/${Rt.pk}/comment/`, { text: 'бөтен түсініктеме' }); check('UAT-10', '3: IT2 /comment/ POST', s3 === 403, s3);
  const s4 = await post(A1.page, `/requests/${Rt.pk}/confirm/`, {}); check('UAT-10', '4: A1 /confirm/ POST', s4 === 403, s4);
  const s5 = await post(IT1.page, `/requests/${Rt.pk}/confirm/`, {}); check('UAT-10', '4: IT1 /confirm/ POST', s5 === 403, s5);
  await card(S1.page, Rt.pk);
  check('UAT-10', '5: мәртебе, тарих, түсініктемелер өзгермеді', (await status(S1.page)) === 'Шешілді' && (await hist(S1.page)) === h0 && !(await S1.page.content()).includes('бөтен'), `${await status(S1.page)}, тарих ${await hist(S1.page)}/${h0}`);

  // ---- UAT-07 (mobile)
  p = S1m.page; await card(p, Rt.pk); const h7 = await hist(p);
  await p.fill('#reopen-text', '');
  const [resp] = await Promise.all([p.waitForResponse(r => r.url().endsWith(`/requests/${Rt.pk}/reopen/`)), p.click(`form[action="/requests/${Rt.pk}/reopen/"] button`)]);
  await p.waitForLoadState();
  const body7 = await p.content();
  check('UAT-07', '1: қате хабар, HTTP 422', resp.status() === 422 && body7.includes('Мәселе неге шешілмегенін жазыңыз.'), `HTTP ${resp.status()}`);
  await shot(p, ['.messages', '.ticket-head', 'section.actions'], 'uat07-reopen-empty-error-390-kk.png', 'S1, себеп бос');
  await card(p, Rt.pk);
  check('UAT-07', '2: мәртебе «Шешілді», тарихта жаңа жазба жоқ', (await status(p)) === 'Шешілді' && (await hist(p)) === h7, `${await status(p)}, тарих ${await hist(p)}/${h7}`);

  // ---- UAT-06
  p = S1.page; await card(p, Rt.pk);
  const reason = '5 минуттан кейін қайта сөнеді';
  await p.fill('#reopen-text', reason);
  await Promise.all([p.waitForNavigation(), p.click(`form[action="/requests/${Rt.pk}/reopen/"] button`)]);
  const facts = await p.locator('dl.facts').innerText();
  check('UAT-06', '2: мәртебе «Жұмыста»', (await status(p)) === 'Жұмыста', await status(p));
  check('UAT-06', '2: жауапты — бұрынғы IT1', /Жауапты\s*\n?\s*IT1/.test(facts), facts.split('\n').filter(l => /IT1|Жауапты/.test(l)).join(' / '));
  const tl = await p.locator('ol.timeline').innerText();
  check('UAT-06', '2: тарихта себеп', tl.includes(reason), tl.split('\n').filter(l => l.includes(reason) || /қайтар/i.test(l)).join(' / '));
  await shot(p, ['.ticket-head', 'aside.history'], 'uat06-reopen-history-1440-kk.png', 'S1, қайта ашу себебі тарихта');
  await IT1.page.goto(BASE + '/notifications/');
  const ntext = await IT1.page.locator('main').innerText();
  check('UAT-06', '2: IT1 хабарлама алды', ntext.includes(Rt.number), ntext.split('\n').filter(l => l.includes(Rt.number)).slice(0, 2).join(' / '));
  await shot(IT1.page, ['main .page-head, main h1', `main li:has-text("${Rt.number}")`], 'uat06-it1-notification-1440-kk.png', 'IT1 хабарламасы');
  await card(IT1.page, Rt.pk);
  await IT1.page.fill('#solve-text', 'Қуат блогы ауыстырылды, 30 минут тексерілді');
  await Promise.all([IT1.page.waitForNavigation(), IT1.page.click(`form[action="/requests/${Rt.pk}/solve/"] button`)]);
  await card(p, Rt.pk);
  await Promise.all([p.waitForNavigation(), p.click(`form[action="/requests/${Rt.pk}/confirm/"] button`)]);
  check('UAT-06', '3: қайта шешілді және жабылды', (await status(p)) === 'Жабылды', await status(p));

  // ---- UAT-11
  p = S1m.page; await card(p, Rt.pk); const h11 = await hist(p);
  const f11 = await forms(p, Rt.pk);
  check('UAT-11', '1: қайта ашу, растау, түсініктеме формалары жоқ', !['reopen','confirm','comment'].some(a => f11.includes(a)), f11.join(',') || '—');
  await shot(p, ['.ticket-head', 'aside.history'], 'uat11-closed-390-kk.png', 'S1, жабық өтінім');
  const c1 = await post(S1.page, `/requests/${Rt.pk}/reopen/`, { text: 'тағы да сөнді' }); 
  const c2 = await post(A1.page, `/requests/${Rt.pk}/assign/`, { specialist: process.env.IT2_PK });
  const c3 = await post(S1.page, `/requests/${Rt.pk}/comment/`, { text: 'жабықтан кейін' });
  await card(S1.page, Rt.pk);
  const facts11 = await S1.page.locator('dl.facts').innerText();
  check('UAT-11', '2: S1 /reopen/ POST → 422, «Жабылды»', c1 === 422 && (await status(S1.page)) === 'Жабылды', `HTTP ${c1}, ${await status(S1.page)}`);
  check('UAT-11', '3: A1 /assign/ IT2 POST → 422, жауапты IT1', c2 === 422 && /IT1/.test(facts11) && !/IT2/.test(facts11), `HTTP ${c2}`);
  check('UAT-11', 'қосымша: S1 /comment/ POST', c3 === 422, `HTTP ${c3}`);
  check('UAT-11', 'тарих өзгермеді', (await hist(S1.page)) === h11, `${await hist(S1.page)}/${h11}`);

  // ---- UAT-08 (mobile, kk → ru → en)
  p = S1m.page; await p.goto(BASE + '/requests/my/');
  const before = await p.locator('table.ticket-table tbody tr').count();
  async function noRoom(text) {
    await p.goto(BASE + '/requests/new/');
    await pick(p, 'building', o => o.v === 'C'); await pick(p, 'floor', o => o.v === '1');
    await pick(p, 'category', o => o.v !== '' && /Компьютер|Computer/.test(o.t));
    await p.fill('textarea[name=description]', text);
    await Promise.all([p.waitForNavigation(), p.click('form.ticket-form button.btn-primary')]);
    return { err: (await p.locator('.field-error').allInnerTexts()).join(' | '), kept: await p.inputValue('textarea[name=description]'), url: p.url() };
  }
  let r8 = await noRoom('Мәтін жоғалмауы керек');
  check('UAT-08', '1: аудиториясыз — «Аудиторияны таңдаңыз.», мәтін сақталды', r8.err.includes('Аудиторияны таңдаңыз.') && r8.kept === 'Мәтін жоғалмауы керек' && r8.url.endsWith('/requests/new/'), JSON.stringify(r8));
  await shot(p, ['form.ticket-form'], 'uat08-no-room-error-390-kk.png', 'S1, аудитория таңдалмаған');
  await pick(p, 'room', o => o.t.includes('C-101'));
  await p.fill('textarea[name=description]', '');
  await Promise.all([p.waitForNavigation(), p.click('form.ticket-form button.btn-primary')]);
  let e2 = (await p.locator('.field-error').allInnerTexts()).join(' | ');
  check('UAT-08', '2: сипаттамасыз — «Ақауды сипаттаңыз.»', e2.includes('Ақауды сипаттаңыз.') && p.url().endsWith('/requests/new/'), e2);
  const ta = p.locator('textarea[name=description]');
  check('UAT-08', '3: өрісте maxlength', (await ta.getAttribute('maxlength')) === '2000', await ta.getAttribute('maxlength'));
  await ta.fill('а'.repeat(2000)); await ta.focus(); await p.keyboard.press('End'); await p.keyboard.type('б');
  const typed = (await ta.inputValue()).length;
  check('UAT-08', '3: 2000 таңбадан кейін теру мүмкін емес', typed === 2000, `ұзындық ${typed}`);
  await ta.evaluate(el => { el.removeAttribute('maxlength'); el.value = 'ә'.repeat(2001); });
  await Promise.all([p.waitForNavigation(), p.click('form.ticket-form button.btn-primary')]);
  const e3 = (await p.locator('.field-error').allInnerTexts()).join(' | ');
  check('UAT-08', '3: 2001 таңба (maxlength айналып өтілді) — «Мәтін тым ұзын.», мәтін сақталды', e3.includes('Мәтін тым ұзын.') && (await ta.inputValue()).length === 2001, `${e3}; сақталды ${(await ta.inputValue()).length}`);
  await ta.fill('ғ'.repeat(2000));
  await Promise.all([p.waitForNavigation(), p.click('form.ticket-form button.btn-primary')]);
  const B2000 = /\/requests\/\d+\/$/.test(p.url()) ? { pk: +p.url().match(/requests\/(\d+)\//)[1], number: await num(p) } : null;
  check('UAT-08', '3: дәл 2000 таңба қабылданады (шекара)', !!B2000, B2000 ? B2000.number : p.url());
  R.tickets.B2000 = B2000;
  const langs = { ru: ['Выберите аудиторию.', 'Choose a classroom.'], en: ['Choose a classroom.', 'Аудиторияны таңдаңыз.'] };
  for (const [lang, [want, notWant]] of Object.entries(langs)) {
    await p.goto(BASE + '/requests/new/');
    await Promise.all([p.waitForNavigation(), p.click(`form.lang-switch button[value=${lang}]`)]);
    r8 = await noRoom(lang === 'ru' ? 'Текст не должен потеряться' : 'Text must not be lost');
    check('UAT-08', `4: ${lang} — «${want}»`, r8.err.includes(want) && !r8.err.includes(notWant) && r8.kept.length > 0, JSON.stringify(r8));
    await shot(p, ['form.ticket-form .field-invalid'], `uat08-no-room-error-390-${lang}.png`, `S1, ${lang}`);
  }
  await p.goto(BASE + '/requests/new/');
  await Promise.all([p.waitForNavigation(), p.click('form.lang-switch button[value=kk]')]);
  await p.goto(BASE + '/requests/my/');
  const after = await p.locator('table.ticket-table tbody tr').count();
  check('UAT-08', '5: қате әрекеттерден өтінім жасалмады (тек 2000 таңбалы шекара өтінімі қосылды)', after === before + 1, `${before} → ${after}`);

  // ---- UAT-09 (A)
  const r1 = await S2.page.goto(`${BASE}/requests/${A.pk}/`); const t1 = await S2.page.content();
  check('UAT-09', '1: S2 → 403, мазмұн жоқ', r1.status() === 403 && !t1.includes(A.number) && !t1.includes('жыпылықтайды'), `HTTP ${r1.status()}`);
  await shot(S2.page, ['main'], 'uat09-s2-forbidden-1440-kk.png', 'S2 бөтен өтінімді ашады');
  const r2 = await T1.page.goto(`${BASE}/requests/${A.pk}/`); const t2 = await T1.page.content();
  check('UAT-09', '2: T1 → 403, мазмұн жоқ', r2.status() === 403 && !t2.includes(A.number) && !t2.includes('жыпылықтайды'), `HTTP ${r2.status()}`);
  await G.page.goto(`${BASE}/requests/${A.pk}/`);
  check('UAT-09', '3: қонақ → кіру беті', G.page.url().includes('/accounts/login/'), G.page.url().replace(BASE, ''));
  for (const [k, u] of Object.entries({ IT1, IT2, A1 })) {
    const r = await u.page.goto(`${BASE}/requests/${A.pk}/`);
    check('UAT-09', `4: ${k} → карточка көрінеді`, r.status() === 200 && (await num(u.page)) === A.number, `HTTP ${r.status()}`);
  }
  R.end = now();
  fs.writeFileSync((process.env.OUT_DIR || __dirname) + '/result.json', JSON.stringify(R, null, 2));
  console.log('FAILS', R.checks.filter(c => !c.ok).length, R.start, R.end, R.browser);
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
