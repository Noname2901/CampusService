const { chromium, BASE, login } = require('./common.js');
const OUT = process.env.OUT;
const checks = [];
const ok = (name, cond, detail='') => { checks.push({ name, pass: !!cond, detail }); console.log((cond?'PASS ':'FAIL ')+name+' '+detail); };
async function settle(page) {
  await page.evaluate(async () => { for (let y=0; y<document.body.scrollHeight; y+=400) { window.scrollTo(0,y); await new Promise(r=>setTimeout(r,80)); } window.scrollTo(0,0); });
  await page.waitForTimeout(1200);
}
const card = (page, company) => page.locator('.career-card', { hasText: company });
const EXPECT = {
  kk: ['ДЕМО · Python-әзірлеуші практикасы', 'Астана, кеңсе', 'Жазғы 8 апталық практика'],
  ru: ['ДЕМО · Стажировка Python-разработчика', 'Астана, офис', 'Летняя стажировка на 8 недель'],
  en: ['DEMO · Python developer internship', 'Astana, office', 'An 8-week summer internship'],
};
(async () => {
  const browser = await chromium.launch();
  const M = await login(browser, 'S1', { mobile: true });
  const googleCalls = [];
  M.page.on('request', r => { if (/googleapis|generativelanguage/.test(r.url())) googleCalls.push(r.url()); });
  await M.page.goto(BASE + '/careers/');
  let base = null;
  for (const lang of ['kk', 'ru', 'en']) {
    await Promise.all([M.page.waitForLoadState(), M.page.click(`form.lang-switch button[value=${lang}]`)]);
    await M.page.waitForURL(/\/careers\/$/);
    const c = card(M.page, 'Алатау Софт');
    const text = (await c.innerText()).replace(/\s+/g, ' ');
    const [title, loc, summary] = EXPECT[lang];
    const h = (await c.locator('.career-title').innerText()).trim();
    ok(`390 ${lang}: название, город и описание на ${lang}`, h === title && text.includes(loc) && text.includes(summary), h);
    ok(`390 ${lang}: lang="${lang}" у текста карточки`, (await c.locator('.career-title').getAttribute('lang')) === lang);
    const kept = { company: await c.locator('.career-company').innerText(), when: await c.locator('.news-when').innerText(), href: await c.locator('a.career-source').getAttribute('href') };
    const deadline = (kept.when.match(/\d\d\.\d\d\.\d{4}/) || [''])[0];
    if (!base) base = { ...kept, deadline };
    ok(`390 ${lang}: компания, дедлайн и ссылка без изменений`, kept.company === base.company && deadline === base.deadline && kept.href === base.href, `${kept.company} | ${deadline} | ${kept.href}`);
    ok(`390 ${lang}: нет горизонтальной прокрутки`, await M.page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
    await settle(M.page);
    await M.page.screenshot({ path: `${OUT}/student-390-${lang}.png` });
  }
  ok('Браузер не обращался к Gemini', googleCalls.length === 0, String(googleCalls.length));
  // Новая публикация без ключа Gemini на стенде = отказ API: карточка видна с оригиналом
  const A = await login(browser, 'A1');
  await A.page.goto(BASE + '/careers/manage/new/');
  ok('Форма: поле «Түпнұсқа тілі»', await A.page.locator('select[name=source_language]').count() === 1);
  await A.page.selectOption('select[name=kind]', 'vacancy');
  await A.page.fill('input[name=title]', 'ДЕМО · Деректер талдаушысы (аудармасыз)');
  await A.page.fill('input[name=company]', 'Демо компания «Аудармасыз»');
  await A.page.fill('input[name=location]', 'Қашықтан');
  await A.page.fill('textarea[name=summary]', 'Gemini қолжетімсіз кездегі тексеру карточкасы.');
  await A.page.fill('input[name=source_url]', 'https://example.com/demo/no-translation');
  await Promise.all([A.page.waitForURL(/\/careers\/manage\/\d+\/$/), A.page.click('button[value=publish]')]);
  const msgs = (await A.page.locator('.messages, [role=status], .alert').allInnerTexts()).join(' ').replace(/\s+/g, ' ');
  ok('Отказ перевода: админ видит предупреждение, карточка опубликована', /Автоматты аударма қолжетімсіз/.test(msgs) && /Карточка жарияланды/.test(msgs), msgs.slice(0, 160));
  await A.page.goto(BASE + '/careers/manage/');
  ok('Список админа: пометка «Аударма әлі жоқ»', await A.page.locator('.news-admin-item', { hasText: 'аудармасыз' }).getByText('Аударма әлі жоқ').count() === 1);
  await M.page.goto(BASE + '/careers/');
  const fallback = card(M.page, 'Аудармасыз');
  ok('EN: карточка без перевода видна с оригиналом и lang="kk"', (await fallback.locator('.career-title').innerText()).includes('Деректер талдаушысы') && (await fallback.locator('.career-title').getAttribute('lang')) === 'kk');
  await settle(M.page);
  await Promise.all([M.page.waitForLoadState(), M.page.click('form.lang-switch button[value=kk]')]);
  require('fs').writeFileSync(OUT + '/checks.json', JSON.stringify(checks, null, 1));
  console.log(checks.filter(c => !c.pass).length + ' failed of ' + checks.length);
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
