import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { RESEARCH_NAV } from "@/config/researchMode";

if (!window.matchMedia) {
  window.matchMedia = ((q: string) => ({
    matches: false, media: q, onchange: null, addListener() {}, removeListener() {},
    addEventListener() {}, removeEventListener() {}, dispatchEvent: () => false,
  })) as unknown as typeof window.matchMedia;
}

const auth = vi.hoisted(() => ({ isAuthenticated: false, isAdmin: false }));
vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => auth }));

import ResearchHomePage from "./ResearchHomePage";

const ALL = [...RESEARCH_NAV.flatMap((g) => g.children.map((c) => c.key)), "/gia-pha"];
const renderPage = (enabled: readonly string[] = ALL) => render(<MemoryRouter><ResearchHomePage enabled={enabled} /></MemoryRouter>);

describe("ResearchHomePage", () => {
  it("chưa bật tính năng nào thì trang trống", () => {
    const { container } = renderPage([]);
    expect(container).toBeEmptyDOMElement();
  });

  it("chỉ hiện thẻ của tính năng đang bật", () => {
    renderPage(["/nghien-cuu/tien-do"]);
    expect(screen.getByText("Tiến độ")).toBeInTheDocument();
    expect(screen.queryByText("Soát nhãn LLM")).toBeNull();
    expect(screen.queryByText("Gia phả công khai")).toBeNull();
  });

  it("bật hết thì có thẻ dẫn tới mọi tính năng và gia phả công khai", () => {
    renderPage();
    for (const item of RESEARCH_NAV.flatMap((g) => g.children)) {
      expect(screen.getByText(item.label).closest("a")).toHaveAttribute("href", item.key);
    }
    expect(screen.getByText("Gia phả công khai").closest("a")).toHaveAttribute("href", "/gia-pha");
  });

  it("khách thấy nút đăng nhập và nhãn cần admin", () => {
    auth.isAuthenticated = false;
    auth.isAdmin = false;
    renderPage();
    expect(screen.getByRole("button", { name: /Đăng nhập/ })).toBeInTheDocument();
    expect(screen.getByText("cần admin")).toBeInTheDocument();
  });

  it("admin không thấy lời mời đăng nhập", () => {
    auth.isAuthenticated = true;
    auth.isAdmin = true;
    renderPage();
    expect(screen.queryByRole("button", { name: /Đăng nhập/ })).toBeNull();
    expect(screen.queryByText("cần admin")).toBeNull();
  });
});
