content = r"""(function () {
  'use strict';

  const API = '/todos';
  const WEEK_DAYS = ['', '\u5468\u4e00', '\u5468\u4e8c', '\u5468\u4e09', '\u5468\u56db', '\u5468\u4e94', '\u5468\u516d', '\u5468\u65e5'];

  const taskInput = document.getElementById('taskInput');
  const addBtn = document.getElementById('addBtn');
  const taskList = document.getElementById('taskList');
  const emptyState = document.getElementById('emptyState');
  const pendingCountEl = document.getElementById('pendingCount');
  const completedCountEl = document.getElementById('completedCount');
  const toggleHiddenBtn = document.getElementById('toggleHidden');
  const filterTabs = document.querySelectorAll('.filter-tab');

  let tasks = [];
  let currentFilter = 'all';
  let hideCompleted = false;

  async function loadTasks() {
    try {
      const res = await fetch(API);
      tasks = await res.json();
    } catch (_e) { tasks = []; }
    renderTasks();
  }

  function updateStats() {
    pendingCountEl.textContent = tasks.filter(t => !t.completed).length;
    completedCountEl.textContent = tasks.filter(t => t.completed).length;
  }

  function updateEmptyState() {
    const visible = getFilteredTasks();
    taskList.style.display = visible.length === 0 ? 'none' : 'flex';
    emptyState.classList.toggle('visible', visible.length === 0);
  }

  function getFilteredTasks() {
    if (currentFilter === 'all') {
      return tasks.filter(t => t.status === 'pending' && !t.completed);
    } else if (currentFilter === 'active') {
      return tasks.filter(t => t.status === 'active' && !t.completed);
    } else {
      return hideCompleted ? [] : tasks.filter(t => t.completed);
    }
  }

  function makePencilIcon() {
    return '<svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>';
  }

  function makeCheckIcon() {
    return '<svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>';
  }

  function makePlusIcon() {
    return '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>';
  }

  function buildWeekSelect(task) {
    const sel = document.createElement('select');
    sel.className = 'week-select';
    const def = document.createElement('option');
    def.value = ''; def.textContent = '\u5206\u914d\u5230...';
    sel.appendChild(def);
    for (let d = 1; d <= 7; d++) {
      const opt = document.createElement('option');
      opt.value = d; opt.textContent = WEEK_DAYS[d];
      if (task.week_day === d) opt.selected = true;
      sel.appendChild(opt);
    }
    sel.addEventListener('change', () => {
      assignWeekDay(task.id, sel.value === '' ? null : parseInt(sel.value));
    });
    return sel;
  }

  function renderTasks() {
    taskList.innerHTML = '';
    const filtered = getFilteredTasks();
    filtered.forEach((task, index) => {
      const li = document.createElement('li');
      li.className = 'task-item' + (task.completed ? ' completed' : '');
      li.dataset.id = task.id;

      if (currentFilter !== 'all') {
        const cb = document.createElement('input');
        cb.type = 'checkbox'; cb.className = 'task-checkbox'; cb.checked = task.completed;
        cb.addEventListener('change', () => toggleTask(task.id, !task.completed));
        li.appendChild(cb);
      }

      const body = document.createElement('div');
      body.className = 'task-body';

      const titleRow = document.createElement('div');
      titleRow.className = 'task-title-row';

      if (currentFilter === 'all') {
        const num = document.createElement('span');
        num.className = 'task-number';
        num.textContent = (index + 1) + '.';
        titleRow.appendChild(num);
      }

      const span = document.createElement('span');
      span.className = 'task-text'; span.textContent = task.text;
      titleRow.appendChild(span);

      const editTextBtn = document.createElement('button');
      editTextBtn.className = 'edit-btn inline'; editTextBtn.type = 'button';
      editTextBtn.innerHTML = makePencilIcon();
      editTextBtn.addEventListener('click', () => startEditText(task.id, span, editTextBtn));
      titleRow.appendChild(editTextBtn);

      if (currentFilter === 'active') {
        titleRow.appendChild(buildWeekSelect(task));
      }

      body.appendChild(titleRow);

      if (currentFilter === 'active' && task.started_at) {
        const el = document.createElement('span');
        el.className = 'task-started-at';
        el.textContent = '\u5f00\u59cb\u6267\u884c\u4e8e ' + task.started_at;
        body.appendChild(el);
      }

      if (task.completed && task.completed_at) {
        const el = document.createElement('span');
        el.className = 'task-completed-at';
        el.textContent = '\u5b8c\u6210\u4e8e ' + task.completed_at;
        body.appendChild(el);
      }

      if (currentFilter === 'active') {
        if (task.progress_logs && task.progress_logs.length > 0) {
          const logList = document.createElement('div');
          logList.className = 'progress-log-list';
          task.progress_logs.forEach(log => {
            const item = document.createElement('div');
            item.className = 'progress-log-item';
            const content = document.createElement('span');
            content.className = 'progress-log-content';
            content.textContent = log.content;
            const time = document.createElement('span');
            time.className = 'progress-log-time';
            time.textContent = log.created_at;
            item.appendChild(content);
            item.appendChild(time);
            logList.appendChild(item);
          });
          body.appendChild(logList);
        }

        const addRow = document.createElement('div');
        addRow.className = 'progress-add-row';
        const plusBtn = document.createElement('button');
        plusBtn.className = 'progress-plus-btn';
        plusBtn.type = 'button';
        plusBtn.innerHTML = makePlusIcon();
        plusBtn.addEventListener('click', () => startAddProgress(task.id, addRow, plusBtn));
        addRow.appendChild(plusBtn);
        body.appendChild(addRow);
      }

      if (currentFilter === 'completed') {
        if (task.week_day) {
          const tag = document.createElement('span');
          tag.className = 'week-tag'; tag.textContent = WEEK_DAYS[task.week_day];
          body.appendChild(tag);
        }
        if (task.started_at) {
          const el = document.createElement('span');
          el.className = 'task-started-at';
          el.textContent = '\u5f00\u59cb\u6267\u884c\u4e8e ' + task.started_at;
          body.appendChild(el);
        }
        if (task.progress_logs && task.progress_logs.length > 0) {
          const logList = document.createElement('div');
          logList.className = 'progress-log-list';
          task.progress_logs.forEach(log => {
            const item = document.createElement('div');
            item.className = 'progress-log-item';
            const content = document.createElement('span');
            content.className = 'progress-log-content';
            content.textContent = log.content;
            const time = document.createElement('span');
            time.className = 'progress-log-time';
            time.textContent = log.created_at;
            item.appendChild(content);
            item.appendChild(time);
            logList.appendChild(item);
          });
          body.appendChild(logList);
        }
      }

      li.appendChild(body);

      if (currentFilter === 'all') {
        const startBtn = document.createElement('button');
        startBtn.className = 'start-btn'; startBtn.type = 'button';
        startBtn.textContent = '\u5f00\u59cb\u6267\u884c';
        startBtn.addEventListener('click', () => activateTask(task.id));
        li.appendChild(startBtn);

        const delBtn = document.createElement('button');
        delBtn.className = 'delete-btn'; delBtn.type = 'button';
        delBtn.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"></path></svg>';
        delBtn.addEventListener('click', () => deleteTask(task.id));
        li.appendChild(delBtn);
      }

      taskList.appendChild(li);
    });
    updateStats();
    updateEmptyState();
  }

  async function activateTask(id) {
    await fetch(API + '/' + id, { method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ status: 'active' }) });
    const t = tasks.find(t => t.id === id);
    if (t) {
      t.status = 'active';
      const n = new Date();
      t.started_at = n.getFullYear() + '-' + String(n.getMonth()+1).padStart(2,'0') + '-' + String(n.getDate()).padStart(2,'0') + ' ' + String(n.getHours()).padStart(2,'0') + ':' + String(n.getMinutes()).padStart(2,'0') + ':' + String(n.getSeconds()).padStart(2,'0');
    }
    renderTasks();
  }

  async function addTask() {
    const text = taskInput.value.trim(); if (!text) { taskInput.focus(); return; }
    const res = await fetch(API, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ text }) });
    tasks.push(await res.json());
    taskInput.value = ''; taskInput.focus(); renderTasks();
  }

  async function toggleTask(id, completed) {
    await fetch(API + '/' + id, { method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ completed }) });
    const t = tasks.find(t => t.id === id);
    if (t) {
      t.completed = completed;
      if (completed) {
        const n = new Date();
        t.completed_at = n.getFullYear() + '-' + String(n.getMonth()+1).padStart(2,'0') + '-' + String(n.getDate()).padStart(2,'0') + ' ' + String(n.getHours()).padStart(2,'0') + ':' + String(n.getMinutes()).padStart(2,'0') + ':' + String(n.getSeconds()).padStart(2,'0');
      } else { t.completed_at = null; }
    }
    renderTasks();
  }

  async function assignWeekDay(id, weekDay) {
    await fetch(API + '/' + id, { method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ week_day: weekDay }) });
    const t = tasks.find(t => t.id === id); if (t) t.week_day = weekDay;
  }

  async function deleteTask(id) {
    await fetch(API + '/' + id, { method: 'DELETE' });
    tasks = tasks.filter(t => t.id !== id); renderTasks();
  }

  function startEditText(id, spanEl, btn) {
    const task = tasks.find(t => t.id === id); if (!task) return;
    const input = document.createElement('input');
    input.type = 'text'; input.className = 'task-edit-input'; input.value = task.text;
    spanEl.replaceWith(input); input.focus(); input.select();
    btn.innerHTML = makeCheckIcon(); btn.classList.add('confirm');
    let done = false;
    const save = async () => {
      if (done) return; done = true;
      const v = input.value.trim();
      if (v && v !== task.text) {
        await fetch(API + '/' + id, { method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ text: v }) });
        task.text = v;
      }
      renderTasks();
    };
    btn.onclick = save;
    input.addEventListener('keydown', e => { if (e.key === 'Enter') save(); if (e.key === 'Escape') { done = true; renderTasks(); } });
    input.addEventListener('blur', () => setTimeout(save, 150));
  }

  function startAddProgress(id, addRow, plusBtn) {
    const task = tasks.find(t => t.id === id); if (!task) return;
    plusBtn.style.display = 'none';
    const ta = document.createElement('textarea');
    ta.className = 'progress-textarea'; ta.value = '';
    ta.placeholder = '\u8bf7\u8f93\u5165\u5f53\u524d\u9636\u6bb5\u5b8c\u6210\u60c5\u51b5\uff08Ctrl+Enter \u4fdd\u5b58\uff09...';
    ta.rows = 2;
    addRow.insertBefore(ta, plusBtn);
    ta.focus();

    let done = false;
    const save = async () => {
      if (done) return; done = true;
      const v = ta.value.trim();
      if (!v) { renderTasks(); return; }
      try {
        const res = await fetch(API + '/' + id + '/progress', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ content: v })
        });
        const log = await res.json();
        if (!task.progress_logs) task.progress_logs = [];
        task.progress_logs.push(log);
      } catch (_e) {
        alert('\u4fdd\u5b58\u5931\u8d25');
      }
      renderTasks();
    };
    ta.addEventListener('keydown', e => { if (e.key === 'Enter' && e.ctrlKey) save(); if (e.key === 'Escape') { done = true; renderTasks(); } });
    ta.addEventListener('blur', () => setTimeout(save, 200));
  }

  function toggleHidden() {
    hideCompleted = !hideCompleted;
    toggleHiddenBtn.textContent = hideCompleted ? '\u663e\u793a\u5df2\u5b8c\u6210' : '\u9690\u85cf\u5df2\u5b8c\u6210';
    renderTasks();
  }

  function setFilter(f) {
    currentFilter = f;
    filterTabs.forEach(tab => tab.classList.toggle('active', tab.dataset.filter === f));
    renderTasks();
  }

  addBtn.addEventListener('click', addTask);
  taskInput.addEventListener('keydown', e => { if (e.key === 'Enter') addTask(); });
  toggleHiddenBtn.addEventListener('click', toggleHidden);
  filterTabs.forEach(tab => tab.addEventListener('click', () => setFilter(tab.dataset.filter)));

  loadTasks();
  taskInput.focus();
})();
"""
with open('D:/todo-app/script.js', 'w', encoding='utf-8') as f:
    f.write(content)
print('OK', len(content))
