import { expect, test } from "@playwright/test";

test.describe("Plugin Center hardening smoke", () => {
  test.beforeEach(async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(`pageerror: ${error.message}`));
    page.on("console", (message) => {
      if (message.type() === "error") errors.push(`console: ${message.text()}`);
    });
    page.on("response", (response) => {
      if (response.status() >= 500) errors.push(`http ${response.status()}: ${response.url()}`);
    });
    page.on("requestfailed", (request) => {
      errors.push(`requestfailed ${request.failure()?.errorText ?? "unknown"}: ${request.url()}`);
    });
    await page.goto("/login");
    (page as unknown as { __yaniErrors?: string[] }).__yaniErrors = errors;
  });

  test("redirects protected catalog access and keeps the login form accessible", async ({ page }) => {
    await page.goto("/plugins");
    await expect(page).toHaveURL(/\/login$/u);
    await expect(page.getByLabel("Email address")).toBeVisible();
    await expect(page.getByLabel("Password")).toBeVisible();
    await expect(page.locator("body")).toHaveJSProperty("scrollWidth", await page.evaluate(() => document.documentElement.clientWidth));
  });

  test("shows a safe invalid-login error without a console failure", async ({ page }) => {
    await page.getByLabel("Email address").fill("browser-invalid@example.test");
    await page.getByLabel("Password").fill("not-a-real-password");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("alert")).toBeVisible({ timeout: 25_000 });
    await expect(page.getByRole("alert")).not.toContainText(/stack|token|secret/iu);
    const errors = ((page as unknown as { __yaniErrors?: string[] }).__yaniErrors ?? [])
      .filter((message) => !message.includes("401 (Unauthorized)"));
    expect(errors).toEqual([]);
  });
});
