const { chromium } = require(
  'C:/Users/Ranger/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright',
)

const BASE = 'http://127.0.0.1:5173'

async function widths(page) {
  return page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }))
}

async function main() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  })
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } })
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))

  await page.goto(`${BASE}/sessions`, { waitUntil: 'networkidle' })
  await page.waitForSelector('.session-card', { timeout: 10000 })
  console.log('SESSIONS_WIDTH', JSON.stringify(await widths(page)))
  await page.screenshot({ path: 'previews/m2-mobile-sessions.png', fullPage: true })

  await page.locator('.session-card').first().click()
  await page.waitForSelector('.snapshot-note', { timeout: 10000 })
  console.log('DETAIL_WIDTH', JSON.stringify(await widths(page)))
  await page.screenshot({ path: 'previews/m2-mobile-detail.png', fullPage: true })

  await page.goto(`${BASE}/map`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(300)
  console.log('MAP_WIDTH', JSON.stringify(await widths(page)))
  await page.screenshot({ path: 'previews/m2-mobile-map.png', fullPage: true })

  console.log('ERRORS', JSON.stringify(errors))
  await browser.close()
}

main().catch((error) => {
  console.error(error)
  process.exit(1)
})
