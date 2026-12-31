let tags = [],
  alerts;
function step(s = {}) {
  return `<div class="step"><input type="checkbox" aria-label="Completed" ${s.done ? "checked" : ""}><input aria-label="Subtask" required maxlength="180" value="${esc(s.title)}"><button type="button" class="removeStep" title="Remove subtask">×</button></div>`;
}
function fields(t) {
  return `<div>Tags <div class="tools">${tags.map((tag) => `<label><input type="checkbox" name="tags" value="${tag.id}" ${t.tags?.includes(tag.id) ? "checked" : ""}>${esc(tag.name)}</label>`).join("") || '<a href="/categories">Manage tags</a>'}</div></div>
 <div class="pair"><label>Repeat<select name="unit">${options(["day", "week", "month"], t.repeat?.unit, "Never")}</select></label><label>Interval (units)<input type="number" min="1" max="365" name="every" value="${t.repeat?.every || 1}" required></label></div>
 <div><div id="steps">${(t.steps || []).map(step).join("")}</div><button type="button" id="addStep">+ Add subtask</button></div>`;
}
function collect(data) {
  data.repeat = data.unit ? { unit: data.unit, every: +data.every } : null;
  delete data.unit;
  delete data.every;
  data.tags = $$("[name=tags]:checked").map((el) => +el.value);
  data.steps = $$(".step").map((el) => ({
    title: el.lastElementChild.previousElementSibling.value,
    done: el.firstElementChild.checked,
  }));
  return data;
}
function checklist(t) {
  return `<div>${tags
    .filter((tag) => t.tags.includes(tag.id))
    .map((tag) => "#" + esc(tag.name))
    .join(
      " ",
    )} ${t.repeat ? " · Every " + t.repeat.every + " " + t.repeat.unit + "(s)" : ""}</div>
 ${t.steps.length ? `<div>Progress · ${t.progress}%<progress max="100" value="${t.progress}"></progress></div>` : ""}
 ${t.steps.map((s, i) => `<label><input type="checkbox" data-step="${i}" ${s.done ? "checked" : ""}>${esc(s.title)}</label>`).join("")}`;
}
function tagList() {
  return panel(
    "Tags",
    action("Add tag", "tag", 0) +
      tags
        .map(
          (t) =>
            `<div class="task"><a class="title" href="/tasks?tag=${t.id}">#${esc(t.name)}</a>${action("Edit", "tag", t.id)}${action("Delete", "untag", t.id)}</div>`,
        )
        .join(""),
  );
}
document.addEventListener("click", (e) => {
  if (e.target.id === "addStep")
    $("#steps").insertAdjacentHTML("beforeend", step());
  if (
    e.target.matches(".removeStep") &&
    confirm("Remove this subtask from the form?")
  )
    e.target.parentElement.remove();
});
async function extraAction(act, id) {
  if (act === "tag")
    popup(
      "Tag",
      `<label>Name<input name="name" required maxlength="50" value="${esc(tags.find((t) => t.id === id)?.name)}"></label><button class="primary">Save</button>`,
      (data) => api("tags" + (id ? "/" + id : ""), id ? "PATCH" : "POST", data),
    );
  if (act === "untag" && confirm("Remove this tag from all tasks?")) {
    await api("tags/" + id, "DELETE");
    await load();
  }
  if (act === "read") {
    await api("notifications", "PATCH", id ? { id } : { all: true });
    await load();
  }
}
function notifications() {
  content.innerHTML = panel(
    alerts.unread + " unread",
    action("Mark all as read", "read", 0) +
      (alerts.items
        .map(
          (a) =>
            `<div class="task"><button class="title" data-action="details" data-id="${a.task_id}">${esc(a.title)}<small>${a.kind} · ${a.due}</small></button>${a.seen ? "Read" : action("Mark read", "read", a.id)}</div>`,
        )
        .join("") || empty("No active reminders")) +
      `<div class="spread">${alerts.page > 1 ? `<a href="${link(alerts.page - 1)}">Previous</a>` : ""}${alerts.page < alerts.pages ? `<a href="${link(alerts.page + 1)}">Next</a>` : ""}</div>`,
  );
}
async function allTasks() {
  let tasks = [],
    next = 1,
    result;
  do {
    result = await api("tasks?limit=100&page=" + next++);
    tasks.push(...result.items);
  } while (next <= result.pages);
  return tasks;
}
async function board() {
  const items = await allTasks();
  for (const lane of $$(".lane")) Sortable.get(lane)?.destroy();
  content.innerHTML =
    '<div class="board">' +
    statuses
      .map((status) =>
        panel(
          status,
          `<div class="lane" data-status="${status}">${items
            .filter((t) => t.status === status)
            .map(
              (t) =>
                `<article data-key="${t.id}"><span class="badge ${t.priority}">${t.priority}</span><button class="title" data-action="details" data-id="${t.id}">${esc(t.title)}</button><small class="${t.overdue ? "danger" : ""}">${t.due || "No deadline"} · ${t.progress}%</small><select aria-label="Move task">${options(statuses, status)}</select></article>`,
            )
            .join("")}</div>`,
        ),
      )
      .join("") +
    "</div>";
  async function move(id, status) {
    try {
      await api("tasks/" + id + "/status", "PATCH", { status });
      message("Status saved");
    } catch (err) {
      message("Move failed. " + err.message);
    } finally {
      await load();
    }
  }
  for (const lane of $$(".lane")) {
    new Sortable(lane, {
      group: "tasks",
      sort: false,
      animation: matchMedia("(prefers-reduced-motion: reduce)").matches
        ? 0
        : 150,
      filter: "button,select",
      preventOnFilter: false,
      onAdd: (e) => move(e.item.dataset.key, lane.dataset.status),
    });
    lane.onchange = (e) =>
      e.target.matches("select") &&
      move(e.target.closest("article").dataset.key, e.target.value);
  }
}
let activeCalendar;
function calendar() {
  if (activeCalendar) {
    activeCalendar.refetchEvents();
    return;
  }
  content.innerHTML = '<div id="calendar" class="panel"></div>';
  const cal = new FullCalendar.Calendar($("#calendar"), {
    initialDate: today,
    now: today,
    height: "auto",
    headerToolbar: {
      left: "prev,next today",
      center: "title",
      right: "dayGridMonth,dayGridWeek,dayGridDay",
    },
    events: async (info) =>
      (
        await api(
          "calendar?start=" +
            info.startStr.slice(0, 10) +
            "&end=" +
            info.endStr.slice(0, 10),
        )
      ).items,
    eventSourceFailure: () => message("Unable to load calendar"),
    dateClick: (i) => editor({ due: i.dateStr }),
    eventClick: async (i) => details(await api("tasks/" + i.event.id)),
  });
  activeCalendar = cal;
  cal.render();
}
function destroyCharts() {
  for (const graph of $$("#content canvas")) Chart.getChart(graph)?.destroy();
}
async function analytics(s) {
  const a = await api("analytics");
  const chart = (name, id) =>
    panel(
      name,
      `<div class="graph"><canvas id="${id}" aria-label="${name}" role="img"></canvas></div>`,
    );
  const performance = (rows) =>
    rows
      .map(
        ([label, total, done]) =>
          `<div class="spread"><span>${esc(label)}</span><strong>${done} / ${total}</strong></div>`,
      )
      .join("") || empty();
  content.insertAdjacentHTML(
    "beforeend",
    `<div class="pair graphs">${chart("Completed · last 7 days", "week")}${chart("Completed · last 31 days", "month")}${chart("Status", "status")}${chart("Priority", "priority")}</div>` +
      panel(
        "Completions",
        `Today <strong>${a.day}</strong> · This week <strong>${a.week}</strong> · This month <strong>${a.month}</strong>`,
      ) +
      (page === "analytics"
        ? panel("Completed by category", performance(a.categories)) +
          panel("Completed by priority", performance(a.priorities)) +
          panel(
            "Completion history",
            a.history
              .map((t) => `<p>${esc(t.title)} · ${stamp(t.completed)}</p>`)
              .join("") || empty(),
          )
        : "") +
      panel(
        "Recent activity",
        a.activity
          .map((i) => `<p>${esc(i.message)} · ${stamp(i.created)}</p>`)
          .join("") || empty("No activity yet"),
      ),
  );
  function draw(id, labels, data, type = "bar") {
    const pie = type === "doughnut";
    if (pie && !s.total) {
      $("#" + id).parentElement.innerHTML = empty();
      return;
    }
    new Chart($("#" + id), {
      type,
      data: {
        labels,
        datasets: [
          {
            label: "Tasks",
            data,
            backgroundColor: pie
              ? ["#6665db", "#eea458", "#49b69a"]
              : "#7776e5",
            borderRadius: 5,
          },
        ],
      },
      options: {
        maintainAspectRatio: false,
        animation: false,
        plugins: { legend: { display: pie, position: "bottom" } },
        scales: pie
          ? {}
          : { y: { beginAtZero: true, ticks: { precision: 0 } } },
      },
    });
  }
  for (const [id, n] of [
    ["week", 7],
    ["month", 31],
  ]) {
    const values = a.trend.slice(-n);
    draw(
      id,
      values.map((_, i) =>
        new Date(Date.parse(today) - (n - i - 1) * 86400000)
          .toISOString()
          .slice(5, 10),
      ),
      values,
    );
  }
  draw(
    "status",
    statuses,
    statuses.map((k) => s.status[k]),
    "doughnut",
  );
  draw(
    "priority",
    priorities,
    priorities.map((k) => a.priorities.find((r) => r[0] === k)?.[1] || 0),
    "doughnut",
  );
}
