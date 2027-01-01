<script setup lang="ts">
// How to film, drawn: where the phone stands, what it should see, and three places to avoid.
import { useI18n } from 'vue-i18n'
import { around, AWAY, BOARD, CAMERA, type Camera, HIGH, STANDS } from '../lib/film'
import { HEIGHT, LENGTH, NET_Y, POST_OUT, WIDTH } from '../lib/table'
import FilmView from './FilmView.vue'

const { t } = useI18n()
const GOOD: Camera = { eye: [CAMERA.x, CAMERA.y, HIGH - HEIGHT], to: [0.55, NET_Y, -0.05], wide: 54 }
const AVOID: Record<string, Camera> = {
  low: { eye: around(40, 5.5, 0.95), to: [0.55, NET_Y, 0], wide: 54 },
  behind: { eye: around(-5, 4.8, 1.7), to: [WIDTH / 2, NET_Y, 0], wide: 54 },
  close: { eye: around(40, 3, 1.8), to: [0.8, NET_Y + 0.5, 0], wide: 54 },
}
const SETTINGS = ['size', 'rate', 'light', 'still']
// the plan, in metres: y up the page
const Y = (y: number) => LENGTH - y
const beam = [-1, 0, 1]
  .map((side) => {
    if (!side) return [CAMERA.x, Y(CAMERA.y)]
    const way = Math.atan2(GOOD.to[1] - CAMERA.y, GOOD.to[0] - CAMERA.x) + (side * GOOD.wide * Math.PI) / 360
    return [CAMERA.x + 14 * Math.cos(way), Y(CAMERA.y + 14 * Math.sin(way))]
  })
  .join(' ')
</script>

<template>
  <section class="panel guide">
    <h2>{{ t('tt.home.filmTitle') }}</h2>
    <div class="main">
      <figure>
        <svg viewBox="-3.4 -1.4 10.4 7.5" role="img" :aria-label="t('tt.film.place')" class="plan">
          <polygon :points="beam" class="cone" />
          <rect x="0" y="0" :width="WIDTH" :height="LENGTH" class="table" />
          <line :x1="-POST_OUT" :y1="Y(NET_Y)" :x2="WIDTH + POST_OUT" :y2="Y(NET_Y)" class="net" />
          <circle v-for="([x, y], end) in STANDS" :key="end" :cx="x" :cy="Y(y)" r="0.3" :class="`end${end}`" />
          <line :x1="BOARD.x" :y1="Y(BOARD.y - 0.4)" :x2="BOARD.x" :y2="Y(BOARD.y + 0.4)" class="board" />
          <text :x="BOARD.x - 0.25" :y="Y(BOARD.y) + 0.15" class="board-name">{{ t('tt.film.score') }}</text>
          <line :x1="WIDTH" :y1="Y(0)" :x2="CAMERA.x" :y2="Y(CAMERA.y)" class="away" />
          <text :x="(WIDTH + CAMERA.x) / 2 + 0.25" :y="Y(CAMERA.y / 2) - 0.1" class="good">{{ AWAY }} m</text>
          <g :transform="`translate(${CAMERA.x} ${Y(CAMERA.y)}) rotate(-45)`">
            <rect x="-0.42" y="-0.13" width="0.84" height="0.26" rx="0.07" class="phone" />
          </g>
          <text :x="CAMERA.x + 0.5" :y="Y(CAMERA.y) + 0.1" class="good">{{ t('tt.film.high') }}</text>
        </svg>
        <figcaption>
          <h3>{{ t('tt.film.place') }}</h3>
          <span class="muted">{{ t('tt.film.placeHelp') }}</span>
        </figcaption>
      </figure>
      <figure>
        <FilmView :camera="GOOD" :label="t('tt.film.seen')" corners />
        <figcaption>
          <h3>{{ t('tt.film.seen') }}</h3>
          <span class="muted">{{ t('tt.film.seenHelp') }}</span>
        </figcaption>
      </figure>
    </div>
    <div class="avoid">
      <figure v-for="(camera, k) in AVOID" :key="k">
        <FilmView :camera="camera" :label="t(`tt.film.${k}`)" />
        <figcaption>✗ {{ t(`tt.film.${k}`) }}</figcaption>
      </figure>
    </div>
    <ul>
      <li v-for="k in SETTINGS" :key="k">{{ t(`tt.film.${k}`) }}</li>
    </ul>
  </section>
</template>

<style scoped>
.guide {
  scroll-margin-top: 72px; /* the bar of the site */
}
.main {
  display: grid;
  gap: 16px;
  align-items: end;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 400px), 1fr));
}
.avoid {
  display: grid;
  gap: 8px;
  grid-template-columns: repeat(3, minmax(0, 1fr));
}
figure {
  margin: 0;
  display: grid;
  gap: 8px;
  min-width: 0;
  align-content: start;
}
.main svg,
.avoid svg {
  border: 2px solid var(--accent-2);
}
.avoid svg {
  border-color: var(--danger);
}
.avoid figcaption {
  color: var(--danger);
  font-size: 14px;
  font-weight: 600;
}
ul {
  margin: 0;
  padding: 0;
  list-style: none;
  font-weight: 700;
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
}
.plan {
  display: block;
  width: 100%;
  aspect-ratio: 16 / 9;
  border-radius: var(--radius);
  background: var(--panel-2);
}
.cone {
  fill: var(--accent-2);
  opacity: 0.12;
}
.table {
  fill: #0f5ba8;
  stroke: #f6f9fb;
  stroke-width: 0.05;
}
.net {
  stroke: #f6f9fb;
  stroke-width: 0.06;
}
.end0 {
  fill: var(--accent);
}
.end1 {
  fill: var(--orange);
}
.board {
  stroke: #f6f9fb;
  stroke-width: 0.14;
}
.away {
  stroke: var(--accent-2);
  stroke-width: 0.06;
  stroke-dasharray: 0.18 0.12;
}
.phone,
.good {
  fill: var(--accent-2);
}
text {
  font-size: 0.46px;
  font-weight: 700;
}
.board-name {
  fill: var(--text);
  text-anchor: end;
}
</style>
