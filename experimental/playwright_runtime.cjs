'use strict';

// Probe package files without executing dependency code or launching any browser.
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');

function findPackage() {
  const override = process.env.GE_PLAYWRIGHT_PATH;
  const root = path.basename(__dirname) === 'experimental' ? path.dirname(__dirname) : __dirname;
  const candidates = override
    ? [['explicit', override]]
    : [
        ['local', path.join(root, 'node_modules', 'playwright')],
        ['codex', path.join(os.homedir(), '.cache', 'codex-runtimes', 'codex-primary-runtime',
                            'dependencies', 'node', 'node_modules', 'playwright')],
      ];
  for (const [source, folder] of candidates) {
    if (!path.isAbsolute(folder)) continue;
    const dir = path.basename(folder) === 'index.js' ? path.dirname(folder) : folder;
    try {
      const pkg = JSON.parse(fs.readFileSync(path.join(dir, 'package.json'), 'utf8'));
      const entry = path.join(dir, 'index.js');
      if (pkg.name === 'playwright' && fs.statSync(entry).isFile()) {
        return {available: true, source, reason: 'ok', entry};
      }
    } catch {
      // An invalid explicit choice must not quietly load a different package.
    }
  }
  return {available: false, source: null, reason: override ? 'invalid_override' : 'not_found'};
}

function browserOverride() {
  const value = process.env.GE_BROWSER_PATH;
  if (value === undefined) return null;
  if (!path.isAbsolute(value) || (process.platform === 'win32' &&
      (!/^(?:[a-z]:[\\/]|\\\\)/i.test(value) || !/\.exe$/i.test(value)))) {
    throw Error('Invalid GE_BROWSER_PATH');
  }
  fs.accessSync(value, fs.constants.X_OK);
  if (!fs.statSync(value).isFile()) throw Error('Invalid GE_BROWSER_PATH');
  return value;
}

async function launch() {
  const runtime = findPackage();
  if (!runtime.available) {
    throw new Error('Playwright unavailable / 未找到 Playwright (' + runtime.reason + ')');
  }
  const { chromium } = require(runtime.entry);
  return openBrowser(chromium, browserOverride());
}

async function openBrowser(chromium, executablePath, timeout) {
  const options = timeout ? {headless: true, timeout} : {headless: true};
  if (executablePath) return chromium.launch({...options, executablePath});
  try {
    return await chromium.launch({channel: 'chrome', ...options});
  } catch (chromeError) {
    try {
      return await chromium.launch(options);
    } catch (chromiumError) {
      throw new AggregateError([chromeError, chromiumError],
        'Cannot launch Chrome or Chromium / 无法启动 Chrome 或 Chromium');
    }
  }
}

async function deep() {
  const runtime = findPackage();
  const result = {loaded: false, launched: false, page: false, reason: runtime.reason};
  if (!runtime.available) return result;
  let browser;
  try {
    result.reason = 'load_failed';
    const {chromium} = require(runtime.entry);
    if (typeof chromium?.launch !== 'function') return result;
    result.loaded = true;
    result.reason = 'invalid_browser_path';
    const executable = browserOverride();
    result.reason = executable ? 'explicit_launch_failed' : 'launch_failed';
    browser = await openBrowser(chromium, executable, 8000);
    result.launched = true;
    result.reason = 'page_failed';
    const page = await browser.newPage();
    await page.setContent('<main>Genesis</main>', {timeout: 4000});
    if (await page.evaluate(() => document.querySelector('main').textContent) === 'Genesis') {
      result.page = true;
      result.reason = 'ok';
    }
  } catch {
    // Return only the stage, never package error text or user paths.
  } finally {
    if (browser) {
      try { await browser.close(); } catch { result.reason = 'close_failed'; }
    }
  }
  return result;
}

module.exports = {launch};
if (require.main === module) {
  if (process.argv.length === 3 && process.argv[2] === '--check') {
    const {available, source, reason} = findPackage();
    console.log(JSON.stringify({available, source, reason}));
  } else if (process.argv.length === 3 && process.argv[2] === '--deep') {
    deep().then(report => {
      console.log(JSON.stringify(report));
      process.exitCode = report.reason === 'ok' ? 0 : 1;
    });
  } else {
    console.error('Usage / 用法: node playwright_runtime.cjs --check | --deep');
    process.exitCode = 2;
  }
}
