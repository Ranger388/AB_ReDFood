const { chromium } = require(
  'C:/Users/Ranger/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright',
)

const BASE = 'http://127.0.0.1:5173'

async function main() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  })
  const page = await browser.newPage({ viewport: { width: 1440, height: 950 } })
  const errors = []
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text())
  })
  page.on('pageerror', (error) => errors.push(`PAGEERROR ${error.message}`))

  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  await page.locator('textarea').fill('今晚要么在家做，要么附近吃，帮我决定')
  await page.locator('.send-btn').click()
  await page.waitForSelector('.result-card', { timeout: 60000 })
  await page.waitForTimeout(400)

  const both = await page.evaluate(() => ({
    cards: document.querySelectorAll('.result-card').length,
    recipes: document.querySelectorAll('.recipe-card').length,
    restaurants: document.querySelectorAll('.restaurant-card').length,
    intent: document
      .querySelector('.trace-step:nth-child(2)')
      ?.textContent.replace(/\s+/g, ' ')
      .trim(),
  }))
  console.log('BOTH', JSON.stringify(both))

  await page.locator('.rail-nav a[href="/map"]').click()
  await page.waitForSelector('.map-marker', { timeout: 10000 })
  await page.waitForTimeout(300)
  const map = await page.evaluate(() => ({
    markers: document.querySelectorAll('.map-marker').length,
    places: document.querySelectorAll('.map-place').length,
    source: document.querySelector('.map-toolbar .map-source')?.textContent,
    first: [...document.querySelectorAll('.map-place-copy strong')]
      .map((node) => node.textContent)
      .slice(0, 2),
  }))
  console.log('MAP', JSON.stringify(map))

  await page.locator('.map-marker').first().click()
  await page.waitForTimeout(250)
  const selection = await page.evaluate(() => ({
    text: document
      .querySelector('.map-selection')
      ?.textContent.replace(/\s+/g, ' ')
      .trim()
      .slice(0, 160),
    routeVisible: Boolean(document.querySelector('.map-route-bar')),
  }))
  console.log('SELECT', JSON.stringify(selection))

  await page.locator('.map-selection .primary-btn').click()
  await page.waitForTimeout(250)
  console.log(
    'ROUTE',
    await page.evaluate(() =>
      document.querySelector('.map-route-bar')?.textContent.replace(/\s+/g, ' ').trim(),
    ),
  )
  await page.screenshot({ path: 'previews/m2-map.png', fullPage: true })

  await page.locator('.rail-nav a[href="/sessions"]').click()
  await page.waitForSelector('.session-card', { timeout: 10000 })
  const sessions = await page.evaluate(() =>
    [...document.querySelectorAll('.session-card')]
      .slice(0, 3)
      .map((node) => node.textContent.replace(/\s+/g, ' ').trim()),
  )
  console.log('SESSIONS', JSON.stringify(sessions))

  await page.locator('.session-card').first().click()
  await page.waitForSelector('.snapshot-note', { timeout: 10000 })
  const detailUrl = new URL(page.url())
  const before = await page.evaluate(() => ({
    path: location.pathname,
    note: document.querySelector('.snapshot-note')?.textContent.trim(),
    cards: [...document.querySelectorAll('.result-card h4')].map((node) => node.textContent),
    actions: document.querySelectorAll('.card-actions').length,
  }))
  console.log('DETAIL', JSON.stringify(before))

  await page.locator('.rail-nav a[href="/profile"]').click()
  await page.waitForSelector('.switch-row', { timeout: 10000 })
  const peanut = page.locator('.switch-row').first().locator('input')
  if (!(await peanut.isChecked())) await peanut.check({ force: true })
  await page.locator('.page-foot .primary-btn').click()
  await page.waitForTimeout(1500)

  await page.goto(`${BASE}${detailUrl.pathname}`, { waitUntil: 'networkidle' })
  await page.waitForSelector('.snapshot-note', { timeout: 10000 })
  const after = await page.evaluate(() => ({
    note: document.querySelector('.snapshot-note')?.textContent.trim(),
    cards: [...document.querySelectorAll('.result-card h4')].map((node) => node.textContent),
  }))
  console.log('AFTERPROFILE', JSON.stringify(after))
  console.log('UNCHANGED', JSON.stringify(before.cards) === JSON.stringify(after.cards))
  console.log('ERRORS', JSON.stringify(errors))

  await page.locator('.rail-nav a[href="/profile"]').click()
  await page.waitForSelector('.switch-row', { timeout: 10000 })
  const peanutReset = page.locator('.switch-row').first().locator('input')
  if (await peanutReset.isChecked()) await peanutReset.uncheck({ force: true })
  await page.locator('.page-foot .primary-btn').click()
  await page.waitForTimeout(1200)

  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 } })
  const mobileErrors = []
  mobile.on('pageerror', (error) => mobileErrors.push(error.message))
  await mobile.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  const overflow = await mobile.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
    bodyScrollWidth: document.body.scrollWidth,
  }))
  console.log('MOBILE', JSON.stringify(overflow), 'ERRORS', JSON.stringify(mobileErrors))
  await mobile.screenshot({ path: 'previews/m2-mobile.png', fullPage: true })

  await browser.close()
}

main().catch((error) => {
  console.error(error)
  process.exit(1)
})
