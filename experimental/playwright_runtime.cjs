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

async function launch() {
  const runtime = findPackage();
  if (!runtime.available) {
    throw new Error('Playwright unavailable / 未找到 Playwright (' + runtime.reason + ')');
  }
  const { chromium } = require(runtime.entry);
  try {
    return await chromium.launch({channel: 'chrome', headless: true});
  } catch (chromeError) {
    try {
      return await chromium.launch({headless: true});
    } catch (chromiumError) {
      throw new AggregateError([chromeError, chromiumError],
        'Cannot launch Chrome or Chromium / 无法启动 Chrome 或 Chromium');
    }
  }
}

module.exports = {launch};
if (require.main === module) {
  if (process.argv.length === 3 && process.argv[2] === '--check') {
    const {available, source, reason} = findPackage();
    console.log(JSON.stringify({available, source, reason}));
  } else {
    console.error('Usage / 用法: node playwright_runtime.cjs --check');
    process.exitCode = 2;
  }
}
