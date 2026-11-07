// Read-only live UI check; does not submit a question or invoke Gemini.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
(async () => {
  const title = process.env.BROWSER_LIVE_TITLE;
  assert.ok(title, 'Set BROWSER_LIVE_TITLE to the newly indexed paper title');
  const browser = await chromium.launch({headless: true});
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(30000);
    await page.goto(process.env.BROWSER_BASE || 'http://127.0.0.1:7861');
    await page.getByRole('button', {name: 'Refresh paper list', exact: true}).click();
    await page.getByText(title, {exact: true}).first().waitFor();
    const report = {passed: true, title, action: 'refresh live indexed-paper list', question_submitted: false};
    fs.writeFileSync(process.env.BROWSER_REPORT || '/tmp/arxiv-browser/live-corpus.json', JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report));
  } finally {await browser.close();}
})().catch(error => {console.error(error); process.exitCode = 1;});
