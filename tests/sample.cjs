// Run against tests.server only. Recreate the sample workspace with relative dates.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const base = "http://127.0.0.1:5051/";
(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const p = await browser.newPage({ timezoneId: "Asia/Kolkata" });
    p.setDefaultTimeout(5000);
    const errors = [];
    p.on("pageerror", (err) => errors.push(err.message));
    p.on("response", (r) => {
      if (r.status() >= 400) errors.push([r.url(), r.status()]);
    });
    const go = async (path) => {
      await p.goto(base + path);
      await p.locator("main .panel").first().waitFor();
    };
    const click = (text) => p.getByText(text, { exact: true }).first().click();
    const row = (text) => p.locator(".task").filter({ hasText: text }).first();
    const wait = (text) =>
      p.getByText(text, { exact: false }).first().waitFor();
    const field = (name) => p.locator("main [name=" + name + "]");
    await p.goto(base + "register");
    const pass = crypto.randomUUID() + "a1";
    const email = crypto.randomUUID() + "@example.com";
    for (const [k, v] of Object.entries({
      name: "Alex",
      email,
      password: pass,
      confirm: pass,
    }))
      await field(k).fill(v);
    await click("Create account");
    await p.waitForSelector(".metrics");
    const token = await p.locator("meta[name=csrf]").getAttribute("content");
    async function api(path, data) {
      const r = await p.request.fetch(base + "api/v1/" + path, {
        method: data ? "POST" : "GET",
        data,
        headers: { "X-CSRFToken": token },
      });
      assert(r.ok(), path + " " + r.status());
      return r.json();
    }
    const date = await p.locator("body").getAttribute("data-today");
    const day = (n) =>
      new Date(Date.parse(date) + 86400000 * n).toISOString().slice(0, 10);
    const cats = [],
      tags = [];
    for (const name of ["Work", "Learning", "Home", "Finance", "Fitness"])
      cats.push((await api("categories", { name })).id);
    for (const name of ["Focus", "Errands", "Review", "Routine"])
      tags.push((await api("tags", { name })).id);
    const titles = [
      "Archive last quarter’s project files",
      "Renew library membership",
      "Compare broadband plans",
      "Submit travel expenses",
      "Finish SQL joins exercises",
      "Set up the staging database",
      "Buy resistance bands",
      "Review pull request for checkout fixes",
      "Send sprint notes to the team",
      "Book a bike service",
      "Upload receipts for reimbursement",
      "Plan next week’s meals",
      "Run a 5K at the park",
      "Review monthly subscriptions",
      "Publish portfolio case study",
      "Replace kitchen faucet filter",
      "Prepare sprint planning agenda",
      "Practice Python interview questions",
      "Pick up groceries for dinner",
      "Finalize client demo slides",
      "Water the plants",
    ];
    const tasks = [];
    for (const [i, title] of titles.entries()) {
      const data = {
        title,
        category_id:
          cats[
            [0, 1, 2, 3, 1, 0, 4, 0, 0, 4, 3, 2, 4, 3, 1, 2, 0, 1, 2, 0, 2][i]
          ],
        tags: [
          tags[
            [2, 1, 2, 2, 0, 0, 1, 2, 2, 1, 2, 3, 3, 3, 0, 1, 0, 0, 1, 0, 3][i]
          ],
        ],
        priority: ["Medium", "Low", "High"][i % 3],
        due: day(
          [
            -18, -14, -9, -6, -4, -3, -2, -1, 0, -2, -1, 1, 2, 3, 5, 7, 1, 0, 0,
            0, 0,
          ][i],
        ),
        status:
          i < 9
            ? "Completed"
            : [14, 16, 17, 19].includes(i)
              ? "In Progress"
              : "Pending",
        archived: i === 0,
      };
      if ([11, 12, 13].includes(i))
        data.repeat = { unit: i === 13 ? "month" : "week", every: 1 };
      if (i === 19)
        Object.assign(data, {
          description: "Rehearse the 10-minute walkthrough",
          steps: [
            { title: "Choose highlights", done: true },
            { title: "Add screenshots" },
            { title: "Rehearse" },
          ],
        });
      tasks.push(await api("tasks", data));
    }
    await go("overview");
    assert.deepEqual(await p.locator(".metrics strong").allTextContents(), [
      "20",
      "8",
      "4",
      "8",
      "2",
    ]);
    await wait("Completion · 40%");
    assert((await p.locator(".task").first().innerText()).includes(titles[9]));
    await wait("View all");
    await p.locator("canvas").last().waitFor();
    assert.equal(await p.locator("canvas").count(), 4);
    await go("analytics");
    await wait("Completed by category");
    await go("today");
    await row(titles[9]).waitFor();
    await go("upcoming");
    assert.deepEqual(
      await p.locator("main h3").allTextContents(),
      [1, 2, 3, 5, 7].map(day),
    );
    await go("completed");
    assert.equal(await p.locator(".task").count(), 8);
    console.log("PASS dashboard, analytics, today, upcoming, completed");
    await go("tasks");
    await click("Next →");
    await wait("← Previous");
    assert.equal(await p.locator(".task").count(), 8);
    await click("← Previous");
    await wait("Next →");
    await field("q").fill("walkthrough");
    await field("category_id").selectOption({ label: "Work" });
    await field("tag").selectOption({ label: "Focus" });
    await field("status").selectOption("In Progress");
    await field("priority").selectOption("Low");
    await field("from").fill(date);
    await field("to").fill(date);
    await click("Apply");
    await row(titles[19]).waitFor();
    assert.equal(await p.locator(".task").count(), 1);
    await row(titles[19]).locator(".title").click();
    await click("Duplicate");
    await wait("Task duplicated");
    await go("tasks?q=slides");
    assert.equal(await p.locator(".task").count(), 2);
    const [download] = await Promise.all([
      p.waitForEvent("download"),
      click("Export all CSV"),
    ]);
    const csv = require("node:fs").readFileSync(await download.path(), "utf8");
    assert(csv.includes(titles[0]) && csv.includes("Rehearse"));
    console.log("PASS pagination, combined filters, duplicate, CSV");
    p.on("dialog", (d) => d.accept());
    async function bulk(op) {
      await p.check("#all");
      await p.selectOption("#operation", op);
      await p.click("#bulk");
      await p.waitForSelector(".empty");
    }
    await bulk("archive");
    await go("archive?q=slides");
    await bulk("restore");
    await go("tasks?q=slides");
    await bulk("delete");
    await go("tasks?q=meals");
    await p.click("[title=Complete]");
    await p.waitForSelector("[title=Reopen]");
    assert.equal(
      (await api("tasks?q=meals&view=upcoming")).items[0].due,
      day(8),
    );
    await go("notifications");
    await click("Mark read");
    await wait("Read");
    await click("Mark all as read");
    await wait("0 unread");
    console.log(
      "PASS bulk archive/restore/delete, weekly repeat, reminder actions",
    );
    await go("categories");
    for (const name of ["Finance", "Errands"]) {
      await row(name).getByText("Edit").click();
      await p.fill("dialog [name=name]", name + " revised");
      await click("Save");
      await row(name + " revised").waitFor();
      await row(name + " revised")
        .getByText("Delete")
        .click();
      await row(name + " revised").waitFor({ state: "detached" });
    }
    await go("profile");
    await field("name").fill("Jordan");
    await field("current").fill(pass);
    await click("Save changes");
    await wait("Changes saved");
    await go("settings");
    await field("priority").selectOption("High");
    await field("view").selectOption("board");
    await field("notify").uncheck();
    await click("Save changes");
    await wait("Changes saved");
    await go("password");
    await field("current").fill(pass);
    await field("password").fill(pass + "b");
    await field("confirm").fill(pass + "b");
    await click("Save changes");
    await p.waitForURL(base + "login");
    await field("email").fill(email);
    await field("password").fill(pass + "b");
    await field("remember").check();
    await click("Sign in");
    await p.waitForURL(base + "board");
    await p.waitForSelector("article");
    assert(
      (await p.context().cookies()).some(
        (c) => c.name === "remember_token" && c.httpOnly,
      ),
    );
    console.log(
      "PASS category/tag edits and deletion, profile, settings, password rotation, remember me",
    );
    await go("tasks?q=%20%20");
    await wait("Next →");
    await click("Next →");
    await wait("← Previous");
    await p.check("#all");
    await p.selectOption("#operation", "archive");
    await p.click("#bulk");
    await wait("Tasks updated");
    assert.equal(await p.locator(".task").count(), 12);
    assert.equal(await p.locator(".empty").count(), 0);
    console.log("PASS whitespace search and final page recovery");
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
})();
