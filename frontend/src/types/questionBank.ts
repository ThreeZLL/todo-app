export type AnswerKey = 'A' | 'B' | 'C' | 'D'

export interface QuestionBank {
  id: string
  name: string
  questions: PracticeQuestion[]
}

export interface SavedQuestionBank {
  id: string
  name: string
  source: string
}

export interface PracticeQuestion {
  diagram?: string
  sourceBankId?: string
  sourceBankName?: string
  sourceQuestionId?: number
  id: number
  title: string
  options: { key: string; text: string }[]
  answer: string
  explanation: string
}

export interface WrongQuestion {
  important?: boolean
  correctCount: number
  wrongCount: number
  key: string
  bankId: string
  bankName: string
  question: PracticeQuestion
  lastAnswer: AnswerKey | null
}

export interface PracticeProgress {
  resolvedIds: number[]
  version: 1
  questionId: number
  answers: Record<number, AnswerKey>
}
