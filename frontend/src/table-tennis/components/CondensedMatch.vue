<script setup lang="ts">
// The points without the waiting between them, all of them (the condensed match) or, with `long`, the long rallies
// alone: two videos, one beside the other. How long it will be, what may be missing from it, then its progress, and
// the video made, to watch and to download.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, clock, type Job, type Match } from '../lib/api'
import { condensedSeconds } from '../lib/play'

const props = defineProps<{ id: string; job: Job; match: Match; busy: boolean; long?: boolean }>()
const emit = defineEmits<{ make: [minStrokes: number]; cancel: [] }>()
const { t } = useI18n()

/** the strokes a long rally may be asked to have, and the one proposed first */
const LONG = [5, 6, 7, 8]
const USUAL = 6
const atLeast = (n: number) => props.match.points.filter((p) => p.strokes >= n)
const kept = computed(() => (props.long ? props.job.long_rallies : props.job.condensed))
/** how many strokes are asked: 1 is every point */
const strokes = ref(
  props.long ? (kept.value?.min_strokes ?? [USUAL, ...LONG].find((n) => atLeast(n).length) ?? USUAL) : 1,
)
const kind = computed(() => (props.long ? 'long-rallies' : 'condensed'))
const points = computed(() => atLeast(strokes.value).length)
const whole = computed(() => props.match.video.duration_s)
const length = computed(() => condensedSeconds(atLeast(strokes.value), whole.value))
/** the points the score says were played, but that the analysis did not see */
const missed = computed(() => props.match.points.reduce((n, p) => n + p.missed_before, 0))
const making = computed(
  () => props.busy && !!props.job.only_condensed && (props.job.condensed_strokes ?? 1) > 1 === props.long,
)
const percent = computed(() => Math.round((props.job.progress || 0) * 100))
const made = computed(() => (making.value ? null : kept.value))
/** the video at hand is the one asked */
const same = computed(() => !props.long || made.value?.min_strokes === strokes.value)
const watching = ref(false)
const megabytes = (b: number) => Math.max(1, Math.round(b / 1e6))
</script>

<template>
  <section class="panel">
    <div class="stack tight">
      <h2>{{ long ? t('tt.condensed.long') : t('tt.condensed.title') }}</h2>
      <small>{{ long ? t('tt.condensed.helpLong') : t('tt.condensed.help') }}</small>
    </div>
    <div v-if="long" class="row" role="group" :aria-label="t('tt.condensed.atLeast')">
      <span>{{ t('tt.condensed.atLeast') }}</span>
      <button
        v-for="n in LONG"
        :key="n"
        type="button"
        class="btn sm"
        :class="{ active: strokes === n }"
        :aria-pressed="strokes === n"
        :disabled="making || !atLeast(n).length"
        @click="strokes = n"
      >
        {{ n }}
      </button>
    </div>
    <p class="figure">
      <b>{{ clock(Math.round(length)) }}</b> {{ t('tt.condensed.instead', { whole: clock(whole) }) }} ·
      {{ t('tt.job.points', { n: points }, points) }}
    </p>
    <p class="notice warn">
      {{ long ? t('tt.condensed.missingLong') : t('tt.condensed.missing') }}
      <template v-if="missed && !long">{{ t('tt.condensed.missed', { n: missed }, missed) }}</template>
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
    <p v-if="made && long" class="muted">
      {{ t('tt.condensed.ready') }}
      <b>{{ t('tt.condensed.madeLong', { n: made.min_strokes }) }}</b> · {{ clock(made.duration_s) }} ·
      {{ t('tt.job.points', { n: made.points }, made.points) }}
      <template v-if="!same"> · {{ t('tt.condensed.replaced') }}</template>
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
        @click="emit('make', strokes)"
      >
        {{ made && same ? t('tt.condensed.again') : long ? t('tt.condensed.makeLong') : t('tt.condensed.make') }}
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
