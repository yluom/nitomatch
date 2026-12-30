<script setup lang="ts">
// What the four lengths mean, drawn: half of the table from the side, the net on the left, the first bounce (full) and
// the one that would follow if nobody hit the ball (hollow).
import { useI18n } from 'vue-i18n'
import { LENGTHS, type Length } from '../lib/api'

const { t } = useI18n()
const NET = 10
const EDGE = 74
/** where the first and the second bounce are, the table going from NET to EDGE */
const AT: Record<Length, [number, number]> = {
  short: [24, 50],
  two_bounces: [34, 74],
  neutral: [46, 100],
  long: [68, 114],
}
const path = ([a, b]: [number, number]) =>
  `M${NET - 8} 10 Q${(NET + a) / 2} 4 ${a} 36 Q${(a + b) / 2} ${b > EDGE + 10 ? 2 : 8} ${b} 36`
</script>

<template>
  <ul class="lengths">
    <li v-for="k in LENGTHS" :key="k">
      <svg viewBox="0 0 120 44" aria-hidden="true">
        <path class="table" :d="`M${NET} 40 H${EDGE}`" />
        <path class="net" :d="`M${NET} 40 V28`" />
        <path class="ball" :d="path(AT[k])" />
        <circle :cx="AT[k][0]" cy="36" r="3.5" />
        <circle class="next" :cx="AT[k][1]" cy="36" r="3" />
      </svg>
      <small>{{ t(`tt.stats.ballLength.${k}`) }}</small>
    </li>
  </ul>
</template>

<style scoped>
.lengths {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
  text-align: center;
}
svg {
  display: block;
  width: 100%;
}
path {
  fill: none;
}
.table {
  stroke: var(--text);
  stroke-width: 3;
}
.net {
  stroke: var(--muted);
  stroke-width: 2;
}
.ball {
  stroke: var(--muted);
  stroke-width: 1.2;
  stroke-dasharray: 3 2.5;
}
circle {
  fill: var(--accent);
}
.next {
  fill: none;
  stroke: var(--accent);
  stroke-width: 1.5;
}
</style>
