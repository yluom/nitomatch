<script setup lang="ts">
// What a camera sees of a match, as a sketch: the table, the two players, the score board beside the net.
import { computed } from 'vue'
import { BOARD, type Camera, eyeOf, STANDS } from '../lib/film'
import { BACKHAND, FOREHAND, FOREHAND_FROM_BEHIND } from '../lib/filmPlayers'
import type { V3 } from '../lib/play'
import { CORNERS, HEIGHT, LENGTH, NET_H, NET_Y, POST_OUT, WIDTH } from '../lib/table'

const props = defineProps<{
  camera: Camera
  label: string
  /** the table's corners, pointed out */ corners?: boolean
}>()
const [W, H] = [320, 180]
const see = computed(() => eyeOf(props.camera, W, H))
const line = (...all: V3[]) =>
  all
    .map(see.value)
    .map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`)
    .join(' ')

const top = CORNERS.map(([x, y]): V3 => [x, y, 0])
const LEGS: [number, number][] = [0.25, WIDTH - 0.25].flatMap((x) =>
  [0.4, LENGTH - 0.4].map((y): [number, number] => [x, y]),
)
const players = computed(() => {
  // from right behind, the near player shows their back
  const near = props.camera.eye[0] < WIDTH ? FOREHAND_FROM_BEHIND : FOREHAND
  return STANDS.map(([x, y], end) => {
    const feet = see.value([x, y, -HEIGHT])
    return { ...(end ? BACKHAND : near), at: `translate(${feet.x} ${feet.y}) scale(${feet.k / 100})` }
  })
})
// the board's face: one unit along it and one down it, so that its figures lie in it
const face = computed(() => {
  const [a, b, c] = (
    [
      [BOARD.x, BOARD.y - BOARD.long / 2, BOARD.high],
      [BOARD.x, BOARD.y + BOARD.long / 2, BOARD.high],
      [BOARD.x, BOARD.y - BOARD.long / 2, BOARD.low],
    ] as V3[]
  ).map(see.value)
  return `matrix(${[b.x - a.x, b.y - a.y, c.x - a.x, c.y - a.y, a.x, a.y].map((v) => v.toFixed(2)).join()})`
})
const stand = [-0.25, 0.25].map((d): [V3, V3] => [
  [BOARD.x, BOARD.y + d, BOARD.low],
  [BOARD.x, BOARD.y + d, -HEIGHT],
])
</script>

<template>
  <svg :viewBox="`0 0 ${W} ${H}`" role="img" :aria-label="label">
    <template v-for="end in [1, 0]" :key="end">
      <g :class="`player end${end}`" :transform="players[end].at">
        <path :d="players[end].body" class="body" />
        <path :d="players[end].shorts" class="shorts" />
        <path :d="players[end].shirt" class="shirt" />
        <path :d="players[end].hair" class="hair" />
        <path :d="players[end].racket" class="racket" />
      </g>
      <!-- between the far player and the near one -->
      <g v-if="end === 1">
        <polyline v-for="(l, i) in stand" :key="i" :points="line(...l)" class="leg" />
        <g :transform="face">
          <rect width="1" height="1" class="board" />
          <rect x="0.05" y="0.1" width="0.42" height="0.8" class="card" />
          <rect x="0.53" y="0.1" width="0.42" height="0.8" class="card" />
          <g transform="scale(0.5 1)">
            <text x="0.52" y="0.78">8</text>
            <text x="1.48" y="0.78">6</text>
          </g>
        </g>
        <polyline v-for="([x, y], i) in LEGS" :key="i" :points="line([x, y, 0], [x, y, -HEIGHT])" class="leg" />
        <polygon :points="line(...top)" class="top" />
        <polyline :points="line([WIDTH / 2, 0, 0], [WIDTH / 2, LENGTH, 0])" class="middle" />
        <polygon
          :points="
            line(
              [-POST_OUT, NET_Y, 0],
              [-POST_OUT, NET_Y, NET_H],
              [WIDTH + POST_OUT, NET_Y, NET_H],
              [WIDTH + POST_OUT, NET_Y, 0],
            )
          "
          class="net"
        />
      </g>
    </template>
    <template v-if="corners">
      <circle v-for="(c, i) in top" :key="i" :cx="see(c).x" :cy="see(c).y" r="3.5" class="corner" />
    </template>
  </svg>
</template>

<style scoped>
svg {
  display: block;
  width: 100%;
  aspect-ratio: 16 / 9;
  border-radius: var(--radius);
  background: var(--panel-2);
}
.end0 {
  color: var(--accent);
}
.end1 {
  color: var(--orange);
}
.player path {
  stroke: currentColor;
  stroke-width: 1.2;
  stroke-linejoin: round;
  vector-effect: non-scaling-stroke;
}
.body {
  fill: #21384c;
}
.shirt {
  fill: color-mix(in srgb, currentColor 45%, var(--bg-2));
}
.shorts {
  fill: #05080c;
}
.hair {
  fill: currentColor;
}
.player .racket {
  fill: var(--danger);
  stroke: none;
}
.leg {
  stroke: var(--dim);
  stroke-width: 2;
}
.top {
  fill: #0f5ba8;
  stroke: #f6f9fb;
  stroke-width: 1.5;
  stroke-linejoin: round;
}
.middle {
  stroke: #f6f9fb;
  stroke-width: 0.6;
}
.net {
  fill: rgba(232, 238, 244, 0.3);
  stroke: #f6f9fb;
  stroke-width: 0.8;
}
.board {
  fill: #05080c;
  stroke: var(--muted);
  stroke-width: 1;
  vector-effect: non-scaling-stroke;
}
.card {
  fill: #1b232c;
}
text {
  fill: #fff;
  font-size: 0.78px;
  font-weight: 700;
  text-anchor: middle;
}
.corner {
  fill: var(--accent-2);
}
</style>
