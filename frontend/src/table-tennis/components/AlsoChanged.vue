<script setup lang="ts">
// Said after a correction: the other points it changed, each to watch again or to have as it was.
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { clock, type MatchPoint } from '../lib/api'
import type { Change } from '../lib/changes'

const props = defineProps<{ changes: Change[]; names: string[]; editable: boolean }>()
const emit = defineEmits<{ watch: [point: MatchPoint]; back: [change: Change]; close: [] }>()
const { t } = useI18n()

const others = computed(() => props.changes.filter((c) => c.kind !== 'missed').length)

/** the point corrected may be far down the page: what it changed comes into sight */
const box = ref<HTMLElement | null>(null)
const show = () => box.value?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
onMounted(show)
watch(() => props.changes, show, { flush: 'post' })
</script>

<template>
  <div ref="box" class="also" role="status">
    <div class="head">
      <div class="stack tight">
        <b>{{ t('tt.also.title', { n: others }, others) }}</b>
        <small>{{ t('tt.also.why') }}</small>
      </div>
      <button type="button" class="btn sm" @click="emit('close')">{{ t('tt.also.ok') }}</button>
    </div>
    <ul>
      <li v-for="c in changes" :key="c.kind + c.point.t0">
        <span class="time">{{ clock(c.point.t0) }}</span>
        <span v-if="c.kind === 'winner'" class="what">
          <s>{{ names[1 - c.point.winner] }}</s> → <i class="key" :class="`s${c.point.winner}`"></i
          ><b>{{ names[c.point.winner] }}</b>
        </span>
        <span v-else-if="c.kind === 'missed'" class="what">
          {{ t('tt.also.missed', { n: c.point.missed_before }, c.point.missed_before) }}
        </span>
        <span v-else class="what">{{ t(`tt.also.${c.kind}`, { name: names[c.point.winner] }) }}</span>
        <span class="do">
          <button type="button" class="btn sm" @click="emit('watch', c.point)">{{ t('tt.also.watch') }}</button>
          <button v-if="c.back" type="button" class="btn sm ghost" :disabled="!editable" @click="emit('back', c)">
            {{ t('tt.also.back') }}
          </button>
        </span>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.also {
  display: grid;
  gap: 8px;
  padding: 10px 12px;
  border: 1px solid var(--orange);
  border-radius: var(--radius);
  scroll-margin: 90px 0 20px;
}
.head {
  display: flex;
  gap: 12px;
  justify-content: space-between;
  align-items: flex-start;
}
ul {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 6px;
  max-height: 40vh;
  overflow: auto;
}
li {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  align-items: center;
}
.time {
  font-variant-numeric: tabular-nums;
  color: var(--muted);
}
.what {
  flex: 1 1 160px;
}
i.key {
  margin: 0 6px 0 4px;
}
s {
  color: var(--muted);
}
.do {
  display: flex;
  gap: 6px;
}
</style>
