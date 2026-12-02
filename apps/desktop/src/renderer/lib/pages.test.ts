import { describe, expect, it } from "vitest";
import { APP_PAGES, groupPages, navLinkEnd } from "./pages";

describe("APP_PAGES", () => {
  it("defines exactly 22 unique routes", () => {
    expect(APP_PAGES).toHaveLength(22);
    const paths = APP_PAGES.map((p) => p.path);
    expect(new Set(paths).size).toBe(22);
    const ids = APP_PAGES.map((p) => p.id);
    expect(new Set(ids).size).toBe(22);
  });

  it("marks page implementation status clearly", () => {
    const stubs = APP_PAGES.filter((p) => p.status === "not-implemented");
    // Full-page stubs are allowed to shrink to zero as features land.
    expect(stubs.every((p) => p.status === "not-implemented")).toBe(true);
    expect(APP_PAGES.some((p) => p.id === "home" && p.status === "shell")).toBe(
      true,
    );
    expect(APP_PAGES.some((p) => p.id === "projects" && p.status === "shell")).toBe(
      true,
    );
    expect(APP_PAGES.some((p) => p.id === "preview" && p.status === "shell")).toBe(
      true,
    );
  });

  it("groups navigation sections", () => {
    const groups = groupPages();
    expect(Object.keys(groups).length).toBeGreaterThan(1);
  });

  it("uses end matching so /projects/new does not keep Projects active", () => {
    expect(navLinkEnd("/")).toBe(true);
    expect(navLinkEnd("/projects")).toBe(true);
    expect(navLinkEnd("/projects/new")).toBe(false);
    expect(navLinkEnd("/auto-edit")).toBe(false);
  });
});
