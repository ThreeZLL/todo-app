const databaseName = 'question-safety-backups'
const storeName = 'snapshots'

/** Resolve only after the transaction commits, before any source data is replaced. */
export function saveQuestionSafetyBackup(key: string, content: string): Promise<void> {
  return new Promise((resolve, reject) => {
    let failed = false
    const fail = (): void => {
      failed = true
      reject(new Error('无法保存迁移前备份，请检查浏览器存储空间或关闭其他题库页面后重试。原记录未清除。'))
    }
    let request: IDBOpenDBRequest
    try { request = indexedDB.open(databaseName, 1) }
    catch { fail(); return }
    request.onupgradeneeded = () => {
      const db = request.result
      if (!db.objectStoreNames.contains(storeName)) db.createObjectStore(storeName)
    }
    request.onerror = fail
    request.onblocked = fail
    request.onsuccess = () => {
      const db = request.result
      if (failed) { db.close(); return }
      db.onversionchange = () => db.close()
      try {
        const transaction = db.transaction(storeName, 'readwrite')
        transaction.oncomplete = () => { db.close(); resolve() }
        transaction.onabort = () => { db.close(); fail() }
        transaction.objectStore(storeName).put(content, key)
      } catch {
        db.close()
        fail()
      }
    }
  })
}
