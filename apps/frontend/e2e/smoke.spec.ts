/**
 * Crucible E2E smoke tests.
 *
 * Requires:
 *   - Backend running on localhost:8000
 *   - Frontend running on localhost:3001  (or PLAYWRIGHT_BASE_URL)
 *
 * Run:  npx playwright test  (from apps/frontend/)
 */

import { test, expect, type Page, type Request } from "@playwright/test";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

async function goto(page: Page, path: string) {
  await page.goto(path, { waitUntil: "networkidle" });
}

// ---------------------------------------------------------------------------
// Page load smoke tests
// ---------------------------------------------------------------------------

test.describe("Dashboard", () => {
  test("loads and shows service status", async ({ page }) => {
    await goto(page, "/");
    await expect(page).toHaveTitle(/Crucible/i);
    // The dashboard always renders a service status section
    await expect(page.getByText(/service|status|backend/i).first()).toBeVisible();
  });

  test("shows quick action links", async ({ page }) => {
    await goto(page, "/");
    // Should have a link to start a new run
    const newRunLink = page.locator("a[href*='runs/new']");
    await expect(newRunLink.first()).toBeVisible();
  });
});

test.describe("CVE Browser", () => {
  test("loads CVE browser page", async ({ page }) => {
    await goto(page, "/cves/");
    await expect(page.getByRole("heading", { name: /cve/i })).toBeVisible();
  });

  test("shows search / filter controls", async ({ page }) => {
    await goto(page, "/cves/");
    // Should have some kind of search input or filter
    const filterControl = page
      .locator("input[type='text'], input[type='search'], select")
      .first();
    await expect(filterControl).toBeVisible();
  });
});

test.describe("Runs List", () => {
  test("loads runs page", async ({ page }) => {
    await goto(page, "/runs/");
    await expect(page.getByRole("heading", { name: /runs?/i }).first()).toBeVisible();
  });

  test("shows New Run button", async ({ page }) => {
    await goto(page, "/runs/");
    const newBtn = page.locator("a[href*='runs/new']");
    await expect(newBtn.first()).toBeVisible();
  });
});

test.describe("Benchmarks", () => {
  test("loads benchmarks page", async ({ page }) => {
    await goto(page, "/benchmarks/");
    await expect(
      page.getByRole("heading", { name: /benchmark/i }).first()
    ).toBeVisible();
  });
});

test.describe("History", () => {
  test("loads history page", async ({ page }) => {
    await goto(page, "/history/");
    await expect(
      page.getByRole("heading", { name: /history/i })
    ).toBeVisible();
  });

  test("shows comparison UI elements", async ({ page }) => {
    await goto(page, "/history/");
    // History page renders a list or empty state — either is acceptable
    await expect(page.locator("body")).not.toBeEmpty();
    // The page should have some structured content (headings, buttons, or divs)
    await expect(page.locator("h1, h2, button, [role='button']").first()).toBeVisible();
  });
});

// ---------------------------------------------------------------------------
// New Run form — structure tests
// ---------------------------------------------------------------------------

test.describe("New Run Form", () => {
  test.beforeEach(async ({ page }) => {
    await goto(page, "/runs/new/");
  });

  test("renders page heading", async ({ page }) => {
    await expect(
      page.getByRole("heading", { name: /new analysis run/i })
    ).toBeVisible();
  });

  test("renders all 6 numbered sections", async ({ page }) => {
    // Step circles 1–6
    for (let i = 1; i <= 6; i++) {
      await expect(page.locator(`text="${i}"`).first()).toBeVisible();
    }
  });

  test("shows Target section with source type switcher", async ({ page }) => {
    await expect(page.getByText("Target").first()).toBeVisible();
    // The switcher buttons — use role to be specific
    await expect(page.getByRole("button", { name: "Git Repository" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Upload Files" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Live URL" })).toBeVisible();
  });

  test("shows Analysis Method section with scan mode dropdown", async ({
    page,
  }) => {
    await expect(page.getByText("Analysis Method")).toBeVisible();
    const scanModeSelect = page.locator("select").first();
    await expect(scanModeSelect).toBeVisible();
  });

  test("shows Scope section with severity filter toggles", async ({ page }) => {
    await expect(page.getByText("Scope").first()).toBeVisible();
    // Severity toggles are buttons
    await expect(page.getByRole("button", { name: "CRITICAL" })).toBeVisible();
    await expect(page.getByRole("button", { name: "HIGH" })).toBeVisible();
    await expect(page.getByRole("button", { name: "MEDIUM" })).toBeVisible();
    await expect(page.getByRole("button", { name: "LOW" })).toBeVisible();
  });

  test("shows Loop Control section with sliders", async ({ page }) => {
    await expect(page.getByText("Loop Control")).toBeVisible();
    await expect(page.getByText(/max iterations/i).first()).toBeVisible();
    await expect(page.getByText(/quiet iterations|convergence/i).first()).toBeVisible();
    await expect(page.getByText("Time limit")).toBeVisible();
  });

  test("shows Agents section with Red Team and CISO blocks", async ({
    page,
  }) => {
    await expect(page.getByRole("heading", { name: "Agents" })).toBeVisible();
    await expect(page.getByText("Red Team Agent")).toBeVisible();
    await expect(page.getByText("CISO Agent")).toBeVisible();
  });

  test("shows Interaction Mode section with radio options", async ({ page }) => {
    await expect(page.getByText("Interaction Mode")).toBeVisible();
    await expect(page.getByText("Autonomous")).toBeVisible();
    await expect(page.getByText("Interactive")).toBeVisible();
    await expect(page.getByText("Supervised")).toBeVisible();
  });

  test("shows Start Analysis submit button", async ({ page }) => {
    await expect(
      page.getByRole("button", { name: /start analysis/i })
    ).toBeVisible();
  });

  // -------------------------------------------------------------------------
  // Conditional field behavior
  // -------------------------------------------------------------------------

  test("selecting Git Repository shows repo URL input", async ({ page }) => {
    // Git Repository is default — should already show URL field
    const urlInput = page.locator("input[placeholder*='github.com']");
    await expect(urlInput).toBeVisible();
  });

  test("switching to Upload Files shows upload zone", async ({ page }) => {
    await page.getByText("Upload Files").click();
    await expect(page.getByText(/drop a zip/i)).toBeVisible();
  });

  test("switching to Live URL shows target URL input", async ({ page }) => {
    await page.getByText("Live URL").click();
    const urlInput = page.locator("input[placeholder*='https://app']");
    await expect(urlInput).toBeVisible();
  });

  test("selecting Dynamic Only scan mode with non-live source shows warning", async ({
    page,
  }) => {
    // Source is Git (default), switch scan mode to dynamic only
    const scanSelect = page.locator("select").first();
    await scanSelect.selectOption("dynamic_only");
    await expect(page.getByText(/dynamic scanning requires/i)).toBeVisible();
  });

  test("scan mode dropdown updates inline description", async ({ page }) => {
    const scanSelect = page.locator("select").first();

    // Default is static_only
    await expect(page.getByText(/analyzes source files without running/i)).toBeVisible();

    // Switch to static + dynamic
    await scanSelect.selectOption("static_dynamic");
    await expect(page.getByText(/combines code analysis with live runtime/i)).toBeVisible();

    // Switch to dynamic_only
    await scanSelect.selectOption("dynamic_only");
    await expect(page.getByText(/skips code analysis/i)).toBeVisible();
  });

  // -------------------------------------------------------------------------
  // Agent provider → model cascade
  // -------------------------------------------------------------------------

  test("changing Red Team provider updates model dropdown options", async ({
    page,
  }) => {
    // Select ordering on page: [0]=scan_mode, [1]=red_team_provider, [2]=red_team_model, [3]=ciso_provider, [4]=ciso_model
    const allSelects = page.locator("select");
    const providerSelect = allSelects.nth(1);

    // Switch to Mistral — verifies provider options exist
    await providerSelect.selectOption("mistral");
    const modelSelect = allSelects.nth(2);
    const options = await modelSelect.locator("option").allTextContents();
    expect(options.some((o) => o.includes("devstral") || o.includes("mistral"))).toBe(true);

    // Switch to OpenAI
    await providerSelect.selectOption("openai");
    const optionsOai = await modelSelect.locator("option").allTextContents();
    expect(optionsOai.some((o) => o.includes("gpt"))).toBe(true);
  });

  test("selecting Custom provider shows free-text model and base URL fields", async ({
    page,
  }) => {
    // Red Team provider is the 2nd select on the page (index 1)
    const providerSelect = page.locator("select").nth(1);
    await providerSelect.selectOption("custom");
    // Custom provider shows a text input for base URL
    await expect(page.getByPlaceholder(/localhost:11434/)).toBeVisible();
  });

  // -------------------------------------------------------------------------
  // Validation
  // -------------------------------------------------------------------------

  test("submitting with empty git URL shows validation error toast", async ({
    page,
  }) => {
    // Wait for the submit button to be interactive (React fully hydrated)
    const submitBtn = page.getByRole("button", { name: /start analysis/i });
    await submitBtn.waitFor({ state: "visible" });
    // Small pause to ensure all event handlers are attached post-hydration
    await page.waitForTimeout(300);

    await submitBtn.click();

    // Wait for the validation error text to appear anywhere in the DOM
    // (Sonner renders toasts into a portal appended to document.body)
    await page.waitForFunction(
      () => document.body.innerText.toLowerCase().includes("required"),
      { timeout: 8000 }
    );
  });

  test("submit button is disabled when dynamic scan mode requires URL", async ({
    page,
  }) => {
    const scanSelect = page.locator("select").first();
    await scanSelect.selectOption("dynamic_only");

    const submitBtn = page.getByRole("button", { name: /start analysis/i });
    await expect(submitBtn).toBeDisabled();
  });

  // -------------------------------------------------------------------------
  // API request shape (intercept network call)
  // -------------------------------------------------------------------------

  test("valid submission sends correct nested API body shape", async ({
    page,
  }) => {
    // Fill in a valid git URL
    const urlInput = page.locator("input[placeholder*='github.com']");
    await urlInput.fill("https://github.com/example/testrepo");

    // Intercept the POST request
    let capturedBody: Record<string, unknown> | null = null;
    page.on("request", (req: Request) => {
      if (req.url().includes("/api/v1/runs") && req.method() === "POST") {
        try {
          capturedBody = JSON.parse(req.postData() ?? "{}");
        } catch {
          // ignore
        }
      }
    });

    // Submit (the backend may or may not be running — we just check the shape)
    await page.getByRole("button", { name: /start analysis/i }).click();

    // Wait briefly for the request to fire
    await page.waitForTimeout(1000);

    // Verify request body has the correct nested shape
    expect(capturedBody).not.toBeNull();
    expect(capturedBody).toHaveProperty("config");
    const config = capturedBody!.config as Record<string, unknown>;
    expect(config).toHaveProperty("red_team");
    expect(config).toHaveProperty("ciso");
    const redTeam = config.red_team as Record<string, unknown>;
    expect(redTeam).toHaveProperty("provider");
    expect(redTeam).toHaveProperty("model");
    // Must NOT have the old flat fields
    expect(config).not.toHaveProperty("red_team_provider");
    expect(config).not.toHaveProperty("red_team_model");
    expect(config).not.toHaveProperty("ciso_provider");
    expect(config).not.toHaveProperty("ciso_model");
  });
});
