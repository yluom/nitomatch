<script setup lang="ts">
// The advice for one player at a time (knowledge/table_tennis/coaching.yaml): the three things to work on first, how
// their points were lost, and what works. What to do is said in a few words; the explanation, the drill and the other
// leads are folded, and the points behind each piece of advice play in place.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import LostPoints from '../components/LostPoints.vue'
import PointsPlayer from '../components/PointsPlayer.vue'
import { LEVELS, type Level, type Match, type Settings } from '../lib/api'

const FIRST = 3
const props = defineProps<{ id: string; video: string; match: Match; editable: boolean }>()
const emit = defineEmits<{ correct: [changes: Pick<Settings, 'level'>]; watch: [t: number] }>()
const { t, locale } = useI18n()
const lang = computed(() => (locale.value === 'en' ? 'en' : 'fr'))
const setLevel = (ev: Event) => emit('correct', { level: (ev.target as HTMLSelectElement).value as Level })

/** the player looked at, kept for this match */
const KEY = `nitomatch.tt.coach.${props.id}`
function kept(): '0' | '1' {
  try {
    return localStorage.getItem(KEY) === '1' ? '1' : '0'
  } catch {
    return '0'
  }
}
const side = ref<'0' | '1'>(kept())
/** what is playing: one video at a time on the page */
const playing = ref<string | null>(null)
watch(side, (s) => {
  playing.value = null
  try {
    localStorage.setItem(KEY, s)
  } catch {
    // private browsing: not kept
  }
})
watch(
  () => props.match,
  () => (playing.value = null),
)

const work = computed(() => props.match.advice[side.value].filter((a) => a.kind === 'work'))
const good = computed(() => props.match.advice[side.value].filter((a) => a.kind === 'strength'))
const groups = computed(() => [
  { first: true, list: work.value.slice(0, FIRST) },
  { first: false, list: work.value.slice(FIRST) },
])
</script>

<template>
  <div class="coach">
    <div class="who" role="group" :aria-label="t('tt.coach.who')">
      <small>{{ t('tt.coach.who') }}</small>
      <button
        v-for="s in ['0', '1'] as const"
        :key="s"
        type="button"
        class="btn"
        :class="{ active: side === s }"
        :aria-pressed="side === s"
        @click="side = s"
      >
        <i class="key" :class="`s${s}`"></i><span>{{ match.names[Number(s)] }}</span>
      </button>
    </div>

    <div class="columns">
      <section class="panel">
        <h2>{{ t('tt.coach.first') }}</h2>
        <p v-if="!work.length" class="muted">{{ t('tt.coach.none') }}</p>
        <template v-for="g in groups" :key="`${side}-${g.first}`">
          <component :is="g.first ? 'div' : 'details'" v-if="g.list.length" class="group">
            <summary v-if="!g.first">{{ t('tt.coach.others', { n: g.list.length }) }}</summary>
            <article v-for="(a, i) in g.list" :key="a.id" class="advice">
              <span v-if="g.first" class="no" aria-hidden="true">{{ i + 1 }}</span>
              <div class="stack">
                <div class="stack tight">
                  <h3>{{ a[lang].title ?? a[lang].finding }}</h3>
                  <span v-if="(a.cost ?? 0) >= 1" class="cost">{{
                    t('tt.coach.cost', { n: Math.round(a.cost!) }, Math.round(a.cost!))
                  }}</span>
                </div>
                <p v-if="a[lang].title">{{ a[lang].finding }}</p>
                <button
                  v-if="a.points?.length && playing !== a.id"
                  type="button"
                  class="btn see"
                  @click="playing = a.id"
                >
                  ▶ {{ t('tt.coach.see', { n: a.points.length }, a.points.length) }}
                </button>
              </div>
              <PointsPlayer
                v-if="a.points?.length && playing === a.id"
                class="whole"
                :video="video"
                :match="match"
                :ids="a.points"
                @close="playing = null"
                @watch="emit('watch', $event)"
              />
              <details class="how">
                <summary>{{ t('tt.coach.how') }}</summary>
                <div class="stack more">
                  <p>{{ a[lang].advice }}</p>
                  <p v-if="a[lang].drill">
                    <b>{{ t('tt.coach.drill') }}</b> {{ a[lang].drill }}
                  </p>
                </div>
              </details>
            </article>
          </component>
        </template>
      </section>

      <div class="stack big">
        <LostPoints v-model="playing" :video="video" :match="match" :side="side" @watch="emit('watch', $event)" />
        <section v-if="good.length" class="panel">
          <h2>{{ t('tt.coach.strengths') }}</h2>
          <div v-for="a in good" :key="a.id" class="good stack tight">
            <h3>{{ a[lang].title ?? a[lang].finding }}</h3>
            <p v-if="a[lang].title">{{ a[lang].finding }}</p>
            <small>{{ a[lang].advice }}</small>
          </div>
        </section>
      </div>
    </div>

    <details class="about">
      <summary>{{ t('tt.coach.about') }}</summary>
      <div class="stack more">
        <label class="field inline">
          {{ t('tt.setup.level') }}
          <select :value="match.level" :disabled="!editable" @change="setLevel">
            <option v-for="l in LEVELS" :key="l" :value="l">{{ t(`tt.levels.${l}`) }}</option>
          </select>
        </label>
        <small>{{ t('tt.coach.costHelp') }}</small>
        <small v-if="match.stats['0'].lost">{{ t('tt.coach.sure') }}</small>
        <small>{{ t('tt.coach.source') }}</small>
      </div>
    </details>
  </div>
</template>

<style scoped>
.coach {
  display: grid;
  gap: 16px;
  min-width: 0;
}
.who {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px 8px;
  max-width: 460px;
}
.who small {
  grid-column: 1 / -1;
}
.who .btn {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 8px;
  min-width: 0;
  min-height: 44px;
}
.who .btn span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.who .active {
  background: rgba(79, 216, 255, 0.1);
}
.columns {
  display: grid;
  gap: 16px;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 400px), 1fr));
  align-items: start;
}
.group {
  display: grid;
}
.advice {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 8px 12px;
  padding: 16px 0;
  border-top: 1px solid var(--line);
}
.group:not(details) > .advice:first-child {
  border-top: 0;
  padding-top: 0;
}
details > .advice {
  grid-template-columns: minmax(0, 1fr);
}
.no {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: var(--orange);
  color: #04121c;
  font-weight: 700;
}
.whole {
  grid-column: 1 / -1;
}
.how {
  grid-column: -2 / -1;
}
.advice h3 {
  font-size: 18px;
  line-height: 1.3;
}
.cost {
  color: var(--orange);
  font-size: 14px;
  font-weight: 600;
}
.see {
  justify-self: start;
  min-height: 44px;
}
.good {
  border-left: 3px solid var(--accent-2);
  padding-left: 12px;
}
summary {
  cursor: pointer;
  padding: 8px 0;
  color: var(--accent);
  font-size: 14px;
  font-weight: 600;
}
.more {
  padding: 4px 0 8px;
}
.inline {
  display: flex;
  gap: 8px;
  align-items: center;
}
</style>
