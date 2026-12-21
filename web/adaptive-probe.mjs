/** Bounded local-only Playwright harness. No arbitrary website/asset loading. */
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { inspect } from './adaptive-scene.mjs';
const require = createRequire(import.meta.url);
const scene = JSON.parse(readFileSync(0, 'utf8'));
const receipt = { graph: inspect(scene), browser: null, failure: null };
const files = new Map([
  ['/scene.mjs', new URL('./adaptive-scene.mjs', import.meta.url)],
  ['/three.module.js', require.resolve('three').replace(/three\.cjs$/, 'three.module.js')],
  ['/three.core.js', require.resolve('three').replace(/three\.cjs$/, 'three.core.js')],
  ['/RoundedBoxGeometry.js', require.resolve('three/addons/geometries/RoundedBoxGeometry.js')],
]);
const pageUrl = 'http://studio.test/';
const html = '<!doctype html><link rel="icon" href="data:,"><script type="importmap">{"imports":{"three":"/three.module.js","three/addons/geometries/RoundedBoxGeometry.js":"/RoundedBoxGeometry.js"}}</script>';

let browser;
try {
  const {chromium} = await import('playwright');
  browser = await chromium.launch({ executablePath:process.env.STUDIO3D_CHROME || undefined, headless:true, timeout:4500,
    args:['--disable-background-networking','--disable-component-update','--no-first-run','--use-angle=swiftshader','--enable-unsafe-swiftshader'] });
  const page = await browser.newPage({viewport:{width:256,height:192}, serviceWorkers:'block'});
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  await page.route('**/*', (route) => {
    const req = route.request();
    const u = new URL(req.url());
    if (u.origin !== 'http://studio.test' || u.search || req.method() !== 'GET') return route.abort();
    if (u.pathname === '/') return route.fulfill({body:html, contentType:'text/html'});
    const file = files.get(u.pathname);
    if (!file) return route.abort();
    return route.fulfill({body:readFileSync(file), contentType:'text/javascript'});
  });
  await page.goto(pageUrl, {timeout:4500});
  const result = await page.evaluate(async doc => (await import('/scene.mjs')).capture(doc), scene);
  if (errors.length) throw Error(errors[0]);
  receipt.browser = {...result, browser_version:browser.version(), origin:'local virtual fixture'};
} catch (e) {
  const message = String(e.message);
  receipt.failure = /not found|doesn.t exist/i.test(message)
    ? 'Local Chromium executable unavailable (Playwright headless or STUDIO3D_CHROME).'
    : /WebGL2 context unavailable|No valid nonblank WebGL2 readback/.test(message)
      ? message.split('\n')[0]
      : 'Local browser launch or capture failed; no WebGL2 frame accepted.';
} finally {
  await browser?.close();
}
console.log(JSON.stringify(receipt));
