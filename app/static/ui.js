const $ = (s) => document.querySelector(s),
  $$ = (s) => [...document.querySelectorAll(s)];
const { page, priority, today, zone } = document.body.dataset,
  params = new URLSearchParams(location.search);
const content = $("#content"),
  modal = $("dialog"),
  toast = $("#toast");
const statuses = ["Pending", "In Progress", "Completed"],
  priorities = ["High", "Medium", "Low"];
let categories = [],
  timer;
const esc = (v) =>
  String(v ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const icon = (name) => `<i data-lucide="${name}"></i>`;
const icons = () => window.lucide?.createIcons();
function message(text) {
  const target = modal?.open ? $("#feedback") : toast;
  target.textContent = text;
  if (target === toast) {
    clearTimeout(timer);
    timer = setTimeout(() => (toast.textContent = ""), 3500);
  }
}
async function api(path, method = "GET", data) {
  const response = await fetch("/api/v1/" + path, {
    method,
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": $("meta[name=csrf]").content,
    },
    body: JSON.stringify(data),
  });
  if (response.status === 401) {
    location.href = "/login";
    throw Error("Please sign in");
  }
  if (response.status === 204) return;
  const result = await response.json();
  if (!response.ok) throw Error(result.error || "Please retry");
  return result;
}
function options(items, value, blank = "") {
  return (
    (blank ? `<option value="">${blank}</option>` : "") +
    items
      .map(
        (i) =>
          `<option value="${esc(i.id ?? i)}" ${String(i.id ?? i) === String(value) ? "selected" : ""}>${esc(i.name ?? i)}</option>`,
      )
      .join("")
  );
}
function popup(title, html, submit) {
  modal.innerHTML = `<form class="stack"><div class="spread"><h2>${title}</h2><button type="button" id="close" title="Close">${icon("x")}</button></div>${html}<div id="feedback" role="alert"></div></form>`;
  modal.showModal();
  $("#close").onclick = () => modal.close();
  $("dialog form").onsubmit = async (e) => {
    e.preventDefault();
    if (!submit) return;
    const button = e.submitter;
    if (button) button.disabled = true;
    try {
      await submit(Object.fromEntries(new FormData(e.target)));
      modal.close();
      await load();
      message("Saved");
    } catch (err) {
      message(err.message);
    } finally {
      if (button) button.disabled = false;
    }
  };
  icons();
}
function editor(t = {}) {
  popup(
    t.id ? "Edit task" : "New task",
    `
 <label>Title<input autofocus required name="title" maxlength="180" value="${esc(t.title)}" placeholder="What needs doing?"></label>
 <label>Description<textarea name="description" maxlength="12000">${esc(t.description)}</textarea></label>
 <div class="pair"><label>Priority<select name="priority">${options(priorities, t.priority || priority)}</select></label>
 <label>Status<select name="status">${options(statuses, t.status)}</select></label>
 <label>Start date<input type="date" name="start" value="${esc(t.start)}"></label><label>Due date<input type="date" name="due" value="${esc(t.due)}"></label></div>
 <label>Category<select name="category_id">${options(categories, t.category_id, "Uncategorized")}</select></label>
 ${fields(t)}<button class="primary">Save task</button>`,
    (data) =>
      api(
        t.id ? "tasks/" + t.id : "tasks",
        t.id ? "PATCH" : "POST",
        collect(data),
      ),
  );
}
function action(label, act, id, symbol = "") {
  return `<button type="button" data-action="${act}" data-id="${id}" title="${label}">${symbol ? icon(symbol) : label}</button>`;
}
function details(t) {
  popup(
    "Task details",
    `<h3>${esc(t.title)}</h3><p class="wrap">${esc(t.description)}</p>
 <div>${esc(t.status)} · ${esc(t.priority)} priority · ${esc(categories.find((c) => c.id === t.category_id)?.name || "Uncategorized")}</div>
 <div>Start ${esc(t.start || "—")}　 Due ${esc(t.due || "—")}</div>
 ${["created", "updated", "completed"]
   .filter((k) => t[k])
   .map((k) => `<small>${k} · ${stamp(t[k])}</small>`)
   .join("")}
 ${checklist(t)}<div class="tools">${action("Edit", "edit", t.id)}${action("Duplicate", "duplicate", t.id)}${action(t.archived ? "Restore" : "Archive", t.archived ? "restore" : "archive", t.id)}${action("Delete", "delete", t.id)}</div>`,
  );
  for (const box of $$("[data-step]"))
    box.onchange = async () => {
      const step = t.steps[box.dataset.step];
      step.done = box.checked;
      try {
        details(await api("tasks/" + t.id, "PATCH", { steps: t.steps }));
        await load();
      } catch (e) {
        box.checked = step.done = !box.checked;
        message(e.message);
      }
    };
}
const stamp = (value) =>
  new Date(value).toLocaleString(undefined, { timeZone: zone });
function row(t, select = true) {
  let c = categories.find((i) => i.id === t.category_id);
  return `<div class="task">${select ? `<input type="checkbox" name="pick" value="${t.id}" aria-label="Select ${esc(t.title)}">` : ""}
 ${action(t.completed ? "Reopen" : "Complete", t.completed ? "reopen" : "complete", t.id, t.completed ? "circle-check" : "circle")}
 <button class="title" data-action="details" data-id="${t.id}">${esc(t.title)}<small>${c ? `<b style="color:${c.color}">●</b> ${esc(c.name)} · ` : ""}${t.status}${t.steps.length ? " · " + t.progress + "%" : ""}</small></button>
 <span class="badge ${t.priority}">${t.priority}</span><small class="${t.overdue ? "danger" : ""}">${t.due || "No date"}</small>${action("Edit", "edit", t.id, "pencil")}</div>`;
}
const empty = (text = "No tasks here yet") =>
  `<div class="empty">${icon("check-check")} ${text}</div>`;
const panel = (title, body) =>
  `<section class="panel"><h2>${title}</h2>${body}</section>`;
function metrics(s) {
  return `<div class="metrics">${["Total tasks", ...statuses, "Overdue"]
    .map((name) => [
      name,
      s.status[name] ?? (name === "Overdue" ? s.overdue : s.total),
    ])
    .map(
      ([name, n], i) =>
        `<section class="panel"><small>${icon(["layers", "clock", "loader", "circle-check", "alert-circle"][i])} ${name}</small><strong>${n}</strong></section>`,
    )
    .join(
      "",
    )}</div>${panel("Completion · " + s.rate + "%", `<progress value="${s.rate}" max="100"></progress>`)}`;
}
async function overview() {
  const [s, ...lists] = await Promise.all(
    [
      "dashboard",
      "tasks?view=today&sort=deadline&limit=5",
      "tasks?view=upcoming&sort=deadline&limit=5",
      "tasks?limit=5",
    ].map((url) => api(url)),
  );
  destroyCharts();
  content.innerHTML =
    metrics(s) +
    lists
      .map((l, i) =>
        panel(
          ["Today & overdue", "Upcoming deadlines", "Recently created"][i],
          (l.items.map((t) => row(t, false)).join("") ||
            empty("Nothing scheduled")) +
            (l.total > l.items.length
              ? `<a href="/${["today", "upcoming", "tasks"][i]}">View all ${l.total} tasks →</a>`
              : ""),
        ),
      )
      .join("");
  await analytics(s);
}
function link(p) {
  let q = new URLSearchParams(params);
  q.set("page", p);
  return "?" + esc(q.toString());
}
async function list() {
  let q = new URLSearchParams(params);
  q.set("view", page);
  if (page === "upcoming") q.set("sort", "deadline");
  const result = await api("tasks?" + q);
  // The final page may disappear after a bulk action.
  if (result.page > Math.max(1, result.pages)) {
    params.set("page", Math.max(1, result.pages));
    history.replaceState(null, "", "?" + params);
    return list();
  }
  let last = "",
    html = "";
  for (const t of result.items) {
    if (page === "upcoming" && t.due !== last) {
      last = t.due;
      html += "<h3>" + last + "</h3>";
    }
    html += row(t);
  }
  const select = (name, items, label) =>
    `<select name="${name}" aria-label="${label}">${options(items, q.get(name), label)}</select>`;
  content.innerHTML = `<form class="tools filters">
 <input name="q" maxlength="180" placeholder="Search" aria-label="Search" value="${esc(q.get("q"))}">
 ${page === "completed" ? "" : select("status", statuses, "All statuses")}${select("priority", priorities, "All priorities")}${select("category_id", categories, "All categories")}${select("tag", tags, "All tags")}<a href="/api/v1/export">Export all CSV</a>
 ${page === "upcoming" ? "" : `<select name="sort" aria-label="Sort">${options(["newest", "oldest", "priority", "deadline"], q.get("sort"))}</select>`}
 ${["from", "to"].map((k) => `<label>${k} <input type="date" name="${k}" value="${esc(q.get(k))}"></label>`).join("")}
 ${["completed", "upcoming"].includes(page) ? "" : `<label><input type="checkbox" name="overdue" value="1" ${q.get("overdue") === "1" ? "checked" : ""}> Overdue</label>`}
 <button class="primary">Apply</button><a href="/${page}">Reset</a></form>
 <section class="panel"><div class="tools"><strong>${result.total} tasks</strong>${html ? `<label><input type="checkbox" id="all"> Select page</label><select id="operation" aria-label="Bulk action">${options(["complete", "reopen", page === "archive" ? "restore" : "archive", "delete"])}</select><button id="bulk">Apply to selected</button>` : ""}</div>
 ${html || empty()}<div class="spread">${result.page > 1 ? `<a href="${link(result.page - 1)}">← Previous</a>` : ""}${result.page < result.pages ? `<a href="${link(result.page + 1)}">Next →</a>` : ""}</div></section>`;
  if (html) {
    $("#all").onchange = (e) =>
      $$("[name=pick]").forEach((input) => (input.checked = e.target.checked));
    $("#bulk").onclick = () =>
      bulk(
        $("#operation").value,
        $$("[name=pick]:checked").map((input) => +input.value),
      );
  }
}
async function bulk(action, ids) {
  if (!ids.length) return message("Select at least one task");
  if (
    ["archive", "delete"].includes(action) &&
    !confirm(`Confirm ${action} for ${ids.length} task(s)?`)
  )
    return;
  await api("bulk", "POST", { ids, action });
  modal.close();
  await load();
  message("Tasks updated");
}
function labels() {
  content.innerHTML = panel(
    "Categories",
    action("Add category", "category", 0) +
      categories
        .map(
          (c) =>
            `<div class="task"><a class="title" href="/tasks?category_id=${c.id}"><b style="color:${c.color}">●</b> ${esc(c.name)} (${c.count})</a>${action("Edit", "category", c.id)}${action("Delete", "remove", c.id)}</div>`,
        )
        .join(""),
  );
}
function category(id) {
  const c = categories.find((c) => c.id === id);
  popup(
    "Category",
    `<label>Name<input name="name" required maxlength="50" value="${esc(c?.name)}"></label><label>Color<input type="color" name="color" value="${c?.color || "#5867ed"}"></label><button class="primary">Save</button>`,
    (data) =>
      api("categories" + (id ? "/" + id : ""), id ? "PATCH" : "POST", data),
  );
}
document.addEventListener("click", async (e) => {
  const button = e.target.closest("[data-action]");
  if (!button) return;
  const act = button.dataset.action,
    id = +button.dataset.id;
  if (["tag", "untag", "read"].includes(act)) return extraAction(act, id);
  if (act === "category") return category(id);
  if (act === "remove") {
    if (confirm("Remove category from all tasks?")) {
      await api("categories/" + id, "DELETE");
      await load();
    }
    return;
  }
  if (act === "details" || act === "edit")
    return (act === "details" ? details : editor)(await api("tasks/" + id));
  if (act === "duplicate") {
    await api("tasks/" + id + "/duplicate", "POST");
    modal.close();
    await load();
    message("Task duplicated");
    return;
  }
  await bulk(act, [id]);
});
async function load() {
  if (!page) return;
  alerts = await api(
    "notifications" + (page === "notifications" ? location.search : ""),
    "POST",
  );
  $("#bell").classList.toggle("unread", alerts.unread > 0);
  if (!content) return;
  categories = (await api("categories")).items;
  tags = (await api("tags")).items;
  if (page === "overview") await overview();
  else if (page === "categories") {
    labels();
    content.insertAdjacentHTML("beforeend", tagList());
  } else if (page === "notifications") notifications();
  else if (page === "board") await board();
  else if (page === "calendar") calendar();
  else if (page === "analytics") {
    const s = await api("dashboard");
    destroyCharts();
    content.innerHTML = metrics(s);
    await analytics(s);
  } else await list();
  icons();
}
window.addEventListener("unhandledrejection", (e) => {
  if ($(".skeleton")) content.textContent = "Could not load. Refresh to retry.";
  message(e.reason.message);
});
if ($("#show")) {
  const fields = $$('input[type="password"]');
  $("#show").onchange = (e) =>
    fields.forEach((i) => (i.type = e.target.checked ? "text" : "password"));
}
if ($("input[name=zone]"))
  $("input[name=zone]").value =
    Intl.DateTimeFormat().resolvedOptions().timeZone;
if ($("#menu"))
  $("#menu").onclick = () => document.body.classList.toggle("toggle");
if (toast?.textContent) message(toast.textContent);
icons();
load().then(() => {
  if (params.has("new") && content) {
    history.replaceState(null, "", location.pathname);
    params.delete("new");
    editor();
  } else if (page === "tasks" && (params.has("edit") || params.has("detail"))) {
    const key = params.get("edit") || params.get("detail");
    if (/^[1-9][0-9]*$/.test(key))
      api("tasks/" + key).then(params.has("edit") ? editor : details);
  }
});
