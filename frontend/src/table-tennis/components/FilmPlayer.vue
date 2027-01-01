<script setup lang="ts">
// A video that goes from one moment to another without a break: the next one is made ready in a second player, hidden
// behind the first, and the two change places once it has its picture. In full screen, or where the browser refuses to
// start the second one, the player shown goes there by itself.
import { ref, watch } from 'vue'

const props = defineProps<{ src: string; rate: number }>()
const emit = defineEmits<{ ready: [] }>()

const players = ref<HTMLVideoElement[]>([])
const front = ref(0)
const paused = ref(true)
/** the moment it is on its way to */
let going: number | null = null
let trip = 0

const shown = () => players.value[front.value] as HTMLVideoElement | undefined
const hidden = () => players.value[1 - front.value] as HTMLVideoElement | undefined
const alone = (v: HTMLVideoElement) =>
  document.fullscreenElement === v ||
  document.pictureInPictureElement === v ||
  !!(v as { webkitDisplayingFullscreen?: boolean }).webkitDisplayingFullscreen
const near = (v: HTMLVideoElement, t: number) => Math.abs(v.currentTime - t) < 0.05

/** the picture of the moment it was sent to, or what there is after a while */
function arrived(v: HTMLVideoElement): Promise<void> {
  return new Promise((done) => {
    const until = performance.now() + 5000
    const look = () =>
      (!v.seeking && v.readyState >= 3) || performance.now() > until ? done() : window.setTimeout(look, 15)
    look()
  })
}

function prepare(t: number) {
  const v = hidden()
  if (v && going === null && v.readyState > 0 && !near(v, t)) v.currentTime = t
}
async function goTo(t: number, play = true) {
  const from = shown()
  const to = hidden()
  if (!from) return
  const mine = ++trip
  if (!play || !to || !to.readyState || alone(from)) {
    going = null
    to?.pause()
    from.currentTime = t
    if (play) from.play().catch(() => {})
    return
  }
  going = t
  paused.value = false
  from.pause()
  if (!near(to, t)) to.currentTime = t
  await arrived(to)
  if (mine !== trip) return
  to.muted = from.muted
  to.volume = from.volume
  to.playbackRate = props.rate
  try {
    await to.play()
  } catch {
    if (mine !== trip) return
    going = null
    from.currentTime = t
    from.play().catch(() => (paused.value = true))
    return
  }
  if (mine !== trip) return
  front.value = 1 - front.value
  going = null
}
function state(k: number, is: boolean) {
  if (k === front.value && going === null) paused.value = is
}
function loaded(k: number) {
  players.value[k].playbackRate = props.rate
  if (k === front.value) emit('ready')
}
watch(
  () => props.rate,
  (r) => players.value.forEach((v) => (v.playbackRate = r)),
)

defineExpose({
  paused,
  prepare,
  goTo,
  /** where the video is, or is on its way to */
  time: () => going ?? shown()?.currentTime ?? 0,
  play: () =>
    void shown()
      ?.play()
      .catch(() => {}),
  pause: () => shown()?.pause(),
})
</script>

<template>
  <div class="film-player">
    <video
      v-for="k in [0, 1]"
      :key="k"
      ref="players"
      :src="src"
      :class="{ behind: k !== front }"
      :controls="k === front"
      :aria-hidden="k !== front"
      :tabindex="k === front ? 0 : -1"
      preload="metadata"
      playsinline
      @loadedmetadata="loaded(k)"
      @play="state(k, false)"
      @pause="state(k, true)"
    ></video>
  </div>
</template>

<style scoped>
.film-player {
  display: grid;
}
video {
  grid-area: 1 / 1;
  width: 100%;
  max-height: 74vh;
  border-radius: var(--radius);
  background: #000;
  z-index: 1;
}
/* under the other one, and not gone: a browser may not prepare the picture of a video that is not drawn */
.behind {
  z-index: 0;
  pointer-events: none;
}
</style>
