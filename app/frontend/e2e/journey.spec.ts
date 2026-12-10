import { expect, test, type Page } from '@playwright/test'

const MEAT = /chicken|beef|lamb|bacon|steak|shrimp|salmon|cod\b/i

async function demo(page: Page, username: string) {
  await page.goto('/')
  await page.getByTestId(`persona-${username}`).click()
  await expect(page).toHaveURL(/\/home/)
}

test('landing -> sign up -> onboarding -> home -> sign out -> log in', async ({ page }) => {
  const email = `e2e_${Date.now()}@example.com`
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('something')
  await page.getByTestId('hero-signup').click()

  await expect(page).toHaveURL(/\/signup/)
  await page.getByTestId('name').fill('Sam')
  await page.getByTestId('email').fill(email)
  await page.getByTestId('password').fill('tasty-pass-123')
  await page.getByTestId('agree').check()
  await page.getByTestId('submit').click()

  await expect(page).toHaveURL(/\/onboarding/)
  await page.getByTestId('diets').getByRole('button', { name: 'Gluten Free' }).click()
  await page.getByTestId('cuisines').getByRole('button', { name: 'Mexican' }).click()
  await page.getByTestId('save-profile').click()

  const input = page.getByTestId('pantry-input').getByRole('textbox')
  for (const item of ['avocado', 'lime', 'black beans']) {
    await input.fill(item)
    await input.press('Enter')
  }
  await page.getByTestId('save-pantry').click()

  await expect(page).toHaveURL(/\/home/)
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Recommended for you')
  await expect(page.getByTestId('recipe-card').first()).toBeVisible()
  await expect(page.getByTestId('feed')).not.toContainText(/spaghetti|pizza|pancakes/i)

  // sign out, then log back in with the same credentials
  await page.getByTestId('user-menu').click()
  await page.getByTestId('sign-out').click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto('/login')
  await page.getByTestId('email').fill(email)
  await page.getByTestId('password').fill('wrong-password')
  await page.getByTestId('submit').click()
  await expect(page.getByRole('alert')).toContainText('Incorrect email or password')
  await page.getByTestId('password').fill('tasty-pass-123')
  await page.getByTestId('submit').click()
  await expect(page).toHaveURL(/\/home/)
})

test('private pages redirect to login', async ({ page }) => {
  await page.goto('/saved')
  await expect(page).toHaveURL(/\/login/)
})

test('demo persona: safe feed, skip, save, rate', async ({ page }) => {
  await demo(page, 'vegan_vera')
  const cards = page.getByTestId('recipe-card')
  await expect(cards.first()).toBeVisible()

  for (const name of await page.getByTestId('recipe-name').allInnerTexts()) {
    expect(name).not.toMatch(MEAT)
  }

  const before = await cards.count()
  await cards.first().getByTestId('skip').click()
  await expect(cards).toHaveCount(before - 1)

  // save the first remaining card, check it shows up on /saved
  const savedName = await cards.first().getByTestId('recipe-name').innerText()
  await cards.first().getByTestId('heart').click()
  await page.getByRole('link', { name: 'Saved' }).first().click()
  await expect(page.getByTestId('saved-grid')).toContainText(savedName)

  // open it and rate
  await page.getByTestId('recipe-tile').filter({ hasText: savedName }).click()
  await expect(page.getByTestId('recipe-title')).toHaveText(savedName)
  await page.getByRole('button', { name: '5 stars' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Thanks' })).toBeVisible()
})

test('modify a non-vegan recipe into a vegan one and see the diff', async ({ page }) => {
  await demo(page, 'omni_omar')
  await page.goto('/recipes/100003') // Chicken Tikka Masala
  await page.getByTestId('modify-diets').getByRole('button', { name: 'Vegan' }).click()
  await page.getByTestId('run-modify').click()

  await expect(page.getByTestId('guardrail-pass')).toBeVisible()
  await expect(page.getByTestId('diff')).toContainText('chicken breast')
  await expect(page.getByTestId('usage')).toContainText('tokens')
  await expect(page.getByTestId('recipe-title')).toContainText('vegan')
  await expect(page.getByTestId('ingredients')).not.toContainText('chicken breast')
  await page.getByTestId('view-original').click()
  await expect(page.getByTestId('ingredients')).toContainText('chicken breast')
})

test('explore: search and filter', async ({ page }) => {
  await demo(page, 'gf_gabe')
  await page.goto('/explore')
  await page.getByTestId('explore-search').fill('curry')
  await page.getByTestId('explore-search').press('Enter')
  await expect(page).toHaveURL(/q=curry/)
  const tiles = page.getByTestId('recipe-tile')
  // the URL updates a tick before React re-renders, so poll until every tile matches
  await expect
    .poll(async () => {
      const texts = await tiles.allInnerTexts()
      return texts.length > 0 && texts.every((t) => /curry/i.test(t))
    })
    .toBe(true)
  await expect(page.getByTestId('explore-results')).toHaveAttribute('aria-busy', 'false')

  // cuisine filter narrows further
  await page.getByTestId('cuisine-filter').getByRole('button', { name: 'Thai' }).click()
  await expect(page).toHaveURL(/cuisine=thai/)
  await expect
    .poll(async () => tiles.evaluateAll((els) => [...new Set(els.map((e) => e.getAttribute('data-cuisine')))]))
    .toEqual(['thai'])
})

test('explore: "fits my diet" hides unsafe recipes until turned off', async ({ page }) => {
  await demo(page, 'vegan_vera')
  await page.goto('/explore?q=chicken')
  await expect(page.getByTestId('fits-me')).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByTestId('explore-results')).toHaveAttribute('aria-busy', 'false')
  await expect(page.getByTestId('recipe-tile')).toHaveCount(0)
  await page.getByTestId('fits-me').click()
  await expect(page).toHaveURL(/all=1/)
  await expect(page.getByTestId('recipe-tile').first()).toContainText(/chicken/i)
  await expect(page.getByTestId('recipe-tile').first()).toContainText(/Can be made vegan/)
})
