/** Existing synchronous interactions write a cache; the database coordinator journals every mutation. */
export const learningKey = /^(question-bank-library:v1|wrong-question-bank:v1|question-bank-edits:v1|question-import-prompt:v1|question-issues:v1|question-bank:(cdga(?:-\d+)?|custom-[a-zA-Z0-9-]+|wrong-book|important-book|mixed-practice):v1):user:(\d+)$/
let beforeWrite: ((key: string) => void) | undefined
let afterWrite: (() => void) | undefined
export function configureQuestionStorage(before?: (key: string) => void, after?: () => void): void {
  beforeWrite = before; afterWrite = after
}
function write(key: string, value: string | null): void {
  const managed = learningKey.test(key)
  if (managed) beforeWrite?.(key)
  const previous = globalThis.localStorage.getItem(key)
  try {
    if (value === null) globalThis.localStorage.removeItem(key)
    else globalThis.localStorage.setItem(key, value)
    if (managed) afterWrite?.()
  } catch (error) {
    if (previous === null) globalThis.localStorage.removeItem(key)
    else globalThis.localStorage.setItem(key, previous)
    throw error
  }
}
export const questionStorage = {
  get length(): number { return globalThis.localStorage.length },
  key(index: number): string | null { return globalThis.localStorage.key(index) },
  getItem(key: string): string | null { return globalThis.localStorage.getItem(key) },
  setItem(key: string, value: string): void { write(key, value) },
  removeItem(key: string): void { write(key, null) },
}
