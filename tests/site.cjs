// Exercise the download page with local metadata and production asset MIME types.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const http = require('node:http');
const path = require('node:path');
const {chromium} = require('playwright');
const root = path.resolve(__dirname, '../work/local-site');
const server = http.createServer(async (req, res) => {
  if (req.url === '/favicon.ico') return res.writeHead(204).end();
  const relative = new URL(req.url, 'http://localhost').pathname.replace(/^\/BitwardenPatch/, '');
  const file = path.resolve(root, '.' + relative);
  if (!file.startsWith(root + path.sep) && file !== root) return res.writeHead(403).end();
  try {
    const target = file === root ? path.join(root, 'index.html') : file;
    const types = {'.json': 'application/json', '.js': 'text/javascript', '.css': 'text/css', '.html': 'text/html'};
    res.setHeader('Content-Type', types[path.extname(target)] || 'application/octet-stream');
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
      page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
      await page.route('**/repository.json', route => route.fulfill({json: {
        url: 'https://example.com/repo?fingerprint=TEST', fingerprint: 'TEST'
      }}));
      await page.route('**/data/versions.json', route => mode === 'unavailable'
        ? route.fulfill({contentType: 'application/json', body: 'unavailable'}) : route.fulfill({json: {android: mode === 'empty' ? [] : [{
          tag: 'v1', built: '2026-11-25T00:00:00Z', assets: [
            {name: 'test-arm64-v8a.apk', sha256: 'test-hash', size: 1048576},
            {name: 'test-source.tar.gz', size: 1024},
          ]
        }], browser: mode === 'empty' ? [] : [{tag: 'browser-v1', built: '2026-11-25T00:00:00Z', assets: [
          {name: 'test-dist-chrome.zip', size: 2048}, {name: 'test-dist-firefox.zip', size: 2048},
          {name: 'browser-source.tar.gz', size: 1024},
        ]}], desktop: mode === 'empty' ? [] : [{tag: 'desktop-v1', built: '2026-11-25T00:00:00Z', assets: [
          {name: 'test-windows-x64-Setup-1.exe', size: 4096}, {name: 'test-windows-x64-Portable-1.exe', size: 2048},
          {name: 'test-macos-arm64-1.dmg', size: 1024}, {name: 'test-macos-x64-1.dmg', size: 2048},
          {name: 'test-macos-x64-1-mac.zip', size: 4096}, {name: 'test-macos-arm64-1-arm64-mac.zip', size: 512},
          {name: 'desktop-source.tar.gz', size: 128},
        ]}]}}));
      const base = `http://127.0.0.1:${server.address().port}${prefix}/`;
      await page.goto(base);
      if (mode === 'release') {
        const download = page.locator('#downloads').getByRole('link', {name: /下载 Android APK/});
        await download.waitFor();
        assert.equal(await download.getAttribute('href'), base + 'repo/test-arm64-v8a.apk');
        assert.equal(await page.locator('#fingerprint').textContent(), 'TEST');
        assert.equal(await page.locator('#apk-hash').textContent(), 'test-hash');
        assert.equal(await page.locator('#hero-android').getAttribute('href'), base + 'repo/test-arm64-v8a.apk');
        assert.equal(await page.locator('#source').getAttribute('href'), base + 'source/test-source.tar.gz');
        assert.equal(await page.locator('#fdroid').getAttribute('href'), 'https://example.com/repo?fingerprint=TEST');
        for (const name of ['Firefox', 'Chrome', 'Brave', 'Edge']) {
          const tab = page.getByRole('tab', {name, exact: true});
          await tab.click();
          assert.equal(await tab.getAttribute('aria-selected'), 'true');
          const link = page.locator('#browser-panel').getByRole('link', {name: new RegExp(`下载 ${name} ZIP`)});
          assert.equal(await link.getAttribute('href'), base + `browser/test-dist-${name === 'Firefox' ? 'firefox' : 'chrome'}.zip`);
        }
        assert.equal(await page.locator('#browser-source').getAttribute('href'), base + 'source/browser-source.tar.gz');
        assert.equal(await page.locator('#android-versions a').count(), 2);
        assert.equal(await page.locator('#browser-versions a').count(), 3);
        const windows = page.getByRole('tab', {name: 'Windows', exact: true});
        await windows.click();
        assert.equal(await windows.getAttribute('aria-selected'), 'true');
        assert.equal(await page.locator('#desktop-panel a').first().getAttribute('href'),
          base + 'desktop/test-windows-x64-Setup-1.exe');
        assert.equal(await page.locator('#desktop-versions a').count(), 7);
        assert.equal(await page.locator('#desktop-source').getAttribute('href'), base + 'source/desktop-source.tar.gz');
        await page.getByRole('tab', {name: 'macOS', exact: true}).click();
        assert.deepEqual(await page.locator('#desktop-panel a').evaluateAll(nodes => nodes.map(node => node.getAttribute('href').split('/').pop())),
          ['test-macos-arm64-1.dmg', 'test-macos-arm64-1-arm64-mac.zip', 'test-macos-x64-1.dmg', 'test-macos-x64-1-mac.zip']);
        assert.ok(await page.locator('link[rel="stylesheet"]').evaluate(link => link.sheet.cssRules.length > 0));
        await page.setViewportSize({width: 390, height: 844});
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      } else {
        await page.getByText(mode === 'empty' ? 'Android 版本尚在构建。' : '暂时无法读取版本信息，请稍后刷新。', {exact: true}).waitFor();
        assert.equal(await page.locator('#browser-panel').textContent(),
          mode === 'empty' ? '浏览器扩展尚在构建。' : '暂时无法读取浏览器扩展版本。');
        assert.equal(await page.locator('#desktop-panel').textContent(),
          mode === 'empty' ? '桌面端尚在构建。' : '暂时无法读取桌面端版本。');
      }
      assert.deepEqual(errors, []);
      await page.close();
      console.log(`PASS ${prefix || '/'} ${mode}`);
    }
  } finally { await browser.close(); server.close(); }
})().catch(error => { console.error(error); server.close(); process.exitCode = 1; });
