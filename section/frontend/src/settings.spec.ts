import { describe, it, expect } from 'vitest'
import type { SettingControl } from '@sentinel/shell-api/types/settings'
import { getSettingItems, getSettingsSections } from '@sentinel/shell-api/shell/settingsRegistry'
import { registerSeaSettings } from './settings'
import SeaAisSdrSourceControl from './settings/SeaAisSdrSourceControl.vue'
import SeaLabelFieldsControl from './settings/SeaLabelFieldsControl.vue'
import SeaMapLayersControl from './settings/SeaMapLayersControl.vue'

registerSeaSettings()

/**
 * Sea's part of the Settings catalogue: which control edits each setting, with
 * which props and events, and its card layout. Pinned, so moving a setting
 * can't silently change how it is edited.
 */
const EXPECTED: Array<[id: string, control: SettingControl]> = [
  ['sea-ais-sdr-source', { component: SeaAisSdrSourceControl, emits: ['stage'] }],
  [
    'sea-map-layers',
    { component: SeaMapLayersControl, emits: ['stage'], layout: 'half', naturalHeight: true },
  ],
  ['sea-label-fields', { component: SeaLabelFieldsControl, emits: ['stage'], layout: 'half' }],
]

describe('Sea settings catalogue', () => {
  it('adds the SEA page to the Settings nav', () => {
    expect(getSettingsSections()).toContainEqual({
      key: 'sea',
      label: 'SEA',
      order: 30,
      domain: true,
    })
  })

  it('lists every setting in order, with the control that edits it', () => {
    const seaItems = getSettingItems().filter((item) => item.section === 'sea')
    expect(seaItems.map((item) => [item.id, item.control])).toEqual(EXPECTED)
  })

  it('labels every item with the section’s nav label', () => {
    const seaItems = getSettingItems().filter((item) => item.section === 'sea')
    expect(new Set(seaItems.map((item) => item.sectionLabel))).toEqual(new Set(['SEA']))
  })
})
