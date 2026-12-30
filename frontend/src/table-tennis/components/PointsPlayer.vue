<script setup lang="ts">
// Some points of the match, played one after the other where they are asked for: the page is not left to watch them.
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { clock, type Match, type MatchPoint } from '../lib/api'
import { AFTER_S, BEFORE_S } from '../lib/play'

const props = defineProps<{ video: string; match: Match; ids: number[] }>()
const emit = defineEmits<{ close: []; watch: [t: number] }>()
const { t } = useI18n()

const box = ref<HTMLElement | null>(null)
const player = ref<HTMLVideoElement | null>(null)
const at = ref(0)
const points = computed(() => {
  const byId = new Map(props.match.points.map((p) => [p.id, p]))
  return props.ids.map((id) => byId.get(id)).filter((p): p is MatchPoint => !!p)
})
const point = computed(() => points.value[at.value])

function show(i: number) {
  const v = player.value
  if (!v || !points.value[i]) return
  at.value = i
  v.currentTime = Math.max(0, points.value[i].t0 - BEFORE_S)
  v.play().catch(() => {})
}
/** the point is over: on to the next, or stop after the last (someone who moved further along is left there) */
function tick() {
  const v = player.value
  if (!v || v.paused || v.seeking || !point.value) return
  const over = v.currentTime - point.value.t1 - AFTER_S
  if (over < 0 || over > 1) return
  if (at.value + 1 < points.value.length) show(at.value + 1)
  else v.pause()
}
onMounted(() => box.value?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }))
watch(
  () => props.ids,
  () => show(0),
)
</script>

<template>
  <div v-if="point" ref="box" class="stack player">
    <video
      ref="player"
      :src="video"
      controls
      preload="metadata"
      playsinline
      @loadedmetadata="show(at)"
      @timeupdate="tick"
    ></video>
    <div class="spread">
      <div class="row">
        <button
          type="button"
          class="btn"
          :disabled="at === 0"
          :aria-label="t('tt.points.prev')"
          :title="t('tt.points.prev')"
          @click="show(at - 1)"
        >
          ‹
        </button>
        <span class="nth">
          <b>{{ t('tt.coach.nth', { i: at + 1, n: points.length }) }}</b>
          <small>{{ point.score_before.points.join('-') }} · {{ clock(point.t0) }}</small>
        </span>
        <button
          type="button"
          class="btn"
          :disabled="at === points.length - 1"
          :aria-label="t('tt.points.next')"
          :title="t('tt.points.next')"
          @click="show(at + 1)"
        >
          ›
        </button>
      </div>
      <button type="button" class="btn ghost" @click="emit('close')">{{ t('tt.coach.close') }}</button>
    </div>
    <button type="button" class="link" @click="emit('watch', point.t0)">{{ t('tt.coach.open') }}</button>
  </div>
</template>

<style scoped>
.player {
  width: 100%;
  scroll-margin: 80px 0 16px;
}
video {
  width: 100%;
  aspect-ratio: 16 / 9;
  max-height: 60vh;
  border-radius: var(--radius);
  background: #000;
}
.nth {
  display: grid;
  text-align: center;
  min-width: 7.5em;
  font-variant-numeric: tabular-nums;
}
.link {
  justify-self: start;
  padding: 6px 0;
  border: 0;
  background: none;
  color: var(--accent);
  font: inherit;
  font-size: 14px;
  cursor: pointer;
}
</style>
