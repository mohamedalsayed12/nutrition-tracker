import { afterEach, describe, expect, it, vi } from "vitest"
import { saveDay } from "./reports.ts"

afterEach(() => {
  vi.unstubAllGlobals()
})

describe("saveDay", () => {
  it("sends the timezone so the server checks the same 24 hours as the daily report", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ date: "2026-10-20", saved: true }), {
      status: 200, headers: { "Content-Type": "application/json" },
    }))
    vi.stubGlobal("fetch", fetchMock)
    await saveDay("2026-10-20", "Asia/Bahrain")
    const url = String((fetchMock.mock.calls[0] as unknown[])[0])
    expect(url).toContain("/api/v1/days/2026-10-20/save?")
    expect(new URL(url, "http://localhost").searchParams.get("timezone")).toBe("Asia/Bahrain")
  })
})
