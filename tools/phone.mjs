import {chromium} from 'playwright-core';
import http from 'node:http'; import fs from 'node:fs'; import {execFileSync} from 'node:child_process';
const [dir, repo, shots] = process.argv.slice(2);
const srv = http.createServer((q, r) => { const f = dir + (q.url === '/' ? '/index.html' : q.url); if (!fs.existsSync(f)) { r.writeHead(404); return r.end(); } r.writeHead(200, {'content-type': f.endsWith('html') ? 'text/html' : 'application/octet-stream'}); r.end(fs.readFileSync(f)); }).listen(0);
const b = await chromium.launch({executablePath: '/usr/bin/google-chrome', headless: true});
const p = await b.newPage({viewport: {width: 390, height: 844}, deviceScaleFactor: 2, hasTouch: true, isMobile: true});
const errs = []; p.on('pageerror', x => errs.push(x.message)); p.on('console', m => m.type() === 'error' && errs.push(m.text()));
await p.goto(`http://localhost:${srv.address().port}/`);
const settled = async () => { await p.waitForFunction(() => /device|Never|three|Try|engine/.test(document.getElementById('say').textContent), null, {timeout: 30000}); await p.waitForTimeout(700); return p.textContent('#say'); };
console.log(await settled()); if (shots) await p.screenshot({path: shots + '-top.png'});
for (const t of ['Frank Sinatra', 'EventMachine', 'zzqqxx', 'ab', 'def initialize', 'end', 'Tilt']) {
  await p.fill('#q', t); const say = await settled(), git = t.length < 3 ? '-' : execFileSync('git', ['-C', repo, 'log', '-S' + t, '--format=%H', 'HEAD']).toString().split('\n').length - 1;
  console.log(JSON.stringify(t), '|', say, '| git', git, '| shown', await p.locator('#list li').count());
}
await p.tap('#more'); console.log('after more', await p.locator('#list li').count());
await p.tap('#build'); await p.waitForFunction(() => /Done/.test(document.getElementById('built').textContent), null, {timeout: 60000}); console.log(await p.textContent('#built')); console.log(await settled());
if (shots) await p.screenshot({path: shots + '-full.png', fullPage: true, scale: 'css'});
await p.locator('.race').scrollIntoViewIfNeeded(); if (shots) await p.locator('.race').screenshot({path: shots + '-race.png'});
console.log('errors', errs, 'overflow', await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)); await b.close(); srv.close();
