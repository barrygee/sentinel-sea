<template>
  <!-- With no receiver chosen no vessel can ever arrive, so that takes the
       section over with the full-screen card; a decoder that is merely degraded
       keeps the map — its cached vessels are still useful — and says so in a
       banner. -->
  <NoDataOverlay
    v-if="feed.status === 'no-source'"
    domain="sea"
    title="No SDR configured."
    message="Vessels come from an SDR Manager device tuned to AIS. Choose one under Settings › SEA › AIS SDR to continue."
    @open-settings="settingsStore.openPanel('sea')"
  />
  <SettingsLinkedNoticeBanner
    v-else-if="degradedMessage"
    class="sea-source-notice"
    :message="degradedMessage"
  />
</template>

<script setup lang="ts">
/**
 * Says why the Sea map is empty, when it is empty for a reason the operator
 * can act on: a missing receiver, one that can't be reached, a stopped decoder, or a radio that has been
 * tuned away from the AIS channels. Only rendered when there is something to
 * say; a live feed needs no announcement.
 *
 * The missing receiver gets the same full-screen card AIR and COMMS use for
 * their missing SDR, so every section says it the same way.
 */
import { computed } from 'vue'
import { useSettingsStore } from '@sentinel/shell-api/stores/settings'
import type { SeaFeedInfo } from './stores/sea'
import NoDataOverlay from '@sentinel/ui/overlays/NoDataOverlay.vue'
import SettingsLinkedNoticeBanner from '@sentinel/shell-api/overlays/SettingsLinkedNoticeBanner.vue'

const props = defineProps<{ feed: SeaFeedInfo }>()
const settingsStore = useSettingsStore()

/** The banner for a feed that is degraded but still has cached vessels. */
const degradedMessage = computed<string | null>(() => {
  const { status, error } = props.feed
  switch (status) {
    case 'receiver-down':
      return `${error ?? 'The AIS SDR could not be started'}. Check it in Settings › SDR. Sea tries again every minute; vessels shown may be stale.`
    case 'down':
      return `The AIS decoder is not running${error ? ` — ${error}` : ''}. Start it with this app's \`decoders enable ais\` command; vessels shown may be stale.`
    case 'stale':
      return `The AIS receiver has been tuned away from the AIS channels${error ? ` — ${error}` : ''}. It retunes itself within about 15 seconds; vessels shown may be stale.`
    case 'unreachable':
      return 'Cannot reach the Sentinel backend — vessels shown are the last received.'
    default:
      return null
  }
})
</script>
