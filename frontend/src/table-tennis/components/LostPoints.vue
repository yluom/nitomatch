<script setup lang="ts">
// How a player lost their points: on their own faults (filled) or on the opponent's winner (outlined). A line picked
// plays its points under it. The points whose end was not seen are counted apart, in words.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { LOST, type Lost, type Match } from '../lib/api'
import PointsPlayer from './PointsPlayer.vue'

const props = defineProps<{ video: string; match: Match; side: '0' | '1' }>()
const emit = defineEmits<{ watch: [t: number] }>()
/** the line whose points are playing */
const picked = defineModel<string | null>({ required: true })
const { t } = useI18n()

const key = (k: Lost) => `lost-${k}`
const lost = computed(() => props.match.stats[props.side].lost)
const lines = computed(() =>
  LOST.filter((k) => k !== 'unread')
    .map((k) => ({ k, ids: lost.value?.[k] ?? [] }))
    .filter(({ ids }) => ids.length),
)
const read = computed(() => lines.value.reduce((n, l) => n + l.ids.length, 0))
const faults = computed(() => read.value - (lost.value?.beaten.length ?? 0))
const unread = computed(() => lost.value?.unread.length ?? 0)
const most = computed(() => Math.max(1, ...lines.value.map((l) => l.ids.length)))
</script>

<template>
  <section v-if="read" class="panel" :class="`p${side}`">
    <div class="stack tight">
      <h2>{{ t('tt.coach.lost.title') }}</h2>
      <p>{{ t('tt.coach.lost.sum', { faults, read }) }}</p>
      <small>{{ t('tt.coach.lost.tap') }}</small>
    </div>
    <div>
      <div v-for="{ k, ids } in lines" :key="k">
        <button
          type="button"
          class="line"
          :class="[k, { on: picked === key(k) }]"
          :aria-expanded="picked === key(k)"
          @click="picked = picked === key(k) ? null : key(k)"
        >
          <span>{{ t(`tt.coach.lost.${k}`) }}</span>
          <b>{{ ids.length }}</b>
          <span class="track"><i :style="{ width: `${(ids.length / most) * 100}%` }"></i></span>
        </button>
        <PointsPlayer
          v-if="picked === key(k)"
          class="film"
          :video="video"
          :match="match"
          :ids="ids"
          @close="picked = null"
          @watch="emit('watch', $event)"
        />
      </div>
    </div>
    <small v-if="unread">{{ t('tt.coach.lost.unread', { n: unread }, unread) }}</small>
  </section>
</template>

<style scoped>
.p0 {
  --fill: var(--fill-0);
}
.p1 {
  --fill: var(--fill-1);
}
.line {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 4px 10px;
  width: 100%;
  min-height: 48px;
  padding: 7px 8px;
  border: 0;
  border-radius: var(--radius);
  background: none;
  color: inherit;
  font: inherit;
  line-height: 1.2;
  text-align: left;
  cursor: pointer;
}
.line:hover,
.line.on {
  background: rgba(255, 255, 255, 0.07);
}
.line b {
  font-variant-numeric: tabular-nums;
}
.track {
  grid-column: 1 / -1;
}
.track i {
  display: block;
  box-sizing: border-box;
  height: 12px;
  border: 2px solid var(--fill);
  border-radius: 0 4px 4px 0;
  background: var(--fill);
}
.beaten i {
  background: none;
}
.film {
  padding: 6px 0 12px;
}
</style>
