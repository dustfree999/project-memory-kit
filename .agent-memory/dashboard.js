"use strict";

const token = document.querySelector('meta[name="dashboard-token"]').content;
const kinds = {
  fact: "事实",
  decision: "决策",
  constraint: "约束",
  lesson: "经验",
  handoff: "交接",
  question: "问题",
  note: "备注",
};
const statusLabels = {
  active: "有效",
  superseded: "已替代",
  forgotten: "已撤回",
  archived: "已归档",
  expired: "已过期",
};
const taskLabels = {
  active: "进行中",
  in_progress: "执行中",
  blocked: "阻塞",
  pending: "等待接手",
  done: "已完成",
  cancelled: "已取消",
};
const themes = new Set(["sage", "night", "paper", "graphite", "terminal"]);
const themeStorageKey = "project-memory-dashboard-theme";
const state = {
  data: null,
  selectedRecord: "",
  selectedAgent: "",
  online: false,
  toastTimer: null,
};
const element = (id) => document.getElementById(id);
const text = (value) => String(value ?? "");

function setTheme(theme, persist = false) {
  const selected = themes.has(theme) ? theme : "sage";
  document.documentElement.dataset.theme = selected;
  element("theme-select").value = selected;
  if (persist) {
    try {
      localStorage.setItem(themeStorageKey, selected);
    } catch {
      showToast("主题已切换，但浏览器没有保存偏好");
    }
  }
}

try {
  setTheme(localStorage.getItem(themeStorageKey));
} catch {
  setTheme("sage");
}

function showToast(message) {
  const toast = element("toast");
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => {
    toast.hidden = true;
  }, 2500);
}

async function request(path, body) {
  const options = {
    cache: "no-store",
    headers: { "X-Project-Memory-Token": token },
  };
  if (body) {
    options.method = "POST";
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }

  const response = await fetch(path, options);
  if (response.status === 403) {
    throw new Error("连接已失效，请刷新浏览器页面重新连接");
  }
  const result = await response.json();
  if (!response.ok) {
    throw new Error(result.error || `请求失败 ${response.status}`);
  }
  return result;
}

function setOnline(online) {
  state.online = online;
  element("project-toggle").disabled = !online;
  element("new-agent").disabled = !online;
  element("agent-submit").disabled = !online;
  element("record-search").disabled = !online;
  element("record-kind").disabled = !online;
  element("flow-agent").disabled = !online;
  if (!online) {
    for (const control of document.querySelectorAll("#agent-list input, #agent-list button")) {
      control.disabled = true;
    }
  }
}

function paintFlow() {
  const agent = state.data.agents.find((item) => item.id === state.selectedAgent);
  const allowed = agent ? agent.enabled : state.data.project_enabled;

  element("node-policy").dataset.state = allowed ? "on" : "off";
  element("node-session").dataset.state = allowed ? "on" : "off";
  for (const id of ["line-one", "line-two", "line-three"]) {
    element(id).classList.toggle("closed", !allowed);
  }
  element("policy-name").textContent = allowed ? "允许读取与写入" : "记忆通路已关闭";
  element("policy-mark").textContent = allowed ? "ON" : "OFF";
  element("policy-detail").textContent =
    !state.data.project_enabled
      ? "项目总开关已关闭"
      : agent?.mode === "off"
        ? "已单独暂停该 Agent"
        : "继承项目设置";
  element("flow-count").textContent = text(state.data.total_records);
  element("session-name").textContent = allowed ? "按需提供上下文" : "跳过记忆读写";
  element("session-detail").textContent = allowed
    ? "NOW · context · MCP"
    : "CLI · MCP · Hook 均受控";
  element("flow-agent-detail").textContent = agent ? "切换身份预览权限" : "使用项目默认规则";
}

function createEmpty(message) {
  const empty = document.createElement("div");
  empty.className = "empty";
  empty.textContent = message;
  return empty;
}

async function updateAgent(id, change, checkbox) {
  if (checkbox) {
    checkbox.disabled = true;
  }
  try {
    state.data = await request("/api/agents", { id, ...change });
    render();
    if (change.action === "remove") {
      showToast("已清除单独规则，历史记忆记录仍保留");
    } else if (change.enabled === false) {
      showToast("该 Agent 已暂停读取和写入记忆");
    } else {
      showToast("该 Agent 已恢复继承项目规则");
    }
  } catch (error) {
    if (checkbox) {
      checkbox.checked = !checkbox.checked;
    }
    showToast(error.message);
  } finally {
    if (checkbox) {
      checkbox.disabled = false;
    }
  }
}

function renderAgents() {
  const agents = state.data.agents;
  const selector = element("flow-agent");
  const previous = state.selectedAgent;
  selector.replaceChildren();

  if (agents.length === 0) {
    const option = document.createElement("option");
    option.value = "";
    option.textContent = "尚无已识别 Agent";
    selector.append(option);
    state.selectedAgent = "";
  } else {
    for (const agent of agents) {
      const option = document.createElement("option");
      option.value = agent.id;
      option.textContent = agent.id;
      selector.append(option);
    }
    state.selectedAgent = agents.some((agent) => agent.id === previous) ? previous : agents[0].id;
    selector.value = state.selectedAgent;
  }

  selector.onchange = () => {
    state.selectedAgent = selector.value;
    paintFlow();
  };

  const list = element("agent-list");
  list.replaceChildren();
  if (agents.length === 0) {
    list.append(createEmpty("没有已识别的 Agent。可手动添加一个身份。"));
  }

  for (const agent of agents) {
    const row = document.createElement("div");
    row.className = "agent-row";

    const name = document.createElement("div");
    name.className = "agent-name";
    const icon = document.createElement("span");
    icon.className = "agent-icon";
    icon.textContent = agent.id.slice(0, 2).toUpperCase();
    const label = document.createElement("span");
    label.textContent = agent.id;
    label.title = agent.id;
    name.append(icon, label);

    const mode = document.createElement("span");
    mode.className = `agent-mode${agent.enabled ? "" : " off"}`;
    mode.textContent = agent.mode === "off" ? "单独暂停" : agent.enabled ? "继承项目" : "项目暂停";

    const control = document.createElement("label");
    control.className = "switch agent-control";
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = agent.enabled;
    checkbox.disabled = !state.online || !state.data.project_enabled;
    checkbox.setAttribute("aria-label", `${agent.id} 的记忆访问`);
    const track = document.createElement("span");
    track.className = "switch-track";
    const toggleText = document.createElement("span");
    toggleText.className = "switch-text";
    toggleText.textContent = checkbox.checked ? "允许" : "暂停";
    checkbox.addEventListener("change", () => {
      updateAgent(agent.id, { enabled: checkbox.checked ? null : false }, checkbox);
    });
    control.append(checkbox, track, toggleText);

    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "remove-agent";
    remove.textContent = "清除规则";
    remove.title = "清除单独覆盖规则，保留这个 Agent 的历史记录";
    remove.disabled = !state.online || !agent.configured;
    remove.addEventListener("click", () => {
      updateAgent(agent.id, { action: "remove" });
    });

    row.append(name, mode, control, remove);
    list.append(row);
  }
  paintFlow();
}

function renderDetail(record) {
  const detail = element("record-detail");
  detail.replaceChildren();
  if (!record) {
    detail.append(
      createEmpty(
        state.data.records.length ? "选择一条记录查看完整内容。" : "项目里还没有记忆记录。",
      ),
    );
    return;
  }

  const meta = document.createElement("div");
  meta.className = "detail-meta";
  for (const value of [
    kinds[record.kind] || record.kind,
    record.scope,
    statusLabels[record.status] || record.status,
    record.agent,
  ]) {
    const tag = document.createElement("span");
    tag.className = "tag";
    tag.textContent = text(value);
    meta.append(tag);
  }

  const title = document.createElement("h3");
  title.className = "detail-title";
  title.textContent = record.title;
  const body = document.createElement("div");
  body.className = "detail-body";
  body.textContent = record.body;
  const source = document.createElement("div");
  source.className = "detail-source";
  source.textContent = `来源：${record.source || "未注明"} · 更新：${record.updated_at || "未知"}`;
  detail.append(meta, title, body, source);
}

function renderRecords() {
  const records = state.data.records;
  const query = element("record-search").value.trim().toLocaleLowerCase();
  const kind = element("record-kind").value;
  const filtered = records.filter((record) => {
    const content =
      `${record.title} ${record.body} ${(record.tags || []).join(" ")}`.toLocaleLowerCase();
    return (!kind || record.kind === kind) && (!query || content.includes(query));
  });

  const kindSelect = element("record-kind");
  const currentKind = kindSelect.value;
  const knownKinds = new Set(Array.from(kindSelect.options, (option) => option.value));
  for (const [key, label] of Object.entries(kinds)) {
    if (!knownKinds.has(key)) {
      const option = document.createElement("option");
      option.value = key;
      option.textContent = label;
      kindSelect.append(option);
    }
  }
  kindSelect.value = currentKind;

  element("record-count").textContent =
    `${filtered.length} 条匹配 · 展示 ${state.data.records_shown} / ${state.data.total_records}`;
  const list = element("record-list");
  list.replaceChildren();
  if (filtered.length === 0) {
    list.append(
      createEmpty(records.length ? "没有匹配的记录。试试其他关键词。" : "项目里还没有记忆记录。"),
    );
    renderDetail(null);
    return;
  }

  const selected = filtered.find((record) => record.id === state.selectedRecord) || filtered[0];
  state.selectedRecord = selected.id;
  for (const record of filtered) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "record-row";
    button.setAttribute("aria-current", String(state.selectedRecord === record.id));

    const meta = document.createElement("span");
    meta.className = "record-meta";
    const kindLabel = document.createElement("span");
    kindLabel.className = "kind-mark";
    kindLabel.textContent = kinds[record.kind] || record.kind;
    const scope = document.createElement("span");
    scope.textContent = record.scope;
    const status = document.createElement("span");
    status.textContent = statusLabels[record.status] || record.status;
    meta.append(kindLabel, scope, status);

    const title = document.createElement("span");
    title.className = "record-row-title";
    title.textContent = record.title;
    const snippet = document.createElement("span");
    snippet.className = "record-snippet";
    snippet.textContent = text(record.body).replace(/\s+/g, " ").slice(0, 110);
    button.append(meta, title, snippet);
    button.addEventListener("click", () => {
      state.selectedRecord = record.id;
      renderRecords();
    });
    list.append(button);
  }

  renderDetail(selected);
}

function renderTasks() {
  const tasks = state.data.tasks.filter((task) => !["done", "cancelled"].includes(task.state));
  const list = element("task-list");
  list.replaceChildren();
  if (tasks.length === 0) {
    list.append(createEmpty("目前没有进行中的任务。"));
    return;
  }

  for (const task of tasks.slice(0, 6)) {
    const item = document.createElement("article");
    item.className = "task-card";
    const title = document.createElement("strong");
    title.textContent = task.title;
    const status = document.createElement("span");
    status.className = `task-state task-state-${task.state}`;
    status.textContent = taskLabels[task.state] || task.state;
    const owner = document.createElement("small");
    owner.textContent = task.owner ? `负责人 ${task.owner}` : "等待 Agent 接手";
    item.append(title, status, owner);

    const summary = task.summary || task.next_action;
    if (summary) {
      const detail = document.createElement("p");
      detail.textContent = summary;
      item.append(detail);
    }
    list.append(item);
  }
}

function renderEvents() {
  const list = element("event-list");
  list.replaceChildren();
  if (state.data.events.length === 0) {
    list.append(createEmpty("还没有记忆操作记录。"));
    return;
  }

  for (const event of state.data.events) {
    const row = document.createElement("div");
    row.className = "event";
    const time = document.createElement("time");
    time.textContent = text(event.created_at).replace("T", " ").slice(0, 16);
    const actor = document.createElement("span");
    actor.className = "event-agent";
    actor.textContent = event.actor;
    const action = document.createElement("span");
    action.className = "event-action";
    action.textContent = `${event.action} · ${event.entity}`;
    row.append(time, actor, action);
    list.append(row);
  }
}

function render() {
  if (!state.data) {
    return;
  }
  const enabled = state.data.project_enabled;
  element("project-toggle").checked = enabled;
  element("project-toggle-text").textContent = enabled ? "开启" : "关闭";
  element("project-toggle-label").textContent = enabled ? "共享记忆可用" : "共享记忆已暂停";
  element("server-label").textContent = enabled ? "本机已连接" : "项目记忆已暂停";
  element("server-dot").classList.toggle("off", !enabled);
  element("project-path").textContent = state.data.project;
  element("project-path").title = state.data.project;
  element("scope-label").textContent = state.data.project;
  element("stat-total").textContent = text(state.data.total_records);
  element("stat-active").textContent = text(state.data.active_records);
  element("stat-tasks").textContent = text(
    state.data.tasks.filter((task) => !["done", "cancelled"].includes(task.state)).length,
  );
  element("stat-agents").textContent = text(state.data.agents.length);
  element("record-limit").textContent =
    state.data.total_records > state.data.records_shown
      ? ` · 搜索范围为最近 ${state.data.record_limit} 条`
      : "";
  renderAgents();
  renderRecords();
  renderTasks();
  renderEvents();
}

async function refresh() {
  setOnline(false);
  if (location.protocol === "file:") {
    element("reconnect").hidden = true;
    element("server-label").textContent = "请先启动本机服务";
    element("server-dot").classList.add("off");
    element("project-path").textContent = "本地文件";
    element("startup").hidden = false;
    element("workspace").hidden = true;
    return;
  }

  try {
    state.data = await request("/api/state");
    setOnline(true);
    render();
    element("startup").hidden = true;
    element("workspace").hidden = false;
  } catch (error) {
    setOnline(false);
    element("server-label").textContent = "无法载入数据";
    element("server-dot").classList.add("off");
    element("startup").hidden = false;
    element("workspace").hidden = true;
    element("startup-error").textContent = error.message;
  }
}

function renderSessionCommand() {
  const command =
    element("agent-command")
      .value.trim()
      .replace(/[\r\n]+/g, " ") || "codex";
  const isPowerShell = element("shell-type").value === "powershell";
  const output = isPowerShell
    ? [
        "& {",
        '  $oldMemoryMode = [Environment]::GetEnvironmentVariable("PROJECT_MEMORY_MODE", "Process")',
        '  $env:PROJECT_MEMORY_MODE = "off"',
        `  try { ${command} } finally { $env:PROJECT_MEMORY_MODE = $oldMemoryMode }`,
        "}",
      ].join("\n")
    : `PROJECT_MEMORY_MODE=off ${command}`;
  element("session-command").textContent = output;
}

element("tab-map").addEventListener("click", () => {
  element("panel-map").hidden = false;
  element("panel-agents").hidden = true;
  element("tab-map").setAttribute("aria-selected", "true");
  element("tab-agents").setAttribute("aria-selected", "false");
});

element("tab-agents").addEventListener("click", () => {
  element("panel-map").hidden = true;
  element("panel-agents").hidden = false;
  element("tab-map").setAttribute("aria-selected", "false");
  element("tab-agents").setAttribute("aria-selected", "true");
});

element("refresh").addEventListener("click", refresh);
element("reconnect").addEventListener("click", () => location.reload());
element("theme-select").addEventListener("change", (event) => {
  setTheme(event.currentTarget.value, true);
});
element("record-search").addEventListener("input", renderRecords);
element("record-kind").addEventListener("change", renderRecords);

element("project-toggle").addEventListener("change", async (event) => {
  const input = event.currentTarget;
  input.disabled = true;
  try {
    state.data = await request("/api/project", { enabled: input.checked });
    render();
    showToast(input.checked ? "项目共享记忆已启用" : "项目共享记忆已暂停");
  } catch (error) {
    input.checked = !input.checked;
    showToast(error.message);
  } finally {
    input.disabled = !state.online;
  }
});

element("agent-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = element("new-agent");
  const name = input.value.trim();
  if (!name) {
    input.focus();
    return;
  }
  try {
    state.data = await request("/api/agents", { id: name, action: "add" });
    input.value = "";
    render();
    showToast(`${name} 已加入，继承项目权限`);
  } catch (error) {
    showToast(error.message);
  }
});

element("agent-command").addEventListener("input", renderSessionCommand);
element("shell-type").addEventListener("change", renderSessionCommand);
element("copy-command").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(element("session-command").textContent);
    showToast("启动命令已复制");
  } catch {
    showToast("复制被浏览器拦截，请手动选择命令");
  }
});

renderSessionCommand();
refresh();
