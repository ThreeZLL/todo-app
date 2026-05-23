(function () {
  'use strict';

  const API = '/api/v1/todos';
  const WEEK_DAYS = ['', '周一', '周二', '周三', '周四', '周五', '周六', '周日'];
  const PAGE_SIZE = 6;

  const taskInput = document.getElementById('taskInput');
  const addBtn = document.getElementById('addBtn');
  const taskList = document.getElementById('taskList');
  const emptyState = document.getElementById('emptyState');
  const pendingCountEl = document.getElementById('pendingCount');
  const activeCountEl = document.getElementById('activeCount');
  const completedCountEl = document.getElementById('completedCount');
  const paginationEl = document.getElementById('pagination');
  const filterTabs = document.querySelectorAll('.filter-tab');
  const weekFilterBar = document.getElementById('weekFilterBar');
  const weekFilterBtns = document.querySelectorAll('.week-filter-btn');
  const weeklyPanel = document.getElementById('weeklyPanel');
  const weeklyRange = document.getElementById('weeklyRange');
  const weeklyContent = document.getElementById('weeklyContent');
  const summaryBtn = document.getElementById('summaryBtn');
  const summaryArea = document.getElementById('summaryArea');
  const summaryText = document.getElementById('summaryText');
  const copySummaryBtn = document.getElementById('copySummaryBtn');

  let tasks = [];
  let currentFilter = 'all';
  let currentPage = 1;
  let currentWeek = 0;
  let weeklyData = null;

  // ===== 数据加载 =====
  async function loadTasks() {
    try {
      const res = await fetch(API);
      tasks = await res.json();
    } catch (_e) { tasks = []; }
    renderTasks();
  }

  // ===== 统计 =====
  function updateStats() {
    pendingCountEl.textContent = tasks.filter(t => t.status === 'pending' && !t.completed).length;
    activeCountEl.textContent = tasks.filter(t => t.status === 'active' && !t.completed).length;
    completedCountEl.textContent = tasks.filter(t => t.completed).length;
  }

  // ===== 筛选 =====
  function getFilteredTasks() {
    let list;
    if (currentFilter === 'all') {
      list = tasks.filter(t => t.status === 'pending' && !t.completed);
    } else if (currentFilter === 'active') {
      list = tasks.filter(t => t.status === 'active' && !t.completed);
      if (currentWeek === 0) {
        // 未分配：只显示没有分配周几的任务，按开始执行时间降序
        list = list.filter(t => !t.week_day);
        list.sort((a, b) => {
          const ta = a.started_at ? new Date(a.started_at.replace(' ', 'T')) : 0;
          const tb = b.started_at ? new Date(b.started_at.replace(' ', 'T')) : 0;
          return tb - ta;
        });
      } else {
        list = list.filter(t => t.week_day === currentWeek);
        list.sort((a, b) => (a.priority || 1) - (b.priority || 1));
      }
    } else {
      list = tasks.filter(t => t.completed);
      list.sort((a, b) => {
        const ta = a.completed_at ? new Date(a.completed_at.replace(' ', 'T')) : 0;
        const tb = b.completed_at ? new Date(b.completed_at.replace(' ', 'T')) : 0;
        return tb - ta;
      });
    }
    return list;
  }

  // ===== 分页 =====
  function renderPagination(total) {
    paginationEl.innerHTML = '';
    const totalPages = Math.ceil(total / PAGE_SIZE);
    if (totalPages <= 1) return;

    const mkBtn = (label, page, disabled, active) => {
      const btn = document.createElement('button');
      btn.className = 'page-btn' + (active ? ' active' : '');
      btn.textContent = label;
      btn.disabled = disabled;
      btn.addEventListener('click', () => { currentPage = page; renderTasks(); });
      return btn;
    };

    paginationEl.appendChild(mkBtn('«', 1, currentPage === 1, false));
    paginationEl.appendChild(mkBtn('‹', currentPage - 1, currentPage === 1, false));
    for (let i = 1; i <= totalPages; i++) {
      paginationEl.appendChild(mkBtn(i, i, false, i === currentPage));
    }
    paginationEl.appendChild(mkBtn('›', currentPage + 1, currentPage === totalPages, false));
    paginationEl.appendChild(mkBtn('»', totalPages, currentPage === totalPages, false));
  }

  // ===== 图标 =====
  function makePencilIcon() {
    return '<svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>';
  }
  function makeCheckIcon() {
    return '<svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>';
  }
  function makePlusIcon() {
    return '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>';
  }
  function makeDragIcon() {
    return '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><circle cx="9" cy="5" r="1.5"/><circle cx="15" cy="5" r="1.5"/><circle cx="9" cy="12" r="1.5"/><circle cx="15" cy="12" r="1.5"/><circle cx="9" cy="19" r="1.5"/><circle cx="15" cy="19" r="1.5"/></svg>';
  }

  // ===== 周几选择 =====
  function buildWeekSelect(task) {
    const sel = document.createElement('select');
    sel.className = 'week-select';
    const def = document.createElement('option');
    def.value = ''; def.textContent = '分配到...';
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

  // ===== 执行时长计算 =====
  function calcDuration(startStr, endStr) {
    const start = new Date(startStr.replace(' ', 'T'));
    const end = new Date(endStr.replace(' ', 'T'));
    const diffMs = end - start;
    if (isNaN(diffMs) || diffMs < 0) return null;
    const totalMins = Math.floor(diffMs / 60000);
    const days = Math.floor(totalMins / 1440);
    const remainMins = totalMins % 1440;
    const hours = Math.floor(remainMins / 60);
    const mins = remainMins % 60;
    let dur = '';
    if (days > 0) {
      dur = days + ' 天';
      if (hours > 0) dur += ' ' + hours + ' 小时';
    } else if (hours > 0) {
      dur = hours + ' 小时';
      if (mins > 0) dur += ' ' + mins + ' 分钟';
    } else {
      dur = (mins || 0) + ' 分钟';
    }
    return dur;
  }

  // ===== 渲染任务列表 =====
  function renderTasks() {
    taskList.innerHTML = '';
    const filtered = getFilteredTasks();
    const total = filtered.length;

    const totalPages = Math.ceil(total / PAGE_SIZE) || 1;
    if (currentPage > totalPages) currentPage = totalPages;
    const start = (currentPage - 1) * PAGE_SIZE;
    const paginated = filtered.slice(start, start + PAGE_SIZE);

    paginated.forEach((task, index) => {
      const globalIndex = start + index;
      const li = document.createElement('li');
      li.className = 'task-item' + (task.completed ? ' completed' : '');
      li.dataset.id = task.id;

      // 进行中页面：拖拽手柄
      if (currentFilter === 'active') {
        li.draggable = true;
        li.dataset.priority = task.priority !== undefined ? task.priority : 1;
        const handle = document.createElement('span');
        handle.className = 'drag-handle';
        handle.innerHTML = makeDragIcon();
        li.appendChild(handle);
      }

      // checkbox（进行中 & 已完成）
      if (currentFilter !== 'all') {
        const cb = document.createElement('input');
        cb.type = 'checkbox'; cb.className = 'task-checkbox'; cb.checked = task.completed;
        cb.addEventListener('change', () => toggleTask(task.id, !task.completed));
        li.appendChild(cb);
      }

      const body = document.createElement('div');
      body.className = 'task-body';

      // 标题行
      const titleRow = document.createElement('div');
      titleRow.className = 'task-title-row';

      if (currentFilter === 'all') {
        const num = document.createElement('span');
        num.className = 'task-number';
        num.textContent = (globalIndex + 1) + '.';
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

      // 进行中：开始执行时间
      if (currentFilter === 'active' && task.started_at) {
        const el = document.createElement('span');
        el.className = 'task-started-at';
        el.textContent = '开始执行于 ' + task.started_at;
        body.appendChild(el);
      }

      // 进行中：进度日志 + 新增按钮
      if (currentFilter === 'active') {
        if (task.progress_logs && task.progress_logs.length > 0) {
          const logList = document.createElement('div');
          logList.className = 'progress-log-list';
          // 按填写时间降序排列
          const sortedLogs = task.progress_logs.slice().sort((a, b) => {
            return new Date(b.created_at.replace(' ', 'T')) - new Date(a.created_at.replace(' ', 'T'));
          });
          sortedLogs.forEach((log, idx) => {
            const item = document.createElement('div');
            item.className = 'progress-log-item';
            const num = document.createElement('span');
            num.className = 'progress-log-num';
            num.textContent = (sortedLogs.length - idx) + '.';
            const content = document.createElement('span');
            content.className = 'progress-log-content';
            content.textContent = log.content;
            const time = document.createElement('span');
            time.className = 'progress-log-time';
            time.textContent = log.created_at;
            item.appendChild(num);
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

      // 已完成：时间信息 + 执行时长 + 进度日志
      if (currentFilter === 'completed') {
        if (task.week_day) {
          const tag = document.createElement('span');
          tag.className = 'week-tag'; tag.textContent = WEEK_DAYS[task.week_day];
          body.appendChild(tag);
        }

        if (task.started_at || task.completed_at) {
          const timeRow = document.createElement('div');
          timeRow.className = 'task-time-row';
          if (task.started_at) {
            const s = document.createElement('span');
            s.className = 'task-started-at';
            s.textContent = '开始：' + task.started_at;
            timeRow.appendChild(s);
          }
          if (task.completed_at) {
            const e = document.createElement('span');
            e.className = 'task-completed-at';
            e.textContent = '完成：' + task.completed_at;
            timeRow.appendChild(e);
          }
          body.appendChild(timeRow);
        }

        if (task.started_at && task.completed_at) {
          const dur = calcDuration(task.started_at, task.completed_at);
          if (dur) {
            const el = document.createElement('span');
            el.className = 'task-duration';
            el.textContent = '执行时长：' + dur;
            body.appendChild(el);
          }
        }

        if (task.progress_logs && task.progress_logs.length > 0) {
          const logList = document.createElement('div');
          logList.className = 'progress-log-list';
          const sortedLogs = task.progress_logs.slice().sort((a, b) => {
            return new Date(b.created_at.replace(' ', 'T')) - new Date(a.created_at.replace(' ', 'T'));
          });
          sortedLogs.forEach((log, idx) => {
            const item = document.createElement('div');
            item.className = 'progress-log-item';
            const num = document.createElement('span');
            num.className = 'progress-log-num';
            num.textContent = (sortedLogs.length - idx) + '.';
            const content = document.createElement('span');
            content.className = 'progress-log-content';
            content.textContent = log.content;
            const time = document.createElement('span');
            time.className = 'progress-log-time';
            time.textContent = log.created_at;
            item.appendChild(num);
            item.appendChild(content);
            item.appendChild(time);
            logList.appendChild(item);
          });
          body.appendChild(logList);
        }
      }

      li.appendChild(body);

      // 代办事项：开始执行 + 删除按钮
      if (currentFilter === 'all') {
        const startBtn = document.createElement('button');
        startBtn.className = 'start-btn'; startBtn.type = 'button';
        startBtn.textContent = '开始执行';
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
    renderPagination(total);
    taskList.style.display = paginated.length === 0 ? 'none' : 'flex';
    emptyState.classList.toggle('visible', paginated.length === 0);

    // 进行中页面启用拖拽排序
    if (currentFilter === 'active') {
      initDragSort();
    }
  }

  // ===== 拖拽排序 =====
  let dragSrc = null;

  function initDragSort() {
    const items = taskList.querySelectorAll('li.task-item[draggable="true"]');
    items.forEach(item => {
      item.addEventListener('dragstart', onDragStart);
      item.addEventListener('dragover', onDragOver);
      item.addEventListener('dragleave', onDragLeave);
      item.addEventListener('drop', onDrop);
      item.addEventListener('dragend', onDragEnd);
    });
  }

  function onDragStart(e) {
    dragSrc = this;
    this.classList.add('dragging');
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', this.dataset.id);
  }

  function onDragOver(e) {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
    if (this !== dragSrc) this.classList.add('drag-over');
    return false;
  }

  function onDragLeave() {
    this.classList.remove('drag-over');
  }

  function onDrop(e) {
    e.stopPropagation();
    if (this === dragSrc) return;
    this.classList.remove('drag-over');

    const allItems = Array.from(taskList.querySelectorAll('li.task-item[draggable="true"]'));
    const srcIdx = allItems.indexOf(dragSrc);
    const dstIdx = allItems.indexOf(this);

    if (srcIdx < dstIdx) {
      taskList.insertBefore(dragSrc, this.nextSibling);
    } else {
      taskList.insertBefore(dragSrc, this);
    }

    savePriorityOrder();
    return false;
  }

  function onDragEnd() {
    taskList.querySelectorAll('li.task-item').forEach(el => {
      el.classList.remove('dragging', 'drag-over');
    });
    dragSrc = null;
  }

  async function savePriorityOrder() {
    const items = Array.from(taskList.querySelectorAll('li.task-item[draggable="true"]'));
    const reorder = items.map((el, idx) => ({ id: parseInt(el.dataset.id), priority: idx + 1 }));

    // 只更新当前视图任务的 priority，其他星期任务不受影响
    // 为避免与其他星期的 priority 数值冲突，加上星期偏移
    // 每个星期使用独立的 priority 空间：week_day * 1000 + 位置
    const offset = currentWeek * 1000;
    const reorderWithOffset = reorder.map(r => ({ id: r.id, priority: offset + r.priority }));

    reorderWithOffset.forEach(({ id, priority }) => {
      const t = tasks.find(t => t.id === id);
      if (t) t.priority = priority;
    });
    await fetch(API + '/reorder', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(reorderWithOffset)
    });
  }

  // ===== 任务操作 =====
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
    ta.placeholder = '请输入当前阶段完成情况（Ctrl+Enter 保存）...';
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
        alert('保存失败');
      }
      renderTasks();
    };
    ta.addEventListener('keydown', e => { if (e.key === 'Enter' && e.ctrlKey) save(); if (e.key === 'Escape') { done = true; renderTasks(); } });
    ta.addEventListener('blur', () => setTimeout(save, 200));
  }

  // ===== 筛选 tab =====
  function setFilter(f) {
    currentFilter = f;
    currentPage = 1;
    currentWeek = 0;
    filterTabs.forEach(tab => tab.classList.toggle('active', tab.dataset.filter === f));

    const isWeekly = f === 'weekly';
    weekFilterBar.style.display = (f === 'active') ? 'flex' : 'none';
    weekFilterBtns.forEach(btn => btn.classList.toggle('active', parseInt(btn.dataset.week) === 0));

    // 切换周报面板和任务列表的显示
    taskList.style.display = isWeekly ? 'none' : '';
    paginationEl.style.display = isWeekly ? 'none' : '';
    emptyState.style.display = isWeekly ? 'none' : '';
    weeklyPanel.style.display = isWeekly ? 'block' : 'none';
    taskInput.closest('.input-section').style.display = isWeekly ? 'none' : '';

    if (isWeekly) {
      loadWeeklyReport();
    } else {
      renderTasks();
    }
  }

  // ===== 周报功能 =====
  async function loadWeeklyReport() {
    weeklyContent.innerHTML = '<div class="weekly-loading">加载中...</div>';
    summaryArea.style.display = 'none';
    summaryText.textContent = '';
    try {
      const res = await fetch('/api/v1/weekly-report');
      weeklyData = await res.json();
      renderWeeklyReport();
    } catch (_e) {
      weeklyContent.innerHTML = '<div class="weekly-loading">加载失败，请刷新重试</div>';
    }
  }

  function renderWeeklyReport() {
    if (!weeklyData) return;
    weeklyRange.textContent = weeklyData.week_start + ' 至 ' + weeklyData.week_end;
    let html = '';

    // 已完成任务
    html += '<div class="weekly-section">';
    html += '<div class="weekly-section-title completed-title">已完成工作（' + weeklyData.completed.length + ' 项）</div>';
    if (weeklyData.completed.length === 0) {
      html += '<div class="weekly-empty">本周暂无已完成任务</div>';
    } else {
      weeklyData.completed.forEach((t, i) => {
        html += '<div class="weekly-task-item">';
        html += '<div class="weekly-task-header">';
        html += '<span class="weekly-task-num">' + (i + 1) + '.</span>';
        html += '<span class="weekly-task-name">' + escHtml(t.text) + '</span>';
        html += '<span class="weekly-task-meta">' + (t.week_day_label || '未分配') + '</span>';
        html += '</div>';
        if (t.started_at || t.completed_at) {
          html += '<div class="weekly-task-time">';
          if (t.started_at) html += '<span>开始：' + t.started_at + '</span>';
          if (t.completed_at) html += '<span>完成：' + t.completed_at + '</span>';
          html += '</div>';
        }
        if (t.progress_logs && t.progress_logs.length > 0) {
          html += '<div class="weekly-logs">';
          t.progress_logs.forEach((log, li) => {
            html += '<div class="weekly-log-item"><span class="weekly-log-num">' + (t.progress_logs.length - li) + '.</span><span class="weekly-log-content">' + escHtml(log.content) + '</span><span class="weekly-log-time">' + log.created_at + '</span></div>';
          });
          html += '</div>';
        }
        html += '</div>';
      });
    }
    html += '</div>';

    // 进行中任务
    html += '<div class="weekly-section">';
    html += '<div class="weekly-section-title active-title">进行中工作（' + weeklyData.active.length + ' 项）</div>';
    if (weeklyData.active.length === 0) {
      html += '<div class="weekly-empty">暂无进行中任务</div>';
    } else {
      weeklyData.active.forEach((t, i) => {
        html += '<div class="weekly-task-item">';
        html += '<div class="weekly-task-header">';
        html += '<span class="weekly-task-num">' + (i + 1) + '.</span>';
        html += '<span class="weekly-task-name">' + escHtml(t.text) + '</span>';
        html += '<span class="weekly-task-meta">' + (t.week_day_label || '未分配') + '</span>';
        html += '</div>';
        if (t.started_at) {
          html += '<div class="weekly-task-time"><span>开始：' + t.started_at + '</span></div>';
        }
        if (t.progress_logs && t.progress_logs.length > 0) {
          html += '<div class="weekly-logs">';
          t.progress_logs.forEach((log, li) => {
            html += '<div class="weekly-log-item"><span class="weekly-log-num">' + (t.progress_logs.length - li) + '.</span><span class="weekly-log-content">' + escHtml(log.content) + '</span><span class="weekly-log-time">' + log.created_at + '</span></div>';
          });
          html += '</div>';
        }
        html += '</div>';
      });
    }
    html += '</div>';

    weeklyContent.innerHTML = html;
  }

  function escHtml(str) {
    return String(str).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  }

  function buildReportText() {
    if (!weeklyData) return '';
    let txt = '【本周时间范围】' + weeklyData.week_start + ' 至 ' + weeklyData.week_end + '\n\n';
    txt += '【已完成工作】\n';
    if (weeklyData.completed.length === 0) {
      txt += '（无）\n';
    } else {
      weeklyData.completed.forEach((t, i) => {
        txt += (i + 1) + '. ' + t.text;
        if (t.week_day_label) txt += '（' + t.week_day_label + '）';
        if (t.started_at) txt += '  开始：' + t.started_at;
        if (t.completed_at) txt += '  完成：' + t.completed_at;
        txt += '\n';
        if (t.progress_logs && t.progress_logs.length > 0) {
          t.progress_logs.forEach((log, li) => {
            txt += '   完成记录' + (t.progress_logs.length - li) + '：' + log.content + '（' + log.created_at + '）\n';
          });
        }
      });
    }
    txt += '\n【进行中工作】\n';
    if (weeklyData.active.length === 0) {
      txt += '（无）\n';
    } else {
      weeklyData.active.forEach((t, i) => {
        txt += (i + 1) + '. ' + t.text;
        if (t.week_day_label) txt += '（' + t.week_day_label + '）';
        if (t.started_at) txt += '  开始：' + t.started_at;
        txt += '\n';
        if (t.progress_logs && t.progress_logs.length > 0) {
          t.progress_logs.forEach((log, li) => {
            txt += '   完成记录' + (t.progress_logs.length - li) + '：' + log.content + '（' + log.created_at + '）\n';
          });
        }
      });
    }
    return txt;
  }

  summaryBtn.addEventListener('click', async () => {
    const reportText = buildReportText();
    summaryBtn.disabled = true;
    summaryBtn.textContent = '生成中...';
    summaryArea.style.display = 'none';
    try {
      const res = await fetch('/api/v1/weekly-summary', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ report_text: reportText })
      });
      const data = await res.json();
      if (data.summary) {
        summaryText.textContent = data.summary;
        summaryArea.style.display = 'block';
      } else {
        alert('生成失败：' + (data.error || '未知错误'));
      }
    } catch (_e) {
      alert('请求失败，请检查网络');
    }
    summaryBtn.disabled = false;
    summaryBtn.textContent = '✨ AI 生成总结';
  });

  copySummaryBtn.addEventListener('click', () => {
    navigator.clipboard.writeText(summaryText.textContent).then(() => {
      copySummaryBtn.textContent = '已复制！';
      setTimeout(() => { copySummaryBtn.textContent = '复制总结'; }, 2000);
    });
  });

  weekFilterBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      currentWeek = parseInt(btn.dataset.week);
      currentPage = 1;
      weekFilterBtns.forEach(b => b.classList.toggle('active', b === btn));
      renderTasks();
    });
  });

  addBtn.addEventListener('click', addTask);
  taskInput.addEventListener('keydown', e => { if (e.key === 'Enter') addTask(); });
  filterTabs.forEach(tab => tab.addEventListener('click', () => setFilter(tab.dataset.filter)));

  loadTasks();
  taskInput.focus();
})();
