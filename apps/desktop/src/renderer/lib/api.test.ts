import { afterEach, describe, expect, it, vi } from "vitest";
import { createProject, fetchJson } from "./api";

describe("fetchJson", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("maps network failures to an actionable error (Failed to fetch)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("Failed to fetch")),
    );
    await expect(fetchJson("/projects")).rejects.toThrow(
      /Failed to fetch \(http:\/\/127\.0\.0\.1:8787\/projects\).*local API running/i,
    );
  });

  it("uses Windows recovery copy when platform is win32", async () => {
    vi.stubGlobal("window", {
      avsp: { platform: "win32", apiBaseUrl: "http://127.0.0.1:8787" },
    });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("Failed to fetch")),
    );
    await expect(fetchJson("/projects")).rejects.toThrow(
      /windows-nsis-installer|dev-api\.ps1/i,
    );
  });

  it("omits Content-Type on GET to avoid unnecessary CORS preflight", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status: "ok" }),
    });
    vi.stubGlobal("fetch", fetchMock);
    await fetchJson("/health");
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    const headers = new Headers(init.headers);
    expect(headers.get("Accept")).toBe("application/json");
    expect(headers.get("Content-Type")).toBeNull();
  });

  it("sets JSON Content-Type for POST bodies", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        project: {
          id: "prj_test",
          name: "TREWQ",
          status: "draft",
          root_path: null,
          created_at: "",
          updated_at: "",
        },
      }),
    });
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("localStorage", {
      getItem: () => null,
      setItem: vi.fn(),
      removeItem: vi.fn(),
      clear: vi.fn(),
      key: () => null,
      length: 0,
    });
    const project = await createProject("TREWQ");
    expect(project.name).toBe("TREWQ");
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    const headers = new Headers(init.headers);
    expect(init.method).toBe("POST");
    expect(headers.get("Content-Type")).toBe("application/json");
    expect(init.body).toBe(JSON.stringify({ name: "TREWQ" }));
  });
});
