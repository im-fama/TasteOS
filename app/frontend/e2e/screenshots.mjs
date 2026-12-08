// Captures screenshots of every page for design review / the report.
// Usage (servers must be running): node e2e/screenshots.mjs <outDir> [baseUrl]
import { chromium } from '@playwright/test'

const out = process.argv[2] ?? 'screenshots'
const base = process.argv[3] ?? 'http://localhost:5174'

const browser = await chromium.launch()
for (const [label, viewport] of [['desktop', { width: 1440, height: 900 }], ['mobile', { width: 390, height: 844 }]]) {
  const ctx = await browser.newContext({ viewport, deviceScaleFactor: 1 })
  const page = await ctx.newPage()
  const shot = async (name, full = true) => {
    // big photos can keep the network busy; don't let that block a screenshot
    await page.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {})
    await page.waitForTimeout(800)
    await page.screenshot({ path: `${out}/${label}-${name}.png`, fullPage: full })
  }
  await page.goto(base + '/')
  await shot('01-landing')
  await page.goto(base + '/signup')
  await shot('02-signup', false)
  await page.goto(base + '/login')
  await shot('03-login', false)
  await page.getByTestId('persona-vegan_vera').click()
  await page.waitForURL(/home/)
  await shot('04-home')
  await page.goto(base + '/explore')
  await shot('05-explore')
  // open the top recommendation (works with the bundled sample and with A's data-v1)
  await page.goto(base + '/home')
  await page.getByTestId('recipe-name').first().click()
  await page.waitForURL(/recipes/)
  await shot('06a-recipe')
  if (await page.getByTestId('run-modify').isDisabled()) {
    await page.getByTestId('modify-allergies').getByRole('button').first().click()
  }
  await page.getByTestId('run-modify').click()
  await page.getByTestId('modify-result').waitFor()
  await shot('06-recipe-modified')
  await page.goto(base + '/pantry')
  await shot('07-pantry')
  await page.goto(base + '/profile')
  await shot('08-profile')
  await ctx.close()
}
await browser.close()
console.log('screenshots written to', out)
