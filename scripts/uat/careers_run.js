const { chromium, BASE, login } = require('./common.js');
const OUT = process.env.OUT;
const checks = [];
const ok = (name, cond, detail='') => { checks.push({ name, pass: !!cond, detail }); console.log((cond?'PASS ':'FAIL ')+name+' '+detail); };
async function settle(page) {
  await page.evaluate(async () => { for (let y=0; y<document.body.scrollHeight; y+=400) { window.scrollTo(0,y); await new Promise(r=>setTimeout(r,80)); } window.scrollTo(0,0); });
  await page.waitForTimeout(1200);
}
const titles = async page => page.locator('.career-title').allTextContents();
(async () => {
  const browser = await chromium.launch();
  const A = await login(browser, 'A1');
  const St = await login(browser, 'S1');
  // Внешний сайт из песочницы недоступен: отвечаем заглушкой, чтобы проверить URL новой вкладки.
  await St.ctx.route('https://example.com/**', r => r.fulfill({ contentType: 'text/html', body: '<title>Employer (stub)</title><h1>Employer site stub</h1>' }));
  // права: преподаватель и ИТ не видят страницу и управление
  for (const code of ['T1','IT1']) {
    const X = await login(browser, code);
    const r1 = await X.page.goto(BASE + '/careers/'); const r2 = await X.page.goto(BASE + '/careers/manage/');
    const menu = await X.page.goto(BASE + '/accounts/cabinet/').then(()=>X.page.locator('.side-nav a[href="/careers/"], .side-nav a[href="/careers/manage/"]').count());
    ok(`${code}: /careers/ 403, /careers/manage/ 403, нет пункта меню`, r1.status()===403 && r2.status()===403 && menu===0, `${r1.status()}/${r2.status()}/${menu}`);
    await X.ctx.close();
  }
  const sm = await St.page.goto(BASE + '/careers/manage/');
  ok('S1: /careers/manage/ 403', sm.status()===403, String(sm.status()));
  const smenu = await St.page.goto(BASE + '/accounts/cabinet/').then(()=>St.page.locator('.side-nav a[href="/careers/"]').count());
  ok('S1: пункт меню «Мансап»', smenu===1);
  // студент: только опубликованные и актуальные
  await St.page.click('.side-nav a[href="/careers/"]'); await St.page.waitForLoadState();
  let t = await titles(St.page);
  ok('S1: видит 4 актуальные опубликованные', t.length===4, JSON.stringify(t));
  ok('S1: не видит истёкшую, черновик, снятую', !t.some(x=>/Мерзімі өткен|Жоба күйіндегі|алынған/.test(x)));
  ok('S1: дедлайн сегодня ещё виден', t.some(x=>/деректер талдаушысы/.test(x)));
  // фильтр
  await St.page.click('nav.news-filter a[href="?type=internship"]'); await St.page.waitForLoadState();
  t = await titles(St.page);
  ok('Фильтр «Практика»', t.length===2 && t.every(x=>/практика/i.test(x)), JSON.stringify(t));
  await St.page.click('nav.news-filter a[href="?type=vacancy"]'); await St.page.waitForLoadState();
  t = await titles(St.page);
  ok('Фильтр «Вакансия»', t.length===2 && (await St.page.locator('.career-kind').allTextContents()).every(x=>x.trim()==='Вакансия'), JSON.stringify(t));
  // открытие ссылки
  await St.page.goto(BASE + '/careers/');
  const btn = St.page.locator('.career-card', { hasText: 'Python-әзірлеуші' }).locator('a.career-source');
  ok('Кнопка: target=_blank rel=noopener', (await btn.getAttribute('target'))==='_blank' && /noopener/.test(await btn.getAttribute('rel')));
  const [popup] = await Promise.all([St.ctx.waitForEvent('page'), btn.click()]);
  await popup.waitForLoadState('load');
  const purl = popup.url();
  const opener = await popup.evaluate(()=>window.opener===null).catch(()=>'n/a');
  ok('«Дереккөзді ашу» открывает исходную ссылку в новой вкладке', purl==='https://example.com/demo/internship-python', purl + ' opener=null:' + opener);
  await popup.close();
  // скриншоты студента
  await St.page.goto(BASE + '/careers/'); await settle(St.page);
  await St.page.screenshot({ path: OUT + '/student-1440.png', fullPage: true });
  const M = await login(browser, 'S1', { mobile: true });
  await M.page.goto(BASE + '/careers/'); await settle(M.page);
  await M.page.screenshot({ path: OUT + '/student-390.png', fullPage: true });
  // администратор: создание через форму → черновик → публикация → снятие
  await A.page.goto(BASE + '/accounts/cabinet/');
  await A.page.click('.side-nav a[href="/careers/manage/"]'); await A.page.waitForLoadState();
  await A.page.click('a[href="/careers/manage/new/"]'); await A.page.waitForLoadState();
  await A.page.selectOption('select[name=kind]', 'internship');
  await A.page.fill('input[name=title]', 'ДЕМО · UI тексеру практикасы');
  await A.page.fill('input[name=company]', 'Демо компания «Тест»');
  await A.page.fill('input[name=location]', 'Қашықтан');
  await A.page.fill('textarea[name=summary]', 'Playwright тексеруі үшін жасалған демо карточка.');
  await A.page.fill('input[name=source_url]', 'javascript:alert(1)');
  await Promise.all([A.page.waitForLoadState(), A.page.click('button[value=draft]')]);
  ok('javascript: ссылка отклонена', await A.page.locator('.field-error, .errorlist, [id$=source_url-error]').count() > 0 || (await A.page.content()).includes('https://'), A.page.url());
  await A.page.fill('input[name=source_url]', 'https://example.com/demo/ui-check');
  await Promise.all([A.page.waitForURL(/\/careers\/manage\/\d+\/$/), A.page.click('button[value=draft]')]);
  const editUrl = A.page.url();
  await St.page.goto(BASE + '/careers/');
  ok('Черновик не виден студенту', !(await titles(St.page)).some(x=>/UI тексеру/.test(x)));
  await Promise.all([A.page.waitForURL(editUrl), A.page.click('button[value=publish]')]);
  await St.page.goto(BASE + '/careers/');
  ok('После публикации виден студенту', (await titles(St.page)).some(x=>/UI тексеру/.test(x)));
  await Promise.all([A.page.waitForLoadState(), A.page.click('form[action$="/unpublish/"] button')]);
  await St.page.goto(BASE + '/careers/');
  ok('После снятия не виден студенту', !(await titles(St.page)).some(x=>/UI тексеру/.test(x)));
  // пустое состояние: снять обе практики со списка управления, проверить, вернуть
  await A.page.goto(BASE + '/careers/manage/?status=published');
  const internIds = [];
  for (const name of ['Python-әзірлеуші', 'UX/UI дизайн']) {
    const item = A.page.locator('.news-admin-item', { hasText: name });
    internIds.push(await item.locator('form[action$="/unpublish/"]').getAttribute('action'));
    await Promise.all([A.page.waitForLoadState(), item.locator('form[action$="/unpublish/"] button').click()]);
    await A.page.goto(BASE + '/careers/manage/?status=published');
  }
  await St.page.goto(BASE + '/careers/?type=internship');
  const empty = await St.page.locator('.empty-state').innerText();
  ok('Пустое состояние для «Практика»', /Қазір практика жоқ/.test(empty) && /Барлық ұсыныстарды көрсету/.test(empty), empty.replace(/\s+/g,' '));
  await M.page.goto(BASE + '/careers/?type=internship'); await settle(M.page);
  await M.page.screenshot({ path: OUT + '/student-390-empty.png' });
  await A.page.goto(BASE + '/careers/manage/?status=unpublished');
  for (const name of ['Python-әзірлеуші', 'UX/UI дизайн']) {
    const item = A.page.locator('.news-admin-item', { hasText: name });
    await Promise.all([A.page.waitForLoadState(), item.locator('form[action$="/publish/"] button').click()]);
    await A.page.goto(BASE + '/careers/manage/?status=unpublished');
  }
  await St.page.goto(BASE + '/careers/?type=internship');
  ok('Практики возвращены', (await titles(St.page)).length===2);
  // языки
  for (const [l, h, b] of [['ru','Карьера','Открыть источник'],['en','Career','Open the source'],['kk','Мансап','Дереккөзді ашу']]) {
    await St.page.goto(BASE + '/careers/');
    await Promise.all([St.page.waitForLoadState(), St.page.click(`form.lang-switch button[value=${l}]`)]);
    ok(`Язык ${l}`, (await St.page.locator('h1').innerText()).trim()===h && (await St.page.locator('a.career-source').first().innerText()).includes(b));
  }
  // экран администратора
  await A.page.goto(BASE + '/careers/manage/'); await settle(A.page);
  await A.page.screenshot({ path: OUT + '/admin-manage-1440.png', fullPage: true });
  await A.page.goto(BASE + '/careers/manage/new/'); await settle(A.page);
  await A.page.screenshot({ path: OUT + '/admin-form-1440.png', fullPage: true });
  require('fs').writeFileSync(OUT + '/checks.json', JSON.stringify(checks, null, 1));
  console.log(checks.filter(c=>!c.pass).length + ' failed of ' + checks.length);
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
