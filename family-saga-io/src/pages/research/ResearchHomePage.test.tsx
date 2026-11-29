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

const renderPage = () => render(<MemoryRouter><ResearchHomePage /></MemoryRouter>);

describe("ResearchHomePage", () => {
  it("có thẻ dẫn tới mọi tính năng trong menu và gia phả công khai", () => {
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
