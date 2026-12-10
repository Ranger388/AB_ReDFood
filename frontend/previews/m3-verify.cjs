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
  const routeResponses = []
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text())
  })
  page.on('pageerror', (error) => errors.push(`PAGEERROR ${error.message}`))
  page.on('response', (response) => {
    if (response.url().includes('/api/v1/restaurants/')) {
      console.log('RESP', response.status(), response.url())
    }
    if (response.url().includes('/api/v1/geo/route')) {
      routeResponses.push(response.status())
    }
  })
  page.on('requestfailed', (request) => {
    console.log('REQFAIL', request.url(), request.failure()?.errorText)
  })

  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  await page.locator('textarea').fill('今晚要么在家做，要么附近吃，帮我决定')
  await page.locator('.send-btn').click()
  await page.waitForSelector('.result-card', { timeout: 60000 })
  await page.waitForTimeout(800)

  await page.locator('.rail-nav a[href="/map"]').click()
  await page.waitForTimeout(5000)
  const mapInfo = await page.evaluate(() => {
    const host = document.querySelector('.amap-host')
    return {
      pins: document.querySelectorAll('.amap-pin').length,
      fallbackMarkers: document.querySelectorAll('.map-marker').length,
      amapVisible: Boolean(host) && getComputedStyle(host).display !== 'none',
      canvases: host ? host.querySelectorAll('canvas').length : 0,
      source: document.querySelector('.map-toolbar .map-source')?.textContent?.trim(),
    }
  })
  console.log('MAP', JSON.stringify(mapInfo))

  await page.locator('.map-place').first().click()

  await page.waitForSelector('.map-selection', { timeout: 10000 })
  await page.waitForTimeout(2500)
  console.log('PANEL', await page.locator('.map-selection').innerText())
  const detail = await page.evaluate(() => ({
    blogger: document.querySelector('.visit-meta strong')?.textContent?.trim(),
    review: document.querySelector('.visit-card p')?.textContent?.trim(),
    video: document.querySelector('.visit-video')?.textContent?.replace(/\s+/g, ' ').trim(),
    actions: [...document.querySelectorAll('.visit-actions button')].map((button) =>
      button.textContent.trim(),
    ),
  }))
  console.log('DETAIL', JSON.stringify(detail))
  await page.screenshot({ path: 'previews/m3-map-detail.png' })

  const wantButton = page.getByRole('button', { name: '想去' })
  if ((await wantButton.getAttribute('class'))?.includes('active')) {
    await wantButton.click()
    await page.waitForTimeout(600)
  }
  await wantButton.click()
  await page.waitForTimeout(800)
  const active = await page
    .locator('.visit-actions button', { hasText: '想去' })
    .evaluate((element) => element.className)
  console.log('STATUS', active)

  await page.getByRole('button', { name: '查看路线' }).click()
  await page.waitForSelector('.map-route-bar', { timeout: 10000 })
  await page.waitForTimeout(2500)
  console.log(
    'ROUTE',
    JSON.stringify({
      responses: routeResponses,
      text: (await page.locator('.map-route-bar').innerText()).replace(/\s+/g, ' ').trim(),
    }),
  )

  await page.locator('.rail-nav a[href="/"]').click()
  await page.waitForTimeout(500)
  await page.screenshot({ path: 'previews/m3-workspace.png' })

  await page.setViewportSize({ width: 390, height: 844 })
  await page.locator('.rail-nav a[href="/map"]').click()
  await page.waitForTimeout(1800)
  await page.screenshot({ path: 'previews/m3-map-mobile.png', fullPage: true })

  console.log('ERRORS', JSON.stringify(errors.slice(0, 5)))
  await browser.close()
}

main().catch((error) => {
  console.error(error)
  process.exit(1)
})
