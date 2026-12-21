// Headless evidence-readiness probe; no renderer or web service. Uses an already installed Playwright.
import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
import assert from 'node:assert/strict';
import {performance} from 'node:perf_hooks';

const [runtime, evidence, out, executablePath] = process.argv.slice(2);
if (!runtime || !evidence || !out) throw Error('Pass existing runtime root, accepted evidence root, new output directory');
const req = createRequire(path.join(path.resolve(runtime), 'package.json'));
const {chromium} = req('playwright');
const version = req('playwright/package.json').version;
const real = ['quartz','saddle'];
const boards = await Promise.all(real.map(x => fs.readFile(path.join(evidence,x,'comparison.png'))));
await fs.mkdir(out);
const begin = performance.now();
const browser = await chromium.launch({headless:true,executablePath,args:['--disable-gpu','--disable-background-networking']});
try {
  const context = await browser.newContext({viewport:{width:900,height:600},deviceScaleFactor:1,offline:true,serviceWorkers:'block'});
  await context.route('**/*',route => route.abort());
  const page = await context.newPage();
  const initial = await page.evaluate(() => 'gpu' in navigator);
  // Keep evidence in memory; no file URL, server, or remote request.
  const layout = '<body style="background:#111722;color:#fff;margin:12px"><p id="state">waiting</p><img alt="Matched native evidence" id="board">';
  await page.setContent(layout,{waitUntil:'domcontentloaded'});
  const ready = async (raw) => page.evaluate(async (base64) => {
    const image = document.querySelector('#board');
    const state = document.querySelector('#state');
    state.textContent = 'waiting';
    image.src = 'data:image/png;base64,'+base64;
    try {await image.decode();}
    catch {state.textContent='held: image failed to decode';return {ready:false};}
    if (image.naturalWidth<100 || image.naturalHeight<100) return {ready:false};
    state.textContent='ready';
    return {ready:true,width:image.naturalWidth,height:image.naturalHeight};
  }, raw.toString('base64'));
  const receipts = [];
  for (let i=0;i<boards.length;i++) {
    const t = performance.now();
    const natural = await ready(boards[i]);
    assert.equal(natural.ready,true);
    const file = path.join(out,real[i]+'.png');
    await page.locator('#board').screenshot({path:file,animations:'disabled'});
    receipts.push({case:real[i],...natural,decode_and_capture_ms:performance.now()-t});
  }
  assert.equal((await ready(Buffer.from('incomplete PNG'))).ready,false);
  assert.match(await page.locator('#state').innerText(),/^held:/);
  await fs.writeFile(path.join(out,'report.json'),JSON.stringify({
    playwright:version,chromium:browser.version(),profile:'offline isolated headless Chromium, GPU disabled',
    case_receipts:receipts,invalid_png_held:true,initial_navigator_gpu_api_present:initial,
    renderer_performance:null,elapsed_ms:performance.now()-begin
  },null,2)+'\n',{flag:'wx'});
} finally {await browser.close();}
