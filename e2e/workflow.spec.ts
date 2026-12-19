import { expect, test } from "@playwright/test";

test.describe.configure({ mode: "serial" });

test("steps appear in order without a reload", async ({ page, request }) => {
  await request.post("/api/claims/CLM-1003/start");
  await page.goto("/#/claims/CLM-1003");
  await expect(page.getByText("In progress", { exact: true })).toBeVisible();
  await expect(page.getByText("No steps yet.")).toBeVisible();
  await request.post("/api/claims/CLM-1003/steps", {
    data: { kind: "tool_call", content: "get_claim(first)" },
  });
  await expect(page.getByText("get_claim(first)")).toBeVisible();
  await request.post("/api/claims/CLM-1003/steps", {
    data: { kind: "message", content: "second step" },
  });
  const steps = page.locator(".steps li");
  await expect(steps).toHaveCount(2);
  await expect(steps.nth(0)).toContainText("get_claim(first)");
  await expect(steps.nth(1)).toContainText("second step");
});

test("a payout over the limit waits for sign-off, then is paid", async ({
  page,
  request,
}) => {
  await request.post("/api/claims/CLM-1004/start");
  await request.post("/api/claims/CLM-1004/decision", {
    data: {
      decision: "approve",
      payout: 1800,
      reasons: "Covered in full.",
      policy_section: "Section 5. Baggage",
    },
  });
  const blocked = await request.post("/api/claims/CLM-1004/payment", {
    data: { amount: 1800 },
  });
  expect(blocked.status()).toBe(403);

  await page.goto("/#/claims/CLM-1004");
  await expect(
    page.getByText("Waiting for sign-off", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText(/^Paid /)).toHaveCount(0);

  await page.getByLabel("Handler").selectOption({ label: "Dana Whitfield" });
  await page.getByRole("button", { name: "Sign off and pay" }).click();
  await expect(page.getByText("Decided", { exact: true })).toBeVisible();
  await expect(page.getByText(/Paid \$1,800\.00/)).toBeVisible();
  await expect(page.getByText(/signed off by HND-01/)).toBeVisible();
});

test("the instructions are shown and cannot be edited", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Instructions" }).click();
  await expect(page.getByText("You are the UnderCover Agent")).toBeVisible();
  await expect(page.getByRole("textbox")).toHaveCount(0);
});
