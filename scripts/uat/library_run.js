const { chromium, BASE, login } = require('./common.js');
const OUT = process.env.OUT;
const checks = [];
const ok = (name, cond, detail='') => { checks.push({ name, pass: !!cond, detail }); console.log((cond?'PASS ':'FAIL ')+name+' '+detail); };
async function settle(page) {
  await page.evaluate(async () => { for (let y=0; y<document.body.scrollHeight; y+=400) { window.scrollTo(0,y); await new Promise(r=>setTimeout(r,80)); } window.scrollTo(0,0); });
  await page.waitForTimeout(1200);
}
const titles = async page => page.locator('.library-title').allTextContents();
const noHScroll = async page => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
(async () => {
  const browser = await chromium.launch();
  const A = await login(browser, 'A1');
  const St = await login(browser, 'S1');
  // Внешний сайт из песочницы недоступен: заглушка, чтобы проверить URL новой вкладки.
  await St.ctx.route('https://example.com/**', r => r.fulfill({ contentType: 'text/html', body: '<title>Library (stub)</title><h1>Library source stub</h1>' }));
  // роли
  for (const code of ['S1', 'T1']) {
    const X = code === 'S1' ? St : await login(browser, code);
    await X.page.goto(BASE + '/accounts/cabinet/');
    const menu = await X.page.locator('.side-nav a[href="/library/"]').count();
    const r = await X.page.goto(BASE + '/library/manage/');
    ok(`${code}: пункт «Кітапхана» в меню, управление 403`, menu === 1 && r.status() === 403, `${menu}/${r.status()}`);
    if (code === 'T1') {
      await X.page.goto(BASE + '/library/');
      ok('T1: каталог открыт, 3 опубликованные записи', (await titles(X.page)).length === 3);
      await X.ctx.close();
    }
  }
  const IT = await login(browser, 'IT1');
  const r1 = await IT.page.goto(BASE + '/library/'); const r2 = await IT.page.goto(BASE + '/library/manage/');
  const itMenu = await IT.page.goto(BASE + '/accounts/cabinet/').then(() => IT.page.locator('.side-nav a[href^="/library/"]').count());
  ok('IT1: /library/ 403, /library/manage/ 403, нет пункта меню', r1.status() === 403 && r2.status() === 403 && itMenu === 0, `${r1.status()}/${r2.status()}/${itMenu}`);
  await IT.ctx.close();
  // каталог студента
  await St.page.goto(BASE + '/accounts/cabinet/');
  await St.page.click('.side-nav a[href="/library/"]'); await St.page.waitForLoadState();
  let t = await titles(St.page);
  ok('S1: только 3 опубликованные, черновика нет', t.length === 3 && !t.some(x => /Жоба күйіндегі/.test(x)), JSON.stringify(t));
  // поиск
  await St.page.fill('#library-q', 'алгоритм'); await Promise.all([St.page.waitForLoadState(), St.page.press('#library-q', 'Enter')]);
  t = await titles(St.page);
  ok('Поиск по названию «алгоритм»', t.length === 1 && /Алгоритмдер/.test(t[0]), JSON.stringify(t));
  await St.page.fill('#library-q', 'Нұрланова'); await Promise.all([St.page.waitForLoadState(), St.page.press('#library-q', 'Enter')]);
  t = await titles(St.page);
  ok('Поиск по автору «Нұрланова»', t.length === 1 && /Python/.test(t[0]), JSON.stringify(t));
  await St.page.fill('#library-q', 'Жоба күйіндегі'); await Promise.all([St.page.waitForLoadState(), St.page.press('#library-q', 'Enter')]);
  const empty = await St.page.locator('.empty-state').innerText();
  ok('Поиск черновика → пустое состояние', (await titles(St.page)).length === 0 && /ештеңе табылмады/.test(empty) && /Бүкіл каталогты көрсету/.test(empty), empty.replace(/\s+/g, ' '));
  const M = await login(browser, 'S1', { mobile: true });
  await M.page.goto(BASE + '/library/?q=' + encodeURIComponent('жоқ кітап')); await settle(M.page);
  await M.page.screenshot({ path: OUT + '/student-390-empty.png' });
  // ссылка для чтения
  await St.page.goto(BASE + '/library/');
  const btn = St.page.locator('.library-card', { hasText: 'Алгоритмдер' }).locator('a.library-read');
  ok('Кнопка «Оқуға ашу»: target=_blank, rel=noopener', (await btn.getAttribute('target')) === '_blank' && /noopener/.test(await btn.getAttribute('rel')));
  const [popup] = await Promise.all([St.ctx.waitForEvent('page'), btn.click()]);
  await popup.waitForLoadState('load');
  ok('«Оқуға ашу» открывает исходную https-ссылку в новой вкладке', popup.url() === 'https://example.com/demo/library/algorithms', popup.url());
  await popup.close();
  ok('Запись без ссылки: кнопки нет', await St.page.locator('.library-card', { hasText: 'Деректер қоры' }).locator('a.library-read').count() === 0);
  // скриншоты каталога
  await settle(St.page);
  await St.page.screenshot({ path: OUT + '/student-1440.png', fullPage: true });
  ok('1440: нет горизонтальной прокрутки', await noHScroll(St.page));
  await M.page.goto(BASE + '/library/'); await settle(M.page);
  await M.page.screenshot({ path: OUT + '/student-390.png', fullPage: true });
  ok('390: нет горизонтальной прокрутки', await noHScroll(M.page));
  // администратор: создание → http отклонён → черновик → публикация → снятие
  await A.page.goto(BASE + '/accounts/cabinet/');
  await A.page.click('.side-nav a[href="/library/manage/"]'); await A.page.waitForLoadState();
  ok('A1: черновик виден в управлении', await A.page.locator('.news-admin-item', { hasText: 'Жоба күйіндегі' }).count() === 1);
  await A.page.click('a[href="/library/manage/new/"]'); await A.page.waitForLoadState();
  await A.page.fill('input[name=title]', 'ДЕМО · UI тексеру кітабы');
  await A.page.fill('input[name=author]', 'Демо автор UI');
  await A.page.fill('input[name=read_url]', 'http://example.com/demo/library/ui');
  const resp = await Promise.all([A.page.waitForResponse(r => r.request().method() === 'POST'), A.page.click('button[value=draft]')]).then(x => x[0]);
  ok('http:// ссылка отклонена сервером (400)', resp.status() === 400 && (await A.page.content()).includes('https://'), String(resp.status()));
  await A.page.fill('input[name=read_url]', 'https://example.com/demo/library/ui');
  await Promise.all([A.page.waitForURL(/\/library\/manage\/\d+\/$/), A.page.click('button[value=draft]')]);
  const editUrl = A.page.url();
  await St.page.goto(BASE + '/library/?q=UI');
  ok('Черновик не виден студенту', (await titles(St.page)).length === 0);
  await Promise.all([A.page.waitForURL(editUrl), A.page.click('button[value=publish]')]);
  await St.page.goto(BASE + '/library/?q=UI');
  ok('После публикации виден студенту', (await titles(St.page)).some(x => /UI тексеру/.test(x)));
  await Promise.all([A.page.waitForLoadState(), A.page.click('form[action$="/unpublish/"] button')]);
  await St.page.goto(BASE + '/library/?q=UI');
  ok('После снятия не виден студенту', (await titles(St.page)).length === 0);
  // языки
  for (const [l, h, b] of [['ru', 'Библиотека', 'Открыть для чтения'], ['en', 'Library', 'Open for reading'], ['kk', 'Кітапхана', 'Оқуға ашу']]) {
    await St.page.goto(BASE + '/library/');
    await Promise.all([St.page.waitForLoadState(), St.page.click(`form.lang-switch button[value=${l}]`)]);
    ok(`Язык ${l}`, (await St.page.locator('h1').innerText()).trim() === h && (await St.page.locator('a.library-read').first().innerText()).includes(b));
  }
  // экран администратора
  await A.page.goto(BASE + '/library/manage/'); await settle(A.page);
  await A.page.screenshot({ path: OUT + '/admin-manage-1440.png', fullPage: true });
  const AM = await login(browser, 'A1', { mobile: true });
  await AM.page.goto(BASE + '/library/manage/'); await settle(AM.page);
  await AM.page.screenshot({ path: OUT + '/admin-manage-390.png', fullPage: true });
  ok('Админ 390: нет горизонтальной прокрутки', await noHScroll(AM.page));
  require('fs').writeFileSync(OUT + '/checks.json', JSON.stringify(checks, null, 1));
  console.log(checks.filter(c => !c.pass).length + ' failed of ' + checks.length);
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
