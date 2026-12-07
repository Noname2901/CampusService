// «Кітапхана», 1-кеңейту: толтырылған каталог, тақырып/тіл сүзгілері, іздеу, беттеу, дереккөз,
// «Сақтау»/«Сақталғандар» (екі аккаунт, екі құрылғы, екі рет сақтау), жариялаудан алу, телефон, тілдер.
// Іске қосу: NODE_PATH=... PWFILE=<құпиясөз файлы> OUT=<папка> node scripts/uat/library_catalog_run.js
const { chromium, BASE, login } = require('./common.js');
const OUT = process.env.OUT;
const checks = [];
const ok = (name, cond, detail = '') => { checks.push({ name, pass: !!cond, detail }); console.log((cond ? 'PASS ' : 'FAIL ') + name + ' ' + detail); };
async function settle(page) {
  await page.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 400) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); } window.scrollTo(0, 0); });
  await page.waitForTimeout(1200);
}
const titles = async page => page.locator('.library-title').allTextContents();
const noHScroll = async page => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
const go = async (page, sel) => { await Promise.all([page.waitForLoadState(), page.waitForNavigation(), page.click(sel)]); };
// Сыртқы сайттар құм жәшігінен браузерге ашылмайды: жаңа қойындының URL-ын тексеру үшін заглушка.
// (Сілтемелердің өздері бөлек тексерілді: scripts/check_library_links.py, 114/114 HTTP 200.)
const stubExternal = ctx => ctx.route(u => !u.href.startsWith(BASE), r => r.fulfill({ contentType: 'text/html', body: '<title>Source (stub)</title><h1>External source stub</h1>' }));
(async () => {
  const browser = await chromium.launch();
  const S1 = await login(browser, 'S1');
  await stubExternal(S1.ctx);
  const p = S1.page;
  await p.goto(BASE + '/library/');
  const pager = (await p.locator('.pager span').innerText()).trim();
  ok('Каталог толтырылған: 12 карточка, бірнеше бет', (await titles(p)).length === 12 && /^1 \/ \d+$/.test(pager) && +pager.split('/')[1] >= 10, pager);
  await settle(p);
  await p.screenshot({ path: OUT + '/catalog-1440.png', fullPage: true });
  ok('1440: көлденең айналу жоқ', await noHScroll(p));
  // тақырып → тіл
  await go(p, '.library-filters nav >> nth=0 >> a:has-text("Жасанды интеллект")');
  let tags = await p.locator('.library-card .library-tag:not(.library-lang)').allTextContents();
  ok('Тақырып «Жасанды интеллект»: барлық карточка осы тақырыпта', tags.length > 0 && tags.every(t => t.trim() === 'Жасанды интеллект') && /topic=ai/.test(p.url()), `${tags.length} · ${p.url()}`);
  await go(p, '.library-filters nav >> nth=1 >> a:has-text("Русский")');
  let langs = await p.locator('.library-card .library-lang').allTextContents();
  ok('Тіл «Русский» тақырыпты сақтайды', /topic=ai/.test(p.url()) && /lang=ru/.test(p.url()) && langs.length > 0 && langs.every(t => /RU$/.test(t.trim())), `${langs.length} · ${p.url()}`);
  // іздеу сүзгілерді сақтайды
  await go(p, '.library-filters nav >> nth=1 >> a:has-text("English")');
  await p.fill('#library-q', 'learning');
  await Promise.all([p.waitForNavigation(), p.press('#library-q', 'Enter')]);
  const t1 = await titles(p);
  ok('Іздеу «learning» тақырып пен тілді сақтайды', /q=learning/.test(p.url()) && /topic=ai/.test(p.url()) && /lang=en/.test(p.url()) && t1.length > 0 && t1.every(x => /learning/i.test(x)), `${t1.length}: ${t1.join(' | ')}`);
  ok('Табылды жолағы сүзгілерді атайды', /Тақырып: Жасанды интеллект/.test(await p.locator('.library-found').innerText()));
  // беттеу сүзгілерді сақтайды
  await p.goto(BASE + '/library/?topic=programming');
  const firstPage = await titles(p);
  await go(p, '.pager a:has-text("Келесі")');
  const second = await titles(p);
  tags = await p.locator('.library-card .library-tag:not(.library-lang)').allTextContents();
  ok('2-бет: topic=programming сақталды, жазбалар қайталанбайды', /topic=programming/.test(p.url()) && /page=2/.test(p.url()) && tags.every(t => t.trim() === 'Бағдарламалау') && !second.some(x => firstPage.includes(x)), p.url());
  await settle(p);
  await p.screenshot({ path: OUT + '/programming-page2-1440.png', fullPage: true });
  // дереккөзді ашу
  const card = p.locator('.library-card').first();
  const href = await card.locator('a.library-read').getAttribute('href');
  const [popup] = await Promise.all([S1.ctx.waitForEvent('page'), card.locator('a.library-read').click()]);
  await popup.waitForLoadState('load');
  ok('«Оқуға ашу» жаңа қойындыда https дереккөзді ашады', popup.url() === href && href.startsWith('https://'), href);
  await popup.close();
  // сақтау; бір жазбаны екі қойындыдан екі рет сақтау
  const target = (await card.locator('.library-title').innerText()).trim();
  const p2 = await S1.ctx.newPage();
  await p2.goto(p.url());
  await go(p, '.library-card >> nth=0 >> button.library-save');
  ok('Сақтағаннан кейін сол бетке (сүзгі + 2-бет) оралады', /topic=programming/.test(p.url()) && /page=2/.test(p.url()) && /#item-\d+$/.test(p.url()), p.url());
  ok('Батырма «Сақталды», есептегіш 1', /Сақталды/.test(await p.locator('.library-card >> nth=0 >> button.library-save').innerText()) && (await p.locator('.library-count').innerText()).trim() === '1');
  await go(p2, '.library-card >> nth=0 >> button.library-save');
  ok('Ескі қойындыдан қайта сақтау: «тізімде бар», екінші жол жоқ', /тізімінде бар/.test(await p2.locator('.messages, [role=status], .alert').allInnerTexts().then(a => a.join(' '))) && (await p2.locator('.library-count').innerText()).trim() === '1');
  await p2.close();
  await go(p, '.library-tabs a[href="/library/saved/"]');
  ok('S1 «Сақталғандар»: бір жазба', JSON.stringify(await titles(p)) === JSON.stringify([target]), target);
  // екінші аккаунт
  const S2 = await login(browser, 'S2', { mobile: true });
  await S2.page.goto(BASE + '/library/saved/');
  ok('S2: тізім бос (S1 жазбасы көрінбейді)', (await titles(S2.page)).length === 0);
  await S2.page.goto(BASE + '/library/?topic=databases&lang=kk');
  const s2target = (await S2.page.locator('.library-title').first().innerText()).trim();
  await go(S2.page, '.library-card >> nth=0 >> button.library-save');
  await S2.page.goto(BASE + '/library/saved/');
  ok('S2: тек өз жазбасы', JSON.stringify(await titles(S2.page)) === JSON.stringify([s2target]), s2target);
  await p.reload();
  ok('S1: S2 жазбасы көрінбейді', !(await titles(p)).includes(s2target));
  // екінші құрылғы (телефон), сол S1 аккаунты
  const M = await login(browser, 'S1', { mobile: true });
  await stubExternal(M.ctx);
  await M.page.goto(BASE + '/library/saved/');
  ok('S1 телефонда: сол тізім (аккаунтқа байланған)', JSON.stringify(await titles(M.page)) === JSON.stringify([target]));
  await settle(M.page);
  await M.page.screenshot({ path: OUT + '/saved-390.png', fullPage: true });
  ok('390 «Сақталғандар»: көлденең айналу жоқ', await noHScroll(M.page));
  await M.page.goto(BASE + '/library/');
  await settle(M.page);
  await M.page.screenshot({ path: OUT + '/catalog-390.png' });
  ok('390 каталог: көлденең айналу жоқ (чиптер өз жолында айналады)', await noHScroll(M.page));
  await M.page.goto(BASE + '/library/?topic=ai&lang=ru');
  await settle(M.page);
  await M.page.screenshot({ path: OUT + '/filtered-ai-ru-390.png', fullPage: true });
  // жариялаудан алу
  const A = await login(browser, 'A1');
  await A.page.goto(BASE + '/library/manage/?q=' + encodeURIComponent(target));
  await go(A.page, `.news-admin-item:has-text("${target.replace(/"/g, '\\"')}") form[action$="/unpublish/"] button`);
  await p.reload();
  await M.page.goto(BASE + '/library/?q=' + encodeURIComponent(target));
  ok('Жариялаудан алынған жазба «Сақталғандар»-дан жоғалды', (await titles(p)).length === 0 && (await p.locator('.library-count').innerText()).trim() === '0');
  ok('…және каталогтан жоғалды', !(await titles(M.page)).includes(target));
  await A.page.goto(BASE + '/library/manage/?status=unpublished&q=' + encodeURIComponent(target));
  await go(A.page, `.news-admin-item:has-text("${target.replace(/"/g, '\\"')}") form[action$="/publish/"] button`);
  await p.reload();
  ok('Қайта жарияланса, тізімге оралады', JSON.stringify(await titles(p)) === JSON.stringify([target]));
  // тілдер KK → RU → EN, телефон
  for (const [l, topic, save, tab] of [['ru', 'Программирование', 'Сохранить', 'Сохранённые'], ['en', 'Programming', 'Save', 'Saved items'], ['kk', 'Бағдарламалау', 'Сақтау', 'Сақталғандар']]) {
    await M.page.goto(BASE + '/library/');
    await go(M.page, `form.lang-switch button[value=${l}]`);
    const chips = await M.page.locator('.library-filters a').allTextContents();
    const body = await M.page.locator('main').innerText();
    ok(`Тіл ${l}: сүзгі, «${save}», «${tab}»`, chips.includes(topic) && body.includes(save) && body.includes(tab));
    if (l !== 'kk') { await settle(M.page); await M.page.screenshot({ path: OUT + `/catalog-390-${l}.png` }); }
  }
  require('fs').writeFileSync(OUT + '/checks.json', JSON.stringify(checks, null, 1));
  console.log(checks.filter(c => !c.pass).length + ' failed of ' + checks.length);
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
