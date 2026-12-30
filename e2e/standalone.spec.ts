import { test, expect } from '@playwright/test'
import { clearPersistedState, installSeaAppMocks, waitForShellHydration } from './support/seaApp'

/** What differs because Sea is the app's only section, with no SDR section beside it. */
test.describe('Sea as an app of its own', () => {
  test.beforeEach(async ({ page }) => {
    await clearPersistedState(page)
    await installSeaAppMocks(page)
  })

  test('opens on Sea under its own name, with no section links', async ({ page }) => {
    await page.goto('/')
    await waitForShellHydration(page)

    await expect(page).toHaveURL(/\/sea\/$/)
    await expect(page).toHaveTitle('SENTINEL SEA')
    await expect(page.getByRole('region', { name: /sea domain map/i })).toBeAttached()
    await expect(page.getByRole('navigation', { name: /domains/i })).toHaveCount(0)
  })

  test('a port lists its VHF channels as text, with nothing to tune', async ({ page }) => {
    // The shared stub leaves ports off, so the FILTER list holds only vessels.
    const seaSettings = { enabled: true, aisSdrRadioId: 1, defaultLayers: ['vessels', 'ports'] }
    await page.route('/api/settings', (route) => {
      void route.fulfill({ json: { sea: seaSettings, app: {} } })
    })
    await page.route('/api/settings/sea', (route) => {
      void route.fulfill({ json: seaSettings })
    })
    await page.goto('/sea/')
    await waitForShellHydration(page)
    await page.locator('#map-sidebar-rail [data-tab="search"]').click()
    await page.getByRole('combobox', { name: /filter vessels and ports/i }).fill('GBSOU')
    await page.getByRole('option', { name: /southampton/i }).click()

    // The channels reached the page, so the missing buttons are not down to missing data.
    const channels = page.locator('.sea-port-channel')
    await expect(channels.first()).toBeVisible()
    await expect(channels.first()).toContainText(/156\.\d{3} · NFM/)
    await expect(page.locator('button.sea-port-channel')).toHaveCount(0)
  })
})
