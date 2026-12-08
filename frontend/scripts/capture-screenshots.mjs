import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdtemp, mkdir, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createInterface } from 'node:readline';
import { chromium, expect } from '@playwright/test';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const output = join(root, 'docs', 'screenshots');
const temporary = await mkdtemp(join(tmpdir(), 'finances-showcase-'));
const python = process.argv[2] ?? (process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python');
const server = spawn(resolve(root, python), ['-u', 'scripts/serve-screenshots.py', temporary], {
  cwd: root,
  stdio: ['ignore', 'pipe', 'inherit'],
  windowsHide: true,
});
const stopped = new Promise(resolve => {
  server.once('close', resolve);
  server.once('error', resolve);
});
const lines = createInterface({ input: server.stdout });
let browser;

async function screenshot(page, name) {
  // The local app has fixed member labels. Use fictional labels in published images.
  await page.evaluate(async () => {
    await document.fonts.ready;
    const text = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (text.nextNode()) {
      const current = text.currentNode;
      if (current.parentElement?.closest('style, script')) continue;
      const label = current.nodeValue.replace(/\bAjla\b/g, 'Alex').replace(/\bFaris\b/g, 'Sam');
      if (label !== current.nodeValue) current.nodeValue = label;
    }
    for (const element of document.querySelectorAll('.avatar.faris, .household-symbol span')) {
      if (element.textContent.trim() === 'F') element.textContent = 'S';
    }
  });
  await page.screenshot({ path: join(output, name + '.png'), animations: 'disabled', caret: 'hide' });
}

try {
  const [line] = await Promise.race([
    once(lines, 'line'),
    stopped.then((code) => { throw new Error('Demo server stopped before startup: ' + code); }),
  ]);
  const [url, date] = line.split(' ');
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(url)) throw new Error('Expected an isolated local server');
  await mkdir(output, { recursive: true });

  browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 1040 }, deviceScaleFactor: 1 });
  await page.clock.setFixedTime(new Date(date + 'T12:00:00Z'));
  await page.goto(url);
  await expect(page.getByText('Fictional demo household', { exact: false })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Spending over time' })).toBeVisible();
  await page.setViewportSize({ width: 1440, height: 1200 });
  await screenshot(page, 'overview');
  await page.setViewportSize({ width: 1440, height: 1040 });

  await page.getByRole('link', { name: 'Analytics', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Monthly spending' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Spending by person' })).toBeVisible();
  await page.getByRole('button', { name: 'Switch to dark mode' }).click();
  await page.mouse.move(113, 109);
  await screenshot(page, 'analytics');

  await page.getByRole('button', { name: 'Switch to light mode' }).click();
  await page.getByRole('link', { name: 'Food & meals', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Sourdough' })).toBeVisible();
  await page.getByRole('button', { name: 'Sourdough' }).click();
  await expect(page.getByRole('heading', { name: 'Monthly breakdown' })).toBeVisible();
  await page.mouse.move(113, 109);
  await screenshot(page, 'purchase-patterns');
} finally {
  try {
    await browser?.close();
  } finally {
    lines.close();
    server.kill();
    await stopped;
    await rm(temporary, { recursive: true, maxRetries: 5, retryDelay: 200 });
  }
}
