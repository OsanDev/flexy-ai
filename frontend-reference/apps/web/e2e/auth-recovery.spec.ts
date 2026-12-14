import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("**/api/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    const method = request.method();
    const json = (body: unknown, status = 200) => route.fulfill({
      status,
      contentType: "application/json",
      body: JSON.stringify(body),
    });

    if (path === "/api/auth/me" && method === "GET") {
      return json({ detail: "Not signed in" }, 401);
    }
    if (path === "/api/auth/password-reset/request" && method === "POST") {
      const body = request.postDataJSON() as { email?: string };
      expect(body.email).toBe("editor@example.com");
      return json({ message: "If an account matches that address, a recovery email will be sent." });
    }
    if (path === "/api/auth/password-reset/confirm" && method === "POST") {
      const body = request.postDataJSON() as { token?: string; password?: string };
      expect(body.token).toBe("reset-token-e2e");
      expect(body.password).toBe("new-safe-password-123");
      return json({ message: "Password updated." });
    }
    if (path === "/api/auth/verification/confirm" && method === "POST") {
      const body = request.postDataJSON() as { token?: string };
      expect(body.token).toBe("verify-token-e2e");
      return json({ message: "Email verified." });
    }
    return json({ detail: `Unhandled E2E API request: ${method} ${path}` }, 404);
  });
});

test("password reset request displays the generic confirmation", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Forgot password?" }).click();
  await page.getByLabel("Account email", { exact: true }).fill("editor@example.com");
  await page.getByRole("button", { name: "Send recovery email" }).click();

  await expect(page.getByRole("status")).toContainText(
    "If an account matches that address, a recovery email will be sent.",
  );
});

test("reset link opens the new-password form and consumes the token", async ({ page }) => {
  await page.goto("/?reset_password=reset-token-e2e");

  await expect(page.getByRole("heading", { name: "Choose a new password" })).toBeVisible();
  await expect(page).not.toHaveURL(/reset_password=/);
  await page.getByLabel("New password", { exact: true }).fill("new-safe-password-123");
  await page.getByLabel("Confirm new password", { exact: true }).fill("new-safe-password-123");
  await page.getByRole("button", { name: "Update password" }).click();

  await expect(page.getByRole("status")).toContainText("Password updated.");
});

test("verification link confirms the address and removes its token from the URL", async ({ page }) => {
  await page.goto("/?verify_email=verify-token-e2e");

  await expect(page.getByRole("status")).toContainText("Your email address is verified.");
  await expect(page).not.toHaveURL(/verify_email=/);
});
