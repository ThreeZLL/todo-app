# Question Bank Data Protection

Phase 1 adds the Data Protection view to the question-bank toolbar.

- Storage is browser-local and account-scoped. It is not cloud synchronization.
- Before deleting a custom bank or removing retained mistakes, the application snapshots the account's learning records. A failed backup blocks removal.
- The latest five automatic snapshots are retained. Older snapshots are rotated only after a successful storage write. Browser storage limits can block operations; export data before clearing browser storage.
- A snapshot restores the entire learning state at that moment, not an individual deleted item. The confirmation explains replacement and a new pre-restore snapshot allows reversal.
- JSON exports include current built-in and custom questions, saved edits, ordinary/wrong/important/mixed practice snapshots, mistake entries, important flags, cumulative counters and answer receipts, local issue records, and the saved import prompt. Authentication data and other accounts are excluded.
- Imports validate format/version, allowlisted storage names, question structure, progress and counters before writing. The 20 MB file limit is not a guarantee that the browser has enough storage.
- Merge is the default import operation. Custom banks and mistakes are merged by stable identity. Conflicting existing question content, prompts, and ordinary practice progress are kept. Cumulative correct/incorrect counts use maxima, never addition. Important flags are combined. Repeated imports do not double counts. Independent offline histories cannot be summed reliably without attempt IDs.
- Import and restore save a pre-change snapshot and roll back synchronous write failures. On success the page reloads to refresh all stores. Other tabs should be closed before restore/import. Cross-tab locking and crash-safe multi-key transactions are not provided by localStorage.
- Existing unbacked deletions cannot be recovered by this feature. Malformed records are rejected without overwriting original storage.

Verification:

```powershell
cd frontend
node --test tests/question-backup.test.mjs tests/question-bank.test.mjs tests/question-editing.test.mjs
npm run build
```

The isolated browser regression in `tmp/question-backup-check.cjs` covers export, deletion snapshots, restore, mistake removal, duplicate merge imports, cumulative counts, and mobile overflow.

## Practice Sessions, Settings, Statistics and Maintenance

- Existing ordinary progress keys remain compatible. Extended version-1 progress adds frozen questions, source identities, session UUID, retry round, original return position, start/update timestamps and retry question IDs. Existing answers are migrated without incrementing counters.
- Ordinary practice is saved per source bank. Wrong and important practice use independent `wrong-book` and `important-book` keys. Cross-paper settings use `mixed-practice`. Re-entering ordinary practice restores its session; the wrong-book list offers separate continue buttons. New rounds replace only the corresponding session after confirmation and a backup.
- Every answer and navigation saves progress. Invalid saved sessions block further saves rather than overwriting corrupt records. Stale-tab writes are refused. Random order is generated at round creation and stored, not regenerated on resume.
- Recorded attempt IDs include session UUID, retry round and displayed question ID. The cumulative store retains the original submitted answer per receipt. If progress storage fails after cumulative storage succeeds, retrying the same answer slot does not count twice or change the recorded answer. Multi-key localStorage writes are still not fully transactional across tabs.
- All practice modes use original source bank/question identities for lifetime counts, recovery and issue reports. Legacy saved answers from shuffled/subset rounds are mapped back through the snapshot before filtering or recovery.
- Settings allow multi-paper selection, original/random/error-count order, and all/unanswered/retained-wrong/important filters. Unanswered excludes known past answers, including legacy progress. The selected set is frozen on start. Wrong-book selected practice continues to sort by descending cumulative errors unless settings explicitly choose another order.
- Statistics distinguish current-round score (evaluated against the frozen answer key) from distinct historical question coverage and retained wrong/important counts. Missing old timestamps are shown as unavailable, not fabricated. Editing an answer does not rewrite old scores; starting another round uses the currently supplied bank version.
- Global search covers question IDs, titles, options and explanations, with bank/important filters and 30-result pagination. The manager has an additional local search and retains existing edit/add/undo/restore validation.
- Issue reports are explicitly local notes, not server submissions. Types cover answer, explanation, and question/option issues; reports support search, pending/all filtering, resolve/reopen and direct navigation to the original editable question. Missing sources require restoring a backup.

End-to-end browser verification: `tmp/question-complete-check.cjs`. No backend schema or production deployment changes are included. The app remains browser-local, with storage availability and account/origin boundaries applying to all features.
