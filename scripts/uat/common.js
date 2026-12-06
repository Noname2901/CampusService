const { chromium } = require('playwright');
const fs = require('fs');
const BASE = 'http://localhost:8000';
const PW = fs.readFileSync(process.env.PWFILE, 'utf8').trim();
const EMAIL = c => `uat-${c.toLowerCase()}@nur.example`;
async function login(browser, code, opts = {}) {
  const ctx = await browser.newContext(opts.mobile
    ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
    : { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  if (code) {
    await page.goto(BASE + '/accounts/login/');
    await page.fill('input[name=username]', EMAIL(code));
    await page.fill('input[name=password]', PW);
    await Promise.all([page.waitForNavigation(), page.click('button.btn-primary.btn-block')]);
  }
  return { ctx, page };
}
async function pick(page, name, pred) {
  const sel = page.locator(`select[name=${name}]`);
  const opts = await sel.locator('option').evaluateAll(os => os.map(o => ({ v: o.value, t: o.textContent.trim() })));
  const o = opts.find(pred);
  if (!o) throw new Error(`no option for ${name}: ${JSON.stringify(opts)}`);
  const auto = await sel.getAttribute('data-autosubmit');
  if (auto !== null) await Promise.all([page.waitForNavigation(), sel.selectOption(o.v)]);
  else await sel.selectOption(o.v);
  return o;
}
module.exports = { chromium, BASE, login, pick };
