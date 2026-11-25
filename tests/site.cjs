// Verify the personal Android page using local repository metadata only.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const http = require('node:http');
const path = require('node:path');
const {chromium} = require('playwright');
const root = path.resolve(__dirname, '../work/local-site');
const server = http.createServer(async (req, res) => {
  const relative = new URL(req.url, 'http://localhost').pathname.replace(/^\/BitwardenPatch/, '');
  const file = path.resolve(root, '.' + relative);
  if (!file.startsWith(root + path.sep) && file !== root) return res.writeHead(403).end();
  try {
    const target = file === root ? path.join(root, 'index.html') : file;
    res.setHeader('Content-Type', target.endsWith('.json') ? 'application/json' : 'text/html');
    res.end(await fs.readFile(target));
  } catch { res.writeHead(404).end(); }
});
(async () => {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM_PATH, headless: true});
  try {
    for (const prefix of ['', '/BitwardenPatch']) for (const mode of ['release', 'empty', 'unavailable']) {
      const page = await browser.newPage();
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.route('**/repository.json', route => route.fulfill({json: {
        url: 'https://example.com/repo?fingerprint=TEST', fingerprint: 'TEST'
      }}));
      await page.route('**/data/versions.json', route => mode === 'unavailable'
        ? route.fulfill({status: 404}) : route.fulfill({json: {android: mode === 'empty' ? [] : [{
          tag: 'v1', built: '2026-11-25T00:00:00Z', assets: [{name: 'test-arm64-v8a.apk', sha256: 'test-hash'}]
        }]}}));
      const base = `http://127.0.0.1:${server.address().port}${prefix}/`;
      await page.goto(base);
      if (mode === 'release') {
        const download = page.getByRole('link', {name: '下载 v1 · arm64-v8a'});
        await download.waitFor();
        assert.equal(await download.getAttribute('href'), base + 'repo/test-arm64-v8a.apk');
        assert.equal(await page.locator('#fingerprint').textContent(), 'TEST');
      } else {
        await page.getByText(mode === 'empty' ? '首个版本尚在构建，请稍后刷新。' : '暂时无法读取版本信息，请稍后刷新。', {exact: true}).waitFor();
      }
      assert.deepEqual(errors, []);
      await page.close();
      console.log(`PASS ${prefix || '/'} ${mode}`);
    }
  } finally { await browser.close(); server.close(); }
})().catch(error => { console.error(error); server.close(); process.exitCode = 1; });
