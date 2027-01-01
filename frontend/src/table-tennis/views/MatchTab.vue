<script setup lang="ts">
// The match: which points to watch (PointPicker), the video that plays them at once, the panels that follow it (LivePanel), a
// ribbon of every point, the video to make of those picked, and their list, to untick, watch again and correct. A correction (the winner of a point, a rally that is not a point) is computed
// again on the server, the score that follows with it.
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import CondensedMatch from '../components/CondensedMatch.vue'
import FilmPlayer from '../components/FilmPlayer.vue'
import GameScores from '../components/GameScores.vue'
import LivePanel from '../components/LivePanel.vue'
import PointPicker from '../components/PointPicker.vue'
import { clock, type Job, type Match, type MatchPoint, type Settings, type Side } from '../lib/api'
import { ANY, asksNothing, fits, type Wanted } from '../lib/pick'
import { AFTER_S, BEFORE_S, condensedSeconds, doubtful, howKey, inPlay, keyOf, pointAt } from '../lib/play'

const props = defineProps<{
  id: string
  job: Job
  video: string
  /** the video's time when the part analysed starts */
  offset?: number
  match: Match
  editable: boolean
  /** a word on the video shown (not drawn yet, drawn before a correction) */
  note?: string
  /** a time to open the video at (a stroke picked in another tab) */
  at?: number | null
}>()
const emit = defineEmits<{
  correct: [changes: Partial<Pick<Settings, 'point_overrides' | 'game_scores'>>]
  replay: [point: number]
  /** a video of the points that start at these times */
  film: [starts: number[]]
  cancel: []
}>()
const { t } = useI18n()

const player = ref<InstanceType<typeof FilmPlayer> | null>(null)
/** read by what follows the video at every frame: held in an object, so that the page itself is not drawn again */
const time = reactive({ now: props.at ?? 0 })
const paused = computed(() => player.value?.paused ?? true)
const names = computed(() => props.match.names)
const points = computed(() => props.match.points)
const current = computed(() => pointAt(points.value, time.now))
/** the stroke just played, lit in the list for half a second */
const struck = computed(
  () => points.value[current.value]?.hits.find((h) => time.now >= h.t && time.now < h.t + 0.5)?.n ?? 0,
)

// ---- the video -------------------------------------------------------------------------------
let raf = 0
/** the panels follow the picture, not the four times a second a video says its time */
function tick() {
  const v = player.value
  if (v) {
    time.now = v.time() - (props.offset ?? 0)
    if (!paused.value && chain.value) onlyPicked()
  }
  raf = requestAnimationFrame(tick)
}
onMounted(() => (raf = requestAnimationFrame(tick)))
onBeforeUnmount(() => cancelAnimationFrame(raf))

const RATES = [0.25, 0.5, 1, 1.5]
const rate = ref(1)

/** without the waiting between the points: always when some are chosen */
const skip = ref(true)
const chain = computed(() => skip.value || !asksNothing(wanted.value))
/** a point asked for by name is played even when it is not picked */
const asked = ref(-1)
/** the last point picked was played to its end: playing again starts over */
let over = false
const opens = (i: number) => points.value[i].t0 - BEFORE_S + 0.02 // the picture found may be just before the time asked
const after = (i: number) => points.value.findIndex((_, k) => k > i && picked.value.has(k))
function onlyPicked() {
  const i = current.value
  const here = points.value[i]
  if (here && (picked.value.has(i) || i === asked.value) && inPlay(here, time.now)) {
    over = false
    // the next one is made ready while this one is played
    const next = after(i)
    if (next >= 0) player.value?.prepare(opens(next) + (props.offset ?? 0))
    return
  }
  const next = after(i)
  // too short a wait to jump over
  if (next >= 0 && next === i + 1 && opens(next) - time.now < 1) return
  if (next >= 0) watchPoint(next)
  else if (over) watchPoint(after(-1))
  else {
    over = true
    player.value?.pause()
  }
}
function seek(time: number, play = true) {
  player.value?.goTo(Math.max(0, time) + (props.offset ?? 0), play)
}
function watchPoint(i: number) {
  if (i < 0) return
  over = false
  asked.value = i
  seek(opens(i))
}
function step(by: number) {
  watchPoint(by > 0 ? after(current.value) : ([...picked.value].filter((k) => k < current.value).pop() ?? -1))
}
function ready() {
  if (props.at != null) seek(props.at - 0.6)
  // a film often opens on black, or on people getting ready: shown at the first point instead
  else if (points.value.length) seek(points.value[0].t0 - BEFORE_S / 2, false)
}
function keys(ev: KeyboardEvent) {
  const el = ev.target as HTMLElement
  if (ev.ctrlKey || ev.metaKey || ev.altKey || ['INPUT', 'SELECT', 'TEXTAREA', 'VIDEO'].includes(el.tagName)) return
  if (ev.key === 'n') step(1)
  else if (ev.key === 'p') step(-1)
}
onMounted(() => window.addEventListener('keydown', keys))
onBeforeUnmount(() => window.removeEventListener('keydown', keys))

// ---- the list --------------------------------------------------------------------------------
const wanted = ref<Wanted>({ ...ANY })
/** who watches, found again in the next match by their name */
const ME = 'nitomatch.tt.me'
const me = ref(Math.max(0, names.value.indexOf(localStorage.getItem(ME) ?? '')))
watch(me, (k) => localStorage.setItem(ME, names.value[k]))
/** the points unticked one by one, by the time they start at: a correction may number them again */
const unticked = ref(new Set<number>())
/** a choice is played at once; the point under way goes on when it is one of those asked */
watch([wanted, me], () => {
  unticked.value.clear()
  if (asksNothing(wanted.value) && paused.value) return
  const here = points.value[current.value]
  if (picked.value.has(current.value) && inPlay(here, time.now) && time.now < here.t1) player.value?.play()
  else watchPoint(after(-1))
})
function toggle(p: MatchPoint) {
  if (!unticked.value.delete(p.t0)) unticked.value.add(p.t0)
}
const shown = computed(() => points.value.map((p, i) => ({ p, i })).filter(({ p }) => fits(p, wanted.value, me.value)))
const kept = computed(() => shown.value.filter(({ p }) => !unticked.value.has(p.t0)))
const picked = computed(() => new Set(kept.value.map(({ i }) => i)))
const keptPoints = computed(() => kept.value.map(({ p }) => p))
const length = computed(() => clock(Math.round(condensedSeconds(keptPoints.value, props.match.video.duration_s))))
/** which of the points picked is under way, from 1 */
const rank = computed(() => keptPoints.value.indexOf(points.value[current.value]) + 1)
const STROKES = [5, 10]
const longer = (by: number) => ({ ...wanted.value, strokes: wanted.value.strokes + by })
const canBe = (w: Wanted) =>
  w.strokes >= STROKES[0] && w.strokes <= STROKES[1] && points.value.some((p) => fits(p, w, me.value))
const winners = computed((): Wanted => ({ ...wanted.value, end: wanted.value.end === 'myWinner' ? 'won' : 'myWinner' }))
const unsure = computed(() => {
  if (wanted.value.end === 'myWinner') return 'winner'
  if (wanted.value.end === 'myFault') return 'fault'
  return wanted.value.end ? 'result' : ''
})
const makeVideo = () =>
  emit(
    'film',
    keptPoints.value.map((p) => p.t0),
  )
const filming = computed(() => !props.editable && !!props.job.only_condensed && !!props.job.picking)
/** the games, for the headings of the list and the gaps of the ribbon */
const gameNo = (p: MatchPoint) => p.score_before.games[0] + p.score_before.games[1] + 1
const games = computed(() => {
  const out: { n: number; points: { p: MatchPoint; i: number }[] }[] = []
  points.value.forEach((p, i) => {
    const n = gameNo(p)
    if (out[out.length - 1]?.n !== n) out.push({ n, points: [] })
    out[out.length - 1].points.push({ p, i })
  })
  return out
})
const list = ref<HTMLElement | null>(null)
watch(current, async (i) => {
  await nextTick()
  const row = list.value?.querySelector<HTMLElement>(`[data-point="${i}"]`)
  if (!row || !list.value || paused.value) return
  // only the list moves, never the page
  const top = row.offsetTop - list.value.offsetTop
  if (top < list.value.scrollTop || top + row.offsetHeight > list.value.scrollTop + list.value.clientHeight)
    list.value.scrollTo({ top: top - 60, behavior: 'smooth' })
})

// ---- corrections -----------------------------------------------------------------------------
const overrides = computed(() => ({ ...(props.match.settings.point_overrides || {}) }))
function said(p: MatchPoint, w: { winner: Side } | { ignore: true } | null) {
  const o = overrides.value
  // the engine finds a correction by the time the point starts at, half a second around
  for (const k of Object.keys(o)) if (Math.abs(Number(k) - p.t0) <= 0.6) delete o[k]
  if (w) o[keyOf(p)] = w
  emit('correct', { point_overrides: o })
}
const ignored = computed(() => Object.values(overrides.value).filter((o) => o.ignore).length)
const restore = () =>
  emit('correct', { point_overrides: Object.fromEntries(Object.entries(overrides.value).filter(([, v]) => !v.ignore)) })
const scoreOf = (p: MatchPoint) => `${p.score_before.points[0]} – ${p.score_before.points[1]}`
</script>

<template>
  <div class="match">
    <div class="stage">
      <div class="stack big">
        <section class="panel film">
          <PointPicker v-model="wanted" v-model:me="me" :points="points" :names="names" />
          <FilmPlayer ref="player" :src="video" :rate="rate" @ready="ready" />
          <div class="row">
            <button
              type="button"
              class="btn sm"
              :title="`${t('tt.points.prev')} (P)`"
              :aria-label="t('tt.points.prev')"
              @click="step(-1)"
            >
              ‹
            </button>
            <span class="rank">{{ rank || '–' }} / {{ kept.length }}</span>
            <button
              type="button"
              class="btn sm"
              :title="`${t('tt.points.next')} (N)`"
              :aria-label="t('tt.points.next')"
              @click="step(1)"
            >
              ›
            </button>
            <select v-model.number="rate" :aria-label="t('tt.points.speed')">
              <option v-for="r in RATES" :key="r" :value="r">{{ r }}×</option>
            </select>
            <label v-if="asksNothing(wanted)" class="skip" :title="t('tt.points.chainHelp')">
              <input v-model="skip" type="checkbox" /> {{ t('tt.points.chain') }}
            </label>
            <button v-if="current >= 0" type="button" class="btn sm ghost" @click="emit('replay', current)">
              {{ t('tt.points.replay') }}
            </button>
          </div>
          <div v-if="!asksNothing(wanted)" class="row">
            <span v-if="wanted.strokes > 1" class="row" role="group" :aria-label="t('tt.pick.strokes')">
              <button
                type="button"
                class="btn sm"
                :aria-label="t('tt.pick.fewer')"
                :disabled="!canBe(longer(-1))"
                @click="wanted = longer(-1)"
              >
                −
              </button>
              {{ t('tt.pick.orMore', { n: wanted.strokes }) }}
              <button
                type="button"
                class="btn sm"
                :aria-label="t('tt.pick.more')"
                :disabled="!canBe(longer(1))"
                @click="wanted = longer(1)"
              >
                +
              </button>
            </span>
            <label v-if="wanted.end === 'won' || wanted.end === 'myWinner'" class="skip">
              <input type="checkbox" :checked="wanted.end === 'myWinner'" @change="wanted = winners" />
              {{ t('tt.pick.winners') }}
            </label>
            <button
              v-if="!filming && !job.picked"
              type="button"
              class="btn sm"
              :disabled="!editable || !kept.length"
              @click="makeVideo"
            >
              {{ t('tt.pick.make', { length }) }}
            </button>
          </div>
          <small v-if="unsure" class="warn">{{ t(`tt.pick.unsure.${unsure}`) }}</small>
          <div class="ribbon">
            <div v-for="g in games" :key="g.n" class="game" :style="{ flexGrow: g.points.length }">
              <small>{{ t('tt.live.game', { n: g.n }) }}</small>
              <div class="blocks">
                <button
                  v-for="{ p, i } in g.points"
                  :key="p.id"
                  type="button"
                  :class="[`w${p.winner}`, { on: i === current, dim: !picked.has(i) }]"
                  :style="{ height: `${8 + Math.min(18, p.strokes * 1.6)}px` }"
                  :title="`${clock(p.t0)} · ${scoreOf(p)} · ${t('tt.live.wins', { name: names[p.winner] })} · ${t('tt.points.strokes', { n: p.strokes }, p.strokes)}`"
                  :aria-label="`${scoreOf(p)}, ${t('tt.live.wins', { name: names[p.winner] })}`"
                  @click="watchPoint(i)"
                ></button>
              </div>
            </div>
          </div>
          <small v-if="note">{{ note }}</small>
        </section>
        <CondensedMatch
          v-if="filming || job.picked"
          :id="id"
          :job="job"
          :match="match"
          :busy="!editable"
          :picked="keptPoints"
          @make="makeVideo"
          @cancel="emit('cancel')"
        />
      </div>
      <section class="panel"><LivePanel :match="match" :time="time" /></section>
    </div>

    <section class="panel">
      <header>
        <div class="stack tight">
          <h2>
            {{ t('tt.points.title') }} <small>{{ kept.length }}</small>
          </h2>
          <small>{{ t('tt.points.help') }}</small>
        </div>
        <button v-if="ignored && editable" type="button" class="btn sm ghost" @click="restore">
          {{ t('tt.points.restore', { n: ignored }, ignored) }}
        </button>
      </header>
      <details v-if="editable">
        <summary>{{ t('tt.points.games.fix') }}</summary>
        <GameScores :match="match" @correct="emit('correct', { game_scores: $event })" />
      </details>
      <p v-if="!shown.length" class="muted">{{ t('tt.points.empty') }}</p>
      <ol ref="list" class="points">
        <li
          v-for="{ p, i } in shown"
          :key="p.id"
          :data-point="i"
          :class="[`w${p.winner}`, { on: i === current, off: !picked.has(i) }]"
        >
          <label class="keep" :title="t('tt.pick.keep')">
            <input
              type="checkbox"
              :checked="picked.has(i)"
              :aria-label="`${t('tt.pick.keep')}, ${clock(p.t0)}`"
              @change="toggle(p)"
            />
          </label>
          <button type="button" class="go-to" @click="watchPoint(i)">
            <span class="time">{{ clock(p.t0) }}</span>
            <span class="score">
              <small>{{ p.score_before.games[0] }}-{{ p.score_before.games[1] }}</small> {{ scoreOf(p) }}
            </span>
            <span class="named won" :class="{ unsure: doubtful(p) }">
              <i class="key" :class="`s${p.winner}`"></i><b>{{ names[p.winner] }}</b>
              <em>{{ t(`tt.how.${howKey(p)}`, { name: names[1 - p.winner] }) }}</em>
            </span>
            <span class="served"
              ><small>{{ t('tt.points.server', { name: names[p.server] }) }}</small></span
            >
          </button>
          <div class="shots">
            <button
              v-for="h in p.hits"
              :key="h.n"
              type="button"
              class="shot"
              :class="[`s${h.side}`, { guessed: !h.seen, now: i === current && struck === h.n }]"
              :title="
                [t(`tt.kinds.${h.kind}`), h.stroke && t(`tt.strokes.${h.stroke}`), h.spin && t(`tt.spins.${h.spin}`)]
                  .filter(Boolean)
                  .join(' · ')
              "
              @click="seek(h.t - 0.5)"
            >
              {{ t(`tt.kinds.${h.kind}`) }}
              <b v-if="h.speed_kmh != null">{{ Math.round(h.speed_kmh) }}</b>
            </button>
            <small v-if="p.missed_before" class="warn">{{
              t('tt.points.missed', { n: p.missed_before }, p.missed_before)
            }}</small>
          </div>
          <div v-if="editable" class="fix">
            <small>{{ t('tt.points.wonBy') }}</small>
            <button
              v-for="(s, k) in ['A', 'B'] as Side[]"
              :key="s"
              type="button"
              class="btn sm"
              :class="{ active: p.winner === k }"
              :aria-pressed="p.winner === k"
              @click="said(p, { winner: s })"
            >
              {{ names[k] }}
            </button>
            <button v-if="p.corrected" type="button" class="btn sm ghost" @click="said(p, null)">
              {{ t('tt.points.auto') }}
            </button>
            <button type="button" class="btn sm ghost danger" @click="said(p, { ignore: true })">
              {{ t('tt.points.ignore') }}
            </button>
          </div>
        </li>
      </ol>
    </section>
  </div>
</template>

<style scoped>
.match {
  display: grid;
  gap: 16px;
  min-width: 0;
}
.stage {
  display: grid;
  gap: 16px;
  grid-template-columns: minmax(0, 1fr) minmax(300px, 380px);
  align-items: start;
}
@media (max-width: 1080px) {
  .stage {
    grid-template-columns: minmax(0, 1fr);
  }
}
.rank {
  min-width: 52px;
  text-align: center;
  font-variant-numeric: tabular-nums;
}
.skip {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  min-height: 32px;
  cursor: pointer;
}
summary {
  cursor: pointer;
  color: var(--muted);
}
details[open] summary {
  margin-bottom: 8px;
}

.ribbon {
  display: flex;
  gap: 14px;
  min-width: 0;
}
.game {
  flex-basis: 0;
  min-width: 0;
  display: grid;
  gap: 4px;
}
.blocks {
  display: flex;
  gap: 2px;
  align-items: flex-end;
  height: 28px;
}
.blocks button {
  all: unset;
  box-sizing: border-box;
  flex: 1 1 0;
  min-width: 2px;
  border-radius: 3px 3px 0 0;
  cursor: pointer;
  opacity: 0.75;
}
.blocks .w0 {
  background: var(--fill-0);
}
.blocks .w1 {
  background: var(--fill-1);
}
.blocks .dim {
  opacity: 0.2;
}
.blocks button:hover,
.blocks .on {
  opacity: 1;
}
.blocks .on {
  outline: 2px solid #fff;
  outline-offset: 1px;
}
.blocks button:focus-visible {
  outline: 2px solid var(--accent-2);
}
.points {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 6px;
  max-height: 70vh;
  overflow: auto;
  position: relative;
}
.points li {
  border: 1px solid var(--line);
  border-left-width: 3px;
  border-radius: var(--radius);
  padding: 8px 10px;
  display: grid;
  gap: 6px 14px;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
}
.points li.off {
  opacity: 0.5;
}
.keep {
  display: grid;
  place-items: center;
  min-width: 28px;
  min-height: 32px;
  cursor: pointer;
}
.keep input {
  width: 18px;
  height: 18px;
  accent-color: var(--accent);
}
.points li.w0 {
  border-left-color: var(--side-0);
}
.points li.w1 {
  border-left-color: var(--side-1);
}
.points li.on {
  background: rgba(79, 216, 255, 0.07);
}
.go-to {
  all: unset;
  cursor: pointer;
  display: flex;
  gap: 4px 14px;
  flex-wrap: wrap;
  align-items: baseline;
}
.go-to:focus-visible {
  outline: 2px solid var(--accent);
}
.time {
  color: var(--muted);
  font-variant-numeric: tabular-nums;
  min-width: 40px;
}
.score {
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  min-width: 84px;
}
.won em {
  color: var(--muted);
  font-style: normal;
  font-size: 13px;
}
.won.unsure em {
  color: var(--orange);
}
.shots {
  grid-column: 2;
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
}
.shot {
  font: inherit;
  font-size: 12px;
  padding: 1px 8px;
  border-radius: 10px;
  background: var(--panel-2);
  color: var(--text);
  border: 1px solid var(--line);
  cursor: pointer;
  font-variant-numeric: tabular-nums;
}
.shot.s0 {
  border-color: rgba(79, 216, 255, 0.55);
}
.shot.s1 {
  border-color: rgba(255, 181, 71, 0.55);
}
.shot.guessed {
  border-style: dashed;
  color: var(--muted);
}
.shot.now {
  background: #fff;
  color: #04121c;
}
.warn {
  color: var(--orange) !important;
}
.fix {
  grid-column: 3;
  grid-row: 1 / span 2;
  display: flex;
  gap: 6px;
  align-items: center;
  flex-wrap: wrap;
}
/* a point is corrected while it is looked at: the others keep their line free */
.points li:not(.on, :hover, :focus-within) .fix {
  visibility: hidden;
}
@media (max-width: 1080px) {
  .points li {
    grid-template-columns: auto minmax(0, 1fr);
  }
  .fix {
    grid-column: 2;
    grid-row: auto;
  }
  .points li:not(.on) .fix {
    display: none;
  }
}
</style>
