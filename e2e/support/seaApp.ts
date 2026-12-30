import type { Page } from '@playwright/test'
import {
  DEPLOYED_SECTIONS,
  installDefaultMocks,
} from '../../sentinel/frontend/vue/e2e/support/mockApi'
import seaVesselsFixture from '../fixtures/sea-vessels.json' with { type: 'json' }

export { openSettingsGroups } from '../../sentinel/frontend/vue/e2e/support/settingsGroups'
export { waitForShellHydration } from '../../sentinel/frontend/vue/e2e/support/hydrationGate'
export { clearPersistedState } from '../../sentinel/frontend/vue/e2e/support/seedStore'

/** The radio chosen for AIS in these specs; the hub accepts it and decodes on it. */
const AIS_RADIO_ID = 1

/** Answers `path` with `body` as JSON. */
async function fulfillJson(page: Page, path: string, body: unknown): Promise<void> {
  await page.route(path, (route) => {
    void route.fulfill({ contentType: 'application/json', body: JSON.stringify(body) })
  })
}

/**
 * The backend of the Sea app, as its browser specs see it: the platform's
 * stubs, with Sea as the only section beside the radio hub and the two SDR
 * Managers. An AIS SDR is chosen and two vessels are live; a spec changes that
 * with `page.route()` after this.
 */
export async function installSeaAppMocks(page: Page): Promise<void> {
  await installDefaultMocks(page)

  // As the real backend lists this app: its section, then the radio services.
  await fulfillJson(page, '/api/app/sections', {
    sections: [
      { id: 'sea', kind: 'section', remoteEntry: '/remotes/sea/remoteEntry.js' },
      ...DEPLOYED_SECTIONS,
    ],
  })
  // Ports are off, so the FILTER pane lists only the fixture's two vessels.
  const seaSettings = {
    enabled: true,
    aisSdrRadioId: AIS_RADIO_ID,
    defaultLayers: ['vessels', 'vesselLabels'],
  }
  await fulfillJson(page, '/api/settings', { sea: seaSettings, app: {} })
  await fulfillJson(page, '/api/settings/sea', seaSettings)

  // Sea starts decoding on the chosen radio when it opens.
  await fulfillJson(page, '/api/sdr/ais/start', {
    status: 'ok',
    radio_id: AIS_RADIO_ID,
    active: true,
  })

  const { vessels: _vessels, ...feed } = seaVesselsFixture
  await fulfillJson(page, '**/api/sea/vessels**', seaVesselsFixture)
  await fulfillJson(page, '**/api/sea/status', feed)
}
