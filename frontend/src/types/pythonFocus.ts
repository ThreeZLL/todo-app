export type PythonFocusSessionStatus = 'active' | 'paused' | 'completed' | 'cancelled'
export interface PythonFocusSettings { started_on: string; reminder_time: string; notifications_enabled: boolean }
export interface PythonLearningTopic { id: number; name: string; created_at: string; updated_at: string | null }
export interface PythonFocusSession { id: number; study_date: string; planned_seconds: number; accumulated_seconds: number; status: PythonFocusSessionStatus; active_started_at: string | null; topic: string | null; reflection: string | null; completed_at: string | null }
export interface PythonFocusDaySummary { date: string; studied_seconds: number; target_seconds: number; opening_debt_seconds: number; debt_seconds: number; extra_seconds: number }
export interface PythonFocusMonthSummary { month: number; studied_seconds: number; session_count: number }
export interface PythonFocusTopicSummary { topic: string; studied_seconds: number; session_count: number }
export interface PythonFocusStatistics { year: number; selected_month: number | null; yearly_studied_seconds: number; monthly: PythonFocusMonthSummary[]; daily: PythonFocusDaySummary[]; topic_breakdown: PythonFocusTopicSummary[] }
export interface PythonFocusDashboard { settings: PythonFocusSettings; today: PythonFocusDaySummary; historical_debt_seconds: number; total_studied_seconds: number; no_debt_streak_days: number; recent_days: PythonFocusDaySummary[]; current_session: PythonFocusSession | null }