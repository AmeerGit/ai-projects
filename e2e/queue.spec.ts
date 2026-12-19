import { expect, test } from "@playwright/test";

test.describe.configure({ mode: "serial" });

test("the queue shows 25 waiting claims", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("link", { name: /^CLM-/ })).toHaveCount(25);
  await expect(page.getByText("Waiting", { exact: true })).toHaveCount(25);
});

test("a claim opens in full and the link goes back to the queue", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("link", { name: "CLM-1001" }).click();
  await expect(page.getByText("My flight home from Rome")).toBeVisible();
  await expect(page.getByText("No decision yet.")).toBeVisible();
  await page.getByRole("link", { name: "Back to the queue" }).click();
  await expect(page.getByRole("link", { name: /^CLM-/ })).toHaveCount(25);
});

test("a decided claim shows its decision, reasons and payment", async ({
  page,
  request,
}) => {
  await request.post("/api/claims/CLM-1002/start");
  await request.post("/api/claims/CLM-1002/decision", {
    data: {
      decision: "approve",
      payout: 420,
      reasons: "The delay is covered.",
      policy_section: "Section 3. Trip Delay",
    },
  });
  await request.post("/api/claims/CLM-1002/payment", {
    data: { amount: 420 },
  });
  await page.goto("/#/claims/CLM-1002");
  await expect(page.getByText("The delay is covered.")).toBeVisible();
  await expect(page.getByText("Section 3. Trip Delay")).toBeVisible();
  await expect(page.getByText("Paid $420.00")).toBeVisible();
  await expect(page.getByText("Decided", { exact: true })).toBeVisible();
});
