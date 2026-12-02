const { test } = require("node:test")
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const { chromium } = require("playwright")

const web = process.env.INTAKE_WEB_URL || "http://localhost:5173"
const api = process.env.INTAKE_API_URL || "http://localhost:8000"
const screenshots =
  process.env.INTAKE_SCREENSHOTS_DIR || path.resolve(__dirname, "../../docs/screenshots")
const chromiumPath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE
const ids = {
  northstar: "00000000-0000-4000-8000-000000000101",
  brightline: "00000000-0000-4000-8000-000000000102",
  riverton: "00000000-0000-4000-8000-000000000104",
}

async function signIn(page, account) {
  await page.goto(`${web}/login`)
  await page.getByRole("button", { name: account }).click()
  await page.getByRole("button", { name: "Sign in", exact: true }).click()
  await page.waitForURL(account === "Use reviewer account" ? "**/review" : "**/applications")
}

test("running screens, mobile layout, and authorization boundaries", async () => {
  const browser = await chromium.launch({
    headless: true,
    ...(chromiumPath ? { executablePath: chromiumPath } : {}),
  })
  fs.mkdirSync(screenshots, { recursive: true })
  try {
    const reviewer = await browser.newContext({ viewport: { width: 1280, height: 900 } })
    const page = await reviewer.newPage()
    const errors = []
    page.on("pageerror", (error) => errors.push(error.message))
    await signIn(page, "Use reviewer account")
    await page.getByRole("heading", { name: "Review queue" }).waitFor()
    await page.locator(".dashboard-summary button").filter({ hasText: "In review" }).click()
    await page.waitForURL("**/review?status=in_review")
    await page.waitForFunction(() => document.querySelectorAll("tbody tr").length === 4)
    await page.screenshot({
      path: path.join(screenshots, "review-queue-desktop.png"),
      fullPage: true,
    })
    await page.goto(`${web}/applications/${ids.riverton}`)
    await page.getByRole("heading", { name: "Documents and evidence" }).waitFor()
    await page
      .getByText("Registration numbers differ between application and invoice")
      .first()
      .waitFor()
    await page.getByText("Complete these checks before approval:").waitFor()
    await page.getByText("Loading documents…").waitFor({ state: "hidden" })
    await page.getByText("Loading decisions…").waitFor({ state: "hidden" })
    await page.getByText("Loading activity…").waitFor({ state: "hidden" })
    const documentId = (
      await (await reviewer.request.get(`${api}/applications/${ids.northstar}/documents`)).json()
    )[0].id
    await page.screenshot({
      path: path.join(screenshots, "review-evidence-desktop.png"),
      fullPage: true,
    })
    await page.goto(`${web}/policies`)
    await page.getByRole("heading", { name: "Policy library" }).waitFor()
    await page.getByText("8 of 8 indexed").waitFor()
    await page.screenshot({
      path: path.join(screenshots, "policy-library-desktop.png"),
      fullPage: true,
    })
    await page.setViewportSize({ width: 375, height: 812 })
    await page.goto(`${web}/applications/${ids.riverton}`)
    await page.getByRole("heading", { name: "Documents and evidence" }).waitFor()
    await page.getByText("Complete these checks before approval:").waitFor()
    await page.getByText("Loading documents…").waitFor({ state: "hidden" })
    await page.getByText("Loading decisions…").waitFor({ state: "hidden" })
    await page.getByText("Loading comments…").waitFor({ state: "hidden" })
    await page.getByText("Loading activity…").waitFor({ state: "hidden" })
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth > innerWidth),
      false,
    )
    await page.screenshot({ path: path.join(screenshots, "review-mobile.png"), fullPage: true })
    assert.deepEqual(errors, [])

    const client = await browser.newContext({ viewport: { width: 375, height: 812 } })
    const clientPage = await client.newPage()
    clientPage.on("pageerror", (error) => errors.push(error.message))
    await signIn(clientPage, "Use Morgan’s client account")
    await clientPage.goto(`${web}/applications/${ids.brightline}`)
    await clientPage.getByRole("heading", { name: "Documents and evidence" }).waitFor()
    await clientPage.getByText("brightline-invoice-replacement.txt").waitFor()
    await clientPage.getByText("Loading decisions…").waitFor({ state: "hidden" })
    await clientPage.getByText("Loading comments…").waitFor({ state: "hidden" })
    await clientPage.getByText("Loading activity…").waitFor({ state: "hidden" })
    await clientPage.screenshot({
      path: path.join(screenshots, "client-mobile.png"),
      fullPage: true,
    })
    assert.equal(
      await clientPage.evaluate(() => document.documentElement.scrollWidth > innerWidth),
      false,
    )
    assert.equal((await client.request.get(`${api}/applications/${ids.northstar}`)).status(), 404)
    assert.equal(
      (await client.request.get(`${api}/documents/${documentId}/download`)).status(),
      404,
    )
    assert.equal(
      (
        await client.request.get(
          `${api}/evidence/search?q=invoice&scope=documents&application_id=${ids.northstar}`,
        )
      ).status(),
      404,
    )
    assert.equal(
      (await client.request.get(`${api}/applications/${ids.northstar}/activity`)).status(),
      404,
    )
    assert.deepEqual(errors, [])
  } finally {
    await browser.close()
  }
})

test("client correction and reviewer approval through the browser", async () => {
  const browser = await chromium.launch({
    headless: true,
    ...(chromiumPath ? { executablePath: chromiumPath } : {}),
  })
  try {
    const client = await browser.newContext()
    const clientPage = await client.newPage()
    const errors = []
    clientPage.on("pageerror", (error) => errors.push(error.message))
    await signIn(clientPage, "Use Alex’s client account")
    await clientPage.getByRole("link", { name: "New application" }).first().click()
    const name = `Cobalt Demo Labs ${Date.now()} Ltd`
    for (const [label, value] of Object.entries({
      "Company name": name,
      "Company registration number": "CD-49021",
      "Contact name": "Alex Rowan",
      "Contact email": "alex@northstar.example.test",
      "Requested service": "Portfolio verification",
      "Short service description": "A fictional client correction and approval check.",
    })) {
      await clientPage.getByLabel(label, { exact: false }).first().fill(value)
    }
    await clientPage.getByRole("button", { name: "Save draft" }).click()
    await clientPage.waitForURL(/\/applications\/[0-9a-f-]{36}$/)
    const applicationUrl = clientPage.url()
    const upload = async (content, type) => {
      const previousVersion = Number(
        (await clientPage.locator(".detail-card .card-heading span").innerText()).split(" ")[1],
      )
      await clientPage.getByRole("combobox", { name: "Document type" }).selectOption(type)
      await clientPage.locator("#document-file").setInputFiles({
        name: `${type}.txt`,
        mimeType: "text/plain",
        buffer: Buffer.from(content),
      })
      await clientPage.getByRole("button", { name: "Upload document" }).click()
      await clientPage
        .locator(".detail-card .card-heading span")
        .filter({ hasText: `Version ${previousVersion + 1}` })
        .waitFor()
      const item = clientPage
        .locator(".document-item")
        .filter({ hasText: type === "invoice" ? "Invoice" : "Company details" })
      await item
        .getByText(`Version ${type === "invoice" && previousVersion > 5 ? 2 : 1}`, { exact: false })
        .waitFor()
      await item.getByText("completed", { exact: true }).waitFor({ timeout: 30000 })
    }
    await upload(`Company Name: ${name}\nRegistration Number: CD-49021`, "company_details")
    await upload(
      `Invoice Number: CD-INV-001\nCompany Name: ${name}\nRegistration Number: CD-49021`,
      "invoice",
    )
    await clientPage.getByRole("button", { name: "Submit application" }).click()
    await clientPage.getByText("Submitted", { exact: true }).first().waitFor()

    const reviewer = await browser.newContext()
    const reviewerPage = await reviewer.newPage()
    reviewerPage.on("pageerror", (error) => errors.push(error.message))
    await signIn(reviewerPage, "Use reviewer account")
    await reviewerPage.goto(applicationUrl)
    await reviewerPage.getByRole("button", { name: "Begin review" }).click()
    await reviewerPage.getByRole("button", { name: "Approve application" }).waitFor()
    await reviewerPage
      .getByRole("textbox", { name: "Reason to request changes" })
      .fill("Please supply a refreshed invoice for the final review.")
    await reviewerPage.getByRole("button", { name: "Propose request" }).click()
    await reviewerPage.getByRole("button", { name: "Approve proposed action" }).click()
    await reviewerPage.getByText("Changes requested", { exact: true }).first().waitFor()

    await clientPage.reload()
    await clientPage.getByRole("button", { name: "Resubmit application" }).waitFor()
    await upload(
      `Invoice Number: CD-INV-002\nCompany Name: ${name}\nRegistration Number: CD-49021`,
      "invoice",
    )
    await clientPage.getByRole("button", { name: "Resubmit application" }).click()
    await clientPage.getByText("Submitted", { exact: true }).first().waitFor()
    await reviewerPage.reload()
    await reviewerPage.getByRole("button", { name: "Begin review" }).click()
    await reviewerPage.getByRole("button", { name: "Approve application" }).click()
    await reviewerPage.getByText("Approved", { exact: true }).first().waitFor()
    await clientPage.reload()
    await clientPage.getByText("Approved", { exact: true }).first().waitFor()
    await clientPage.getByText("Version 2", { exact: false }).first().waitFor()
    assert.deepEqual(errors, [])
  } finally {
    await browser.close()
  }
})
