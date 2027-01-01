<script setup lang="ts">
// Which points to watch, seen from one of the two players: each choice says how many points it leaves, is applied as
// soon as it is touched, and adds up with the others.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { MatchPoint } from '../lib/api'
import { ANY, asksNothing, CHOICES, fits, isOn, touched, type Choice, type Wanted } from '../lib/pick'

const props = defineProps<{ points: MatchPoint[]; names: [string, string] }>()
const wanted = defineModel<Wanted>({ required: true })
const me = defineModel<number>('me', { required: true })
const { t } = useI18n()

const count = (w: Wanted) => props.points.filter((p) => fits(p, w, me.value)).length
const choices = computed(() =>
  (Object.keys(CHOICES) as Choice[]).map((id) => {
    const on = isOn(wanted.value, id)
    return { id, on, n: count(on ? wanted.value : touched(wanted.value, id)) }
  }),
)
</script>

<template>
  <div class="picker" role="group" :aria-label="t('tt.pick.title')">
    <button type="button" class="btn sm ghost" :title="t('tt.pick.turn')" @click="me = 1 - me">
      {{ t('tt.pick.iAm') }} <i class="key" :class="`s${me}`"></i> {{ names[me] }} <span aria-hidden="true">⇄</span>
    </button>
    <button
      type="button"
      class="btn sm"
      :class="{ active: asksNothing(wanted) }"
      :aria-pressed="asksNothing(wanted)"
      @click="wanted = { ...ANY }"
    >
      {{ t('tt.pick.all') }} <small>{{ points.length }}</small>
    </button>
    <button
      v-for="{ id, on, n } in choices"
      :key="id"
      type="button"
      class="btn sm"
      :class="{ active: on }"
      :aria-pressed="on"
      :disabled="!on && !n"
      @click="wanted = touched(wanted, id)"
    >
      {{ t(`tt.pick.choices.${id}`) }} <small>{{ n }}</small>
    </button>
  </div>
</template>

<style scoped>
.picker {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.picker .btn {
  min-height: 36px;
  white-space: nowrap;
}
</style>
