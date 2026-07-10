import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import {
  completePythonLearningLevel,
  getPythonLearningRoadmap,
  submitPythonLearningAttempt,
} from '@/api/pythonLearning'
import type {
  LearningAttemptPayload,
  LearningChapter,
  LearningLevel,
  LearningProgress,
} from '@/types/pythonLearning'

export const usePythonLearningStore = defineStore('pythonLearning', () => {
  const chapters = ref<LearningChapter[]>([])
  const progress = ref<LearningProgress | null>(null)
  const loading = ref(false)
  const submitting = ref(false)
  const error = ref('')

  const levels = computed<LearningLevel[]>(() => chapters.value.flatMap((chapter) => chapter.levels))
  const totalLevels = computed(() => levels.value.length)
  const completedCount = computed(() => progress.value?.completed_count ?? 0)
  const completionRate = computed(() => {
    if (totalLevels.value === 0) return 0
    return Math.round((completedCount.value / totalLevels.value) * 100)
  })
  const currentLevel = computed(() => {
    const currentId = progress.value?.current_level_id
    return levels.value.find((level) => level.id === currentId)
      ?? levels.value.find((level) => level.status === 'current')
      ?? levels.value[0]
  })

  async function loadRoadmap(): Promise<void> {
    loading.value = true
    error.value = ''
    try {
      const roadmap = await getPythonLearningRoadmap()
      chapters.value = roadmap.chapters
      progress.value = roadmap.progress
    } catch (e) {
      error.value = e instanceof Error ? e.message : '加载 Python 学习路线失败'
    } finally {
      loading.value = false
    }
  }

  async function submitAttempt(payload: LearningAttemptPayload): Promise<void> {
    submitting.value = true
    error.value = ''
    try {
      await submitPythonLearningAttempt(payload)
      if (payload.is_correct) {
        const result = await completePythonLearningLevel(payload.level_id)
        progress.value = result.progress
        await loadRoadmap()
      }
    } catch (e) {
      throw e
    } finally {
      submitting.value = false
    }
  }

  return {
    chapters,
    progress,
    loading,
    submitting,
    error,
    levels,
    totalLevels,
    completedCount,
    completionRate,
    currentLevel,
    loadRoadmap,
    submitAttempt,
  }
})


