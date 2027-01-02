<script setup lang="ts">
// What was said of an analysed match, said again from the top of its page: the players, the format, the score at the
// start. Only what was changed is sent, and the analysis is not run again.
import { nextTick, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Settings } from '../lib/api'
import { toForm, toSaidAgain } from '../lib/form'
import MatchFields from './MatchFields.vue'

const props = defineProps<{ settings: Settings; busy: boolean }>()
const emit = defineEmits<{ correct: [changes: Partial<Settings>]; close: [] }>()
const { t } = useI18n()
/** the match as it was when the form was opened: a correction made meanwhile is not undone */
const before = props.settings
const form = ref(toForm(before))
const el = ref<HTMLFormElement | null>(null)
nextTick(() => el.value?.querySelector('input')?.focus())

function save() {
  const changes = toSaidAgain(form.value, before)
  if (Object.keys(changes).length) emit('correct', changes)
  emit('close')
}
</script>

<template>
  <form ref="el" class="panel" @submit.prevent="save" @keydown.esc="emit('close')">
    <div class="two">
      <MatchFields v-model="form" />
    </div>
    <div class="row">
      <button type="submit" class="btn primary" :disabled="busy">{{ t('tt.job.save') }}</button>
      <button type="button" class="btn ghost" @click="emit('close')">{{ t('tt.job.cancel') }}</button>
      <small>{{ t('tt.job.editHelp') }}</small>
    </div>
  </form>
</template>
