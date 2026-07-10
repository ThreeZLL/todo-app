export type QuestionType = 'choice' | 'output' | 'fill_blank' | 'order' | 'debug' | 'function'
export type LevelStatus = 'locked' | 'available' | 'completed' | 'current'

export interface LearningExample {
  title: string
  code: string
  explanation: string
}

export interface LearningQuestion {
  type: QuestionType
  prompt: string
  code: string | null
  options: string[]
  answer: string | string[]
  explanation: string
  test_cases: string[]
}

export interface LearningLevel {
  id: string
  chapter_id: string
  title: string
  summary: string
  objectives: string[]
  tutorial: string
  examples: LearningExample[]
  pitfalls: string[]
  xp: number
  order: number
  status: LevelStatus
  question: LearningQuestion
}

export interface LearningChapter {
  id: string
  title: string
  week: number
  description: string
  levels: LearningLevel[]
}

export interface LearningProgress {
  current_level_id: string
  completed_level_ids: string[]
  completed_count: number
  total_xp: number
  streak_days: number
  last_completed_at: string | null
}

export interface LearningRoadmap {
  chapters: LearningChapter[]
  progress: LearningProgress
}

export interface LearningAttemptPayload {
  level_id: string
  submitted_answer: string
  is_correct: boolean
  score: number
  duration_seconds: number
}

export interface LearningAttemptResponse {
  id: number
  level_id: string
  is_correct: boolean
  score: number
  duration_seconds: number
  created_at: string
}

export interface CompleteLevelResponse {
  progress: LearningProgress
  next_level_id: string | null
}


