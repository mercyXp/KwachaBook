import { expect, test } from "@playwright/test";

test("landing is an honest prototype", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("landing-prototype")).toContainText("not an official", { ignoreCase: true });
  await expect(page.getByRole("heading", { name: "AI bookkeeping on any phone." })).toBeVisible();
  await expect(page.getByText("Speak • Track • Grow").first()).toBeVisible();
  await expect(page.getByRole("img", { name: /KwachaBook/ }).first()).toBeVisible();
});

test("theme toggle remembers light mode", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.getByTestId("theme-toggle").click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await expect(page.getByTestId("theme-toggle")).toContainText("Dark mode");
  await expect(page.locator("body")).toHaveCSS("background-color", "rgb(255, 255, 255)");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await expect(page.locator("body")).toHaveCSS("background-color", "rgb(255, 255, 255)");
});

test("trader can sign in and read ledger numbers", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-trader").click();
  await expect(page.getByTestId("dash-name")).toContainText("Vegetable");
  await expect(page.getByTestId("dash-today")).toContainText("K");
  await expect(page.getByTestId("dash-score")).toBeVisible();
});

test("USSD records a sale and SMS parses mixed text", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-trader").click();
  await expect(page.getByTestId("dash-name")).toBeVisible();
  await page.goto("/ussd");
  await page.getByTestId("ussd-dial").click();
  await expect(page.getByTestId("ussd-screen")).toContainText("1 Sale");
  await page.getByTestId("ussd-input").fill("1");
  await page.getByTestId("ussd-send").click();
  await expect(page.getByTestId("ussd-screen")).toContainText("Amount");
  await page.getByTestId("ussd-input").fill("75");
  await page.getByTestId("ussd-send").click();
  await expect(page.getByTestId("ussd-screen")).toContainText("Item name");
  await page.getByTestId("ussd-input").fill("okra");
  await page.getByTestId("ussd-send").click();
  await expect(page.getByTestId("ussd-screen")).toContainText("1 Yes");
  await page.getByTestId("ussd-input").fill("1");
  await page.getByTestId("ussd-send").click();
  await expect(page.getByTestId("ussd-screen")).toContainText("Saved");
  await expect(page.getByTestId("ussd-screen")).toContainText("okra");

  await page.goto("/sms");
  await page.getByTestId("sms-body").fill("ndagula airtime 20");
  await page.getByTestId("sms-send").click();
  await expect(page.getByTestId("sms-thread")).toContainText("airtime");
});

test("offline backup runs the Mwila demo without the API", async ({ page }) => {
  await page.route("**/api/**", (route) => route.abort());
  await page.goto("/demo");
  await page.getByTestId("offline-switch").click();
  await page.getByTestId("demo-run").click();
  await expect(page.getByText("up because you recorded 26 of 30 days")).toBeVisible();
  await expect(page.getByText("ZM-SIM-OFFLINE")).toBeVisible();
  await page.reload();
  await expect(page.getByText("up because you recorded 26 of 30 days")).toBeVisible();
  await page.getByTestId("offline-reset").click();
  await expect(page.getByText("up because you recorded 26 of 30 days")).toHaveCount(0);
});

test("Mwila demo runs end to end", async ({ page }) => {
  await page.goto("/demo");
  await page.getByTestId("demo-run").click();
  await expect(page.getByTestId("demo-result")).toBeVisible();
  await expect(page.getByText("up because you recorded 26 of 30 days")).toBeVisible();
  await expect(page.getByText(/ZM-SIM-/)).toBeVisible();
  await expect(page.getByText("Mwila Phiri")).toBeVisible();
});
