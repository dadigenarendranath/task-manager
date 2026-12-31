const { chromium } = require("playwright"),
  assert = require("node:assert");
(async () => {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const p = await browser.newPage({ viewport: { width: 1360, height: 850 } });
    p.setDefaultTimeout(4000);
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.stack));
    p.on("response", (r) => {
      if (r.status() >= 400) errors.push(r.status() + " " + r.url());
    });
    const go = (path) => p.goto("http://127.0.0.1:5051/" + path);
    const fill = (name, value) => p.fill("[name=" + name + "]", value);
    const click = (name) => p.getByText(name, { exact: true }).first().click();
    await go("login");
    await p.screenshot({ path: "/tmp/daylogin.png" });
    await click("Create an account");
    const pass = crypto.randomUUID() + "a1";
    await fill("name", "Alex");
    const email = crypto.randomUUID() + "@example.com";
    await fill("email", email);
    await fill("password", pass);
    await fill("confirm", pass);
    await click("Create account");
    await p.waitForSelector(".metrics");
    await click("New task");
    await fill("title", "Review proposal");
    await click("+ Add subtask");
    await p.fill("[aria-label=Subtask]", "Check totals");
    await fill("due", new Date().toISOString().slice(0, 10));
    await click("Save task");
    await p.locator(".title").first().click();
    await p.check("[data-step]");
    await p.waitForSelector("dialog progress[value='100']");
    await click("Edit");
    await fill("title", "Ship proposal");
    await click("Save task");
    await p.locator("[title=Complete]").click();
    await p.waitForSelector("[title=Reopen]");
    await go("overview");
    await p.waitForSelector(".task");
    await p.screenshot({ path: "/tmp/dayoverview.png" });
    await go("board");
    await p.selectOption("article select", "Pending");
    await p.waitForSelector("[data-status=Pending] article");
    const source = await p.locator("article .badge").boundingBox();
    const dest = await p.locator(".lane").nth(1).boundingBox();
    await p.mouse.move(source.x + 5, source.y + 5);
    await p.mouse.down();
    await p.mouse.move(dest.x + 45, dest.y + 60, { steps: 26 });
    await p.mouse.move(dest.x + 55, dest.y + 65, { steps: 6 });
    await p.mouse.up();
    await p.waitForSelector('[data-status="In Progress"] article');
    await p.waitForSelector(
      '[data-status="In Progress"] article select:has(option:checked:text("In Progress"))',
    );
    await go("notifications");
    await click("Mark all as read");
    await p.waitForSelector("h2:text('0 unread')");
    await go("calendar");
    await p.locator(".fc-event").first().click();
    await p.waitForSelector("dialog[open]");
    await go("categories");
    await click("Add tag");
    await fill("name", "Work");
    await click("Save");
    await p.waitForSelector("a:text('#Work')");
    for (const width of [390, 768, 1440]) {
      await p.setViewportSize({ width, height: 850 });
      for (const path of [
        "overview",
        "tasks",
        "categories",
        "profile",
        "settings",
        "password",
        "today",
        "upcoming",
        "completed",
        "archive",
        "notifications",
        "analytics",
        "board",
        "calendar",
      ]) {
        await go(path);
        await p.waitForSelector("main .panel");
        assert(
          await p.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
          path + width,
        );
      }
    }
    await p.setViewportSize({ width: 390, height: 844 });
    await go("calendar");
    await p.locator(".fc-dayGridWeek-button").click();
    await p.locator(".fc-dayGridDay-button").click();
    await p.click(".fc-next-button");
    await p.locator(".fc-daygrid-day-frame").first().click();
    await fill("title", "From calendar");
    await click("Save task");
    await p.getByText("From calendar").first().waitFor();
    await p.click("#menu");
    await p.click('aside a[href="/categories"]');
    await click("Add category");
    await fill("name", "Personal");
    await click("Save");
    await p.waitForSelector('main a:text("Personal")');
    await p.click("summary");
    await click("Sign out");
    await p.waitForURL("**/login");
    await fill("email", email);
    await fill("password", pass);
    await click("Sign in");
    await p.waitForSelector(".metrics");
    assert.deepEqual(errors, []);
    console.log("Browser checks passed");
  } finally {
    await browser.close();
  }
})();
