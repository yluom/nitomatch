<script setup lang="ts">
// The points without the waiting between them, all of them (the condensed match) or those of `picked`: two videos,
// one beside the other. How long it will be, what may be missing from it, then its progress, and the video made, to
// watch and to download.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, clock, type Job, type Match, type MatchPoint } from '../lib/api'
import { condensedSeconds } from '../lib/play'

const props = defineProps<{ id: string; job: Job; match: Match; busy: boolean; picked?: MatchPoint[] }>()
const emit = defineEmits<{ make: []; cancel: [] }>()
const { t } = useI18n()

const list = computed(() => props.picked ?? props.match.points)
const points = computed(() => list.value.length)
const whole = computed(() => props.match.video.duration_s)
const length = computed(() => condensedSeconds(list.value, whole.value))
/** the points the score says were played, but that the analysis did not see */
const missed = computed(() => props.match.points.reduce((n, p) => n + p.missed_before, 0))
const making = computed(() => props.busy && !!props.job.only_condensed && !!props.job.picking === !!props.picked)
const percent = computed(() => Math.round((props.job.progress || 0) * 100))
const kind = computed(() => (props.picked ? 'picked' : 'condensed'))
const made = computed(() => (making.value ? null : props.job[kind.value]))
/** the video at hand shows the points asked */
const same = computed(() => {
  if (!props.picked) return true
  const starts = props.job.picked?.starts ?? []
  return starts.length === points.value && props.picked.every((p) => starts.includes(p.t0))
})
const watching = ref(false)
const megabytes = (b: number) => Math.max(1, Math.round(b / 1e6))
</script>

<template>
  <section class="panel">
    <div class="stack tight">
      <h2>{{ picked ? t('tt.condensed.picked.title') : t('tt.condensed.title') }}</h2>
      <small>{{ picked ? t('tt.condensed.picked.help') : t('tt.condensed.help') }}</small>
    </div>
    <p class="figure">
      <b>{{ clock(Math.round(length)) }}</b> {{ t('tt.condensed.instead', { whole: clock(whole) }) }} ·
      {{ t('tt.job.points', { n: points }, points) }}
    </p>
    <p v-if="!picked" class="notice warn">
      {{ t('tt.condensed.missing') }}
      <template v-if="missed">{{ t('tt.condensed.missed', { n: missed }, missed) }}</template>
    </p>
    <template v-if="making">
      <div class="spread">
        <span role="status">{{ t('tt.condensed.making') }}</span>
        <span>{{ percent }} %</span>
      </div>
      <progress :value="percent" max="100" :aria-label="t('tt.condensed.making')"></progress>
      <div class="row">
        <button type="button" class="btn sm ghost danger" :disabled="job.cancelling" @click="emit('cancel')">
          {{ t('tt.condensed.stop') }}
        </button>
      </div>
    </template>
    <p v-if="made?.stale" class="notice warn">{{ t('tt.condensed.stale') }}</p>
    <p v-if="made && !same" class="muted">
      {{ t('tt.condensed.picked.other', { n: made.points, length: clock(Math.round(made.duration_s)) }, made.points) }}
    </p>
    <div v-if="!making" class="row">
      <a v-if="made" class="btn" :class="{ primary: !made.stale && same }" :href="api.downloadPointsVideoUrl(id, kind)">
        {{ t('tt.condensed.download', { mb: megabytes(made.bytes) }) }}
      </a>
      <button v-if="made" type="button" class="btn" :aria-expanded="watching" @click="watching = !watching">
        {{ watching ? t('tt.condensed.close') : t('tt.condensed.watch') }}
      </button>
      <button
        v-if="!made || made.stale || !same"
        type="button"
        class="btn primary"
        :disabled="busy || !points"
        @click="emit('make')"
      >
        {{ made && same ? t('tt.condensed.again') : picked ? t('tt.condensed.picked.make') : t('tt.condensed.make') }}
      </button>
    </div>
    <video v-if="made && watching" :src="api.pointsVideoUrl(id, kind, made.made_at)" controls playsinline></video>
  </section>
</template>

<style scoped>
.figure {
  margin: 0;
}
.figure b {
  font-size: 22px;
  font-variant-numeric: tabular-nums;
}
progress {
  width: 100%;
  accent-color: var(--accent);
}
video {
  width: 100%;
  max-height: 70vh;
  border-radius: var(--radius);
  background: #000;
}
</style>
