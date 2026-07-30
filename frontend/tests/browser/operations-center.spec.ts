import { expect, test } from "@playwright/test";

test.describe("Operations Center acceptance smoke", () => {
  test("supports authenticated operations navigation without page or console errors", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(`pageerror: ${error.message}`));
    page.on("console", (message) => {
      if (message.type() === "error") errors.push(`console: ${message.text()}`);
    });
    page.on("response", (response) => {
      if (response.status() >= 400) errors.push(`http ${response.status()}: ${response.url()}`);
    });

    const email = `operations-${Date.now()}@example.test`;
    await page.goto("/register");
    await page.getByLabel("Your name").fill("Operations Acceptance");
    await page.getByLabel("Email address").fill(email);
    await page.getByLabel("Password").fill("Operations-test-password");
    await page.getByRole("button", { name: "Create account" }).click();
    await page.waitForURL(/\/$/u);
    await page.goto("/operations");
    await expect(page.getByRole("heading", { name: "Operations Center" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Environments" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Releases" })).toBeVisible();
    const dimensions = await page.evaluate(() => ({
      width: document.documentElement.clientWidth,
      scrollWidth: document.documentElement.scrollWidth,
    }));
    expect(dimensions.scrollWidth).toBeLessThanOrEqual(dimensions.width);
    expect(errors).toEqual([]);
  });
});
