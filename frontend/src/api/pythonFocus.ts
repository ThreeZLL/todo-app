import http from '@/api/http'
import type { PythonFocusDashboard, PythonFocusSession, PythonFocusSettings, PythonFocusStatistics, PythonLearningTopic } from '@/types/pythonFocus'

export const getPythonFocusDashboard = async (): Promise<PythonFocusDashboard> => (await http.get('/python-focus/dashboard')).data
export const getPythonFocusStatistics = async (year: number, month?: number | null): Promise<PythonFocusStatistics> => (await http.get(`/python-focus/statistics?year=${year}${month ? `&month=${month}` : ''}`)).data
export const getPythonLearningTopics = async (): Promise<PythonLearningTopic[]> => (await http.get('/python-focus/topics')).data
export const createPythonLearningTopic = async (name: string): Promise<PythonLearningTopic> => (await http.post('/python-focus/topics', { name })).data
export const updatePythonLearningTopic = async (id: number, name: string): Promise<PythonLearningTopic> => (await http.put(`/python-focus/topics/${id}`, { name })).data
export const deletePythonLearningTopic = async (id: number): Promise<void> => { await http.delete(`/python-focus/topics/${id}`) }
export const startPythonFocus = async (plannedSeconds: number, topicId: number): Promise<PythonFocusSession> => (await http.post('/python-focus/sessions', { planned_seconds: plannedSeconds, topic_id: topicId })).data
export const pausePythonFocus = async (id: number): Promise<PythonFocusSession> => (await http.post(`/python-focus/sessions/${id}/pause`)).data
export const resumePythonFocus = async (id: number): Promise<PythonFocusSession> => (await http.post(`/python-focus/sessions/${id}/resume`)).data
export const completePythonFocus = async (id: number, reflection: string, allowEarlyCompletion: boolean): Promise<PythonFocusSession> => (await http.post(`/python-focus/sessions/${id}/complete`, { reflection, allow_early_completion: allowEarlyCompletion })).data
export const cancelPythonFocus = async (id: number): Promise<PythonFocusSession> => (await http.post(`/python-focus/sessions/${id}/cancel`)).data
export const updatePythonFocusSettings = async (settings: Pick<PythonFocusSettings, 'reminder_time' | 'notifications_enabled'>): Promise<PythonFocusSettings> => (await http.patch('/python-focus/settings', settings)).data