import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import "@/i18n";
import { ResearchGate } from "@/components/ResearchGate";
import { roleHomePath } from "@/config/coreNav";
import {
  DOI_SOAT_OCR,
  RESEARCH_ENABLED,
  RESEARCH_HOME,
  RESEARCH_NAV,
  RESEARCH_START,
  isResearchPath,
  researchLanding,
  researchMenu,
  researchMode,
  visibleResearchNav,
} from "@/config/researchMode";

type FakeAuth = { user: null; isAuthenticated: boolean; isAdmin: boolean; isLoading: boolean; logout: () => void };
let auth: FakeAuth = { user: null, isAuthenticated: false, isAdmin: false, isLoading: false, logout: () => {} };
vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => auth }));

const { default: RoleLayout } = await import("@/layouts/RoleLayout");

afterEach(() => {
  vi.unstubAllEnvs();
  auth = { ...auth, isAuthenticated: false, isAdmin: false };
});

const renderGate = (path: string) =>
  render(
    <MemoryRouter initialEntries={[path]}>
      <ResearchGate>
        <Routes>
          <Route path={RESEARCH_START} element={<div>trang chủ nghiên cứu</div>} />
          <Route path="*" element={<div>trang khác</div>} />
        </Routes>
      </ResearchGate>
    </MemoryRouter>,
  );

describe("chế độ nghiên cứu", { timeout: 15000 }, () => {
  it("mặc định tắt, mọi trang mở như trước", () => {
    expect(researchMode()).toBe(false);
    renderGate("/admin/users");
    expect(screen.getByText("trang khác")).toBeInTheDocument();
  });

  it.each(["/", "/register", "/huong-dan", "/genealogy-extractor", "/user/profile", "/admin/users", "/gia-pha-x", "/gia-pha", "/nghien-cuu/tien-do", "/nghien-cuu/soat-llm"])(
    "đóng %s, chuyển về trang chủ nghiên cứu",
    (path) => {
      vi.stubEnv("VITE_RESEARCH_MODE", "1");
      renderGate(path);
      expect(screen.getByText("trang chủ nghiên cứu")).toBeInTheDocument();
    },
  );

  it("hiện tại chỉ bật Đối soát OCR: menu chung rỗng, trang chủ chuyển vào nó", () => {
    expect(RESEARCH_ENABLED).toEqual([DOI_SOAT_OCR]);
    expect(researchMenu()).toEqual([]);
    expect(researchLanding()).toBe(DOI_SOAT_OCR);
    expect(isResearchPath(`${DOI_SOAT_OCR}?bo=x`.split("?")[0])).toBe(true);
    expect(researchLanding([])).toBeNull();
  });

  it.each(["/login", "/nghien-cuu", "/nghien-cuu/"])("luôn giữ %s", (path) => {
    expect(isResearchPath(path)).toBe(true);
  });

  it("bật tính năng nào thì trang đó (và trang con) mở, menu chỉ hiện nó", () => {
    const enabled = ["/nghien-cuu/tien-do", "/gia-pha"];
    expect(["/nghien-cuu/tien-do", "/gia-pha/abc"].every((p) => isResearchPath(p, enabled))).toBe(true);
    expect(isResearchPath("/nghien-cuu/soat-llm", enabled)).toBe(false);
    expect(visibleResearchNav(enabled).map((g) => [g.label, g.children.map((c) => c.label)])).toEqual([["OCR · Dịch · Dóng", ["Tiến độ"]]]);
  });

  it("mỗi mục menu đều có đường dẫn riêng", () => {
    const keys = RESEARCH_NAV.flatMap((g) => g.children.map((c) => c.key));
    expect(new Set(keys).size).toBe(keys.length);
  });

  it("trang chủ của mọi vai trò là trang chủ nghiên cứu", () => {
    vi.stubEnv("VITE_RESEARCH_MODE", "1");
    expect([roleHomePath("guest"), roleHomePath("user"), roleHomePath("admin")]).toEqual(Array(3).fill(RESEARCH_START));
  });

  it.each([false, true])("web trống: menu rỗng, tên web dẫn về trang chủ, còn đăng nhập/đăng xuất (đã đăng nhập: %s)", (loggedIn) => {
    vi.stubEnv("VITE_RESEARCH_MODE", "1");
    auth = { ...auth, isAuthenticated: loggedIn, isAdmin: loggedIn };
    render(
      <MemoryRouter initialEntries={[RESEARCH_HOME]}>
        <Routes>
          <Route element={<RoleLayout />}>
            <Route path="*" element={<div>page</div>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );
    const labels = Array.from(document.querySelectorAll(".ant-menu-item, .ant-menu-submenu-title")).map((e) => e.textContent);
    expect(labels).toEqual([]);
    expect(screen.queryByText("Trang chủ")).toBeNull();
    expect(screen.queryByText("Public")).toBeNull();
    const home = screen.getAllByRole("link", { name: "HCMUS Gia Phả" });
    expect(home.length).toBeGreaterThanOrEqual(2); // sidebar + tiêu đề header
    home.forEach((a) => expect(a).toHaveAttribute("href", RESEARCH_START));
    expect(screen.queryByText("Đăng nhập") !== null).toBe(!loggedIn);
    expect(screen.queryByText("Đăng ký")).toBeNull();
    expect(screen.queryByText("Đăng xuất") !== null).toBe(loggedIn);
  });
});
