import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { cancelPythonFocus, completePythonFocus, createPythonLearningTopic, deletePythonLearningTopic, getPythonFocusDashboard, getPythonFocusStatistics, getPythonLearningTopics, pausePythonFocus, resumePythonFocus, startPythonFocus, updatePythonLearningTopic } from '@/api/pythonFocus'
import type { PythonFocusDashboard, PythonFocusSession, PythonFocusStatistics, PythonLearningTopic } from '@/types/pythonFocus'

export const usePythonFocusStore = defineStore('pythonFocus', () => {
  const dashboard = ref<PythonFocusDashboard | null>(null)
  const statistics = ref<PythonFocusStatistics | null>(null)
  const topics = ref<PythonLearningTopic[]>([])
  const loading = ref(false)
  const saving = ref(false)
  const error = ref('')
  const session = computed<PythonFocusSession | null>(() => dashboard.value?.current_session ?? null)

  async function load(): Promise<void> { loading.value = true; error.value = ''; try { const [dashboardData, topicData] = await Promise.all([getPythonFocusDashboard(), getPythonLearningTopics()]); dashboard.value = dashboardData; topics.value = topicData } catch (errorValue) { error.value = errorValue instanceof Error ? errorValue.message : '閸旂姾娴囨稉鎾存暈閺佺増宓佹径杈Е' } finally { loading.value = false } }
  async function loadStatistics(year: number, month?: number | null): Promise<void> { statistics.value = await getPythonFocusStatistics(year, month) }
  async function run(action: () => Promise<unknown>): Promise<void> {
    saving.value = true
    error.value = ''
    try {
      await action()
      await load()
    } catch (errorValue) {
      error.value = errorValue instanceof Error ? errorValue.message : 'Unable to save the focus session. Please try again.'
    } finally {
      saving.value = false
    }
  }
  async function start(seconds: number, topicId: number): Promise<void> { await run(() => startPythonFocus(seconds, topicId)) }
  async function pause(): Promise<void> { if (session.value) await run(() => pausePythonFocus(session.value!.id)) }
  async function resume(): Promise<void> { if (session.value) await run(() => resumePythonFocus(session.value!.id)) }
  async function complete(reflection: string, early: boolean): Promise<void> { if (session.value) await run(() => completePythonFocus(session.value!.id, reflection, early)) }
  async function cancel(): Promise<void> { if (session.value) await run(() => cancelPythonFocus(session.value!.id)) }
  async function addTopic(name: string): Promise<void> { await run(() => createPythonLearningTopic(name)) }
  async function editTopic(id: number, name: string): Promise<void> { await run(() => updatePythonLearningTopic(id, name)) }
  async function removeTopic(id: number): Promise<void> { await run(() => deletePythonLearningTopic(id)) }
  return { dashboard, statistics, topics, loading, saving, error, session, load, loadStatistics, start, pause, resume, complete, cancel, addTopic, editTopic, removeTopic }
})