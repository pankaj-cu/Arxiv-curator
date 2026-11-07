// Run with NODE_PATH pointing to an installation of playwright (see README).
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
(async () => {
  const browser = await chromium.launch({headless: true});
  const page = await browser.newPage();
  page.setDefaultTimeout(30000);
  const results = [];
  try {
    await page.goto(process.env.BROWSER_BASE || 'http://127.0.0.1:7862');
    await page.getByText('1 searchable papers right now.', {exact: false}).waitFor();
    const input = page.getByLabel('Your Question', {exact: true});
    const button = page.getByRole('button', {name: 'Ask Question', exact: true});
    await button.click();
    await page.getByText('Please enter a question.', {exact: true}).waitFor();
    results.push('blank question rejected');
    await input.fill('valid case');
    await button.click();
    await page.getByText('Receiving answer; citations are provisional.', {exact: false}).waitFor();
    results.push('provisional streaming state visible');
    const citation = page.locator('.response-markdown details summary');
    await citation.waitFor();
    assert.match(await citation.innerText(), /\[E1\] Browser fixture paper/);
    await citation.click();
    await page.getByText('The fixture contains exactly 85 tasks.', {exact: true}).waitFor();
    assert.equal(await page.getByRole('link', {name: 'Open paper', exact: true}).getAttribute('href'), 'https://arxiv.org/abs/fixture-v1');
    await page.getByText('Citation points to supplied evidence; claim support has not been independently reviewed.', {exact: true}).waitFor();
    assert.equal(await page.getByText('Receiving answer; citations are provisional.', {exact: false}).count(), 0);
    results.push('final citation, excerpt, source link and support status visible');
    await input.fill('error case');
    await button.click();
    await page.getByText('Error: generation_unavailable. No completed answer was produced.', {exact: true}).waitFor();
    assert.equal(await page.locator('.response-markdown details').count(), 0);
    results.push('terminal error replaces prior answer');
    await input.fill('malformed case');
    await button.click();
    await page.getByText('Error: malformed response event; answer is incomplete.', {exact: true}).waitFor();
    results.push('malformed stream shown as incomplete');
    const output = process.env.BROWSER_REPORT || '/tmp/arxiv-browser/result.json';
    fs.writeFileSync(output, JSON.stringify({passed: results.length, checks: results, backend: 'controlled local SSE fixture; no live generation'}, null, 2));
    console.log(JSON.stringify({passed: results.length, checks: results}));
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
