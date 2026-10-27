import assert from 'node:assert/strict'
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const root = new URL('../', import.meta.url)
const bankNumber = Number(process.argv[2])
assert.ok(Number.isInteger(bankNumber) && bankNumber >= 1 && bankNumber <= 10, 'Specify bank number 1-10')
const publishedPath = new URL(`frontend/src/data/cdga-questions${bankNumber === 1 ? '' : `-${bankNumber}`}.json`, root)
const notesPath = new URL(`data/question-explanations-${bankNumber}.json`, root)
const draftPath = new URL(`data/question-bank-${bankNumber}-draft.json`, root)
const questions = JSON.parse(readFileSync(publishedPath, 'utf8'))
const notes = JSON.parse(readFileSync(notesPath, 'utf8'))
assert.equal(notes.length, questions.length, 'Every question needs reviewed notes')
const draft = existsSync(draftPath) ? JSON.parse(readFileSync(draftPath, 'utf8')) : null
if (draft) assert.equal(draft.questions.length, questions.length)

for (const [index, question] of questions.entries()) {
  assert.equal(question.id, index + 1)
  const row = notes[index]
  assert.ok(row.length >= 6 && row.length <= 7 && row.every(value => typeof value === 'string' && value.trim()))
  const answer = question.options.find(option => option.key === question.answer)
  assert.ok(answer)
  const previousReference = question.explanation.match(/(?:原题参考：)?(P\d+[^\n]*)/i)?.[1]
  question.explanation = [
    `正确答案（题库）：${answer.key}. ${answer.text}`,
    `原因：${row[0]}`,
    ...question.options.map((option, i) => `${option.key} ${option.text}：${row[i + 1]}`),
    `记忆要点：${row[5]}`,
    ...(row[6] ? [`注意：${row[6]}`] : []),
    ...(previousReference ? [`原题参考：${previousReference}`] : []),
  ].join('\n')
  if (draft) {
    const source = draft.questions[index]
    for (const field of ['id', 'title', 'options', 'answer']) assert.deepEqual(source[field], question[field])
    source.explanation = question.explanation
  }
}

writeFileSync(publishedPath, JSON.stringify(questions, null, 2) + '\n')
if (draft) writeFileSync(draftPath, JSON.stringify(draft, null, 2) + '\n')
console.log(`Updated ${questions.length} explanations in ${fileURLToPath(publishedPath)}`)
