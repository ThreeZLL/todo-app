import http from '@/api/http'
import type {
  CompleteLevelResponse,
  LearningAttemptPayload,
  LearningAttemptResponse,
  LearningRoadmap,
} from '@/types/pythonLearning'

export async function getPythonLearningRoadmap(): Promise<LearningRoadmap> {
  const response = await http.get<LearningRoadmap>('/python-learning/roadmap')
  return response.data
}

export async function submitPythonLearningAttempt(
  payload: LearningAttemptPayload,
): Promise<LearningAttemptResponse> {
  const response = await http.post<LearningAttemptResponse>('/python-learning/attempts', payload)
  return response.data
}

export async function completePythonLearningLevel(levelId: string): Promise<CompleteLevelResponse> {
  const response = await http.post<CompleteLevelResponse>(`/python-learning/levels/${levelId}/complete`)
  return response.data
}
