import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { useState, type ReactNode } from "react";
import { MemoryRouter, useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { SidebarSlotContext, type SidebarSlot } from "@/layouts/sidebarSlot";
import type { OcrBook, OcrBookList } from "@/lib/ocrSoatApi";

if (!window.matchMedia) {
  window.matchMedia = ((q: string) => ({
    matches: false, media: q, onchange: null, addListener() {}, removeListener() {},
    addEventListener() {}, removeEventListener() {}, dispatchEvent: () => false,
  })) as unknown as typeof window.matchMedia;
}
if (typeof globalThis.ResizeObserver === "undefined") {
  globalThis.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
}

const auth = vi.hoisted(() => ({ isAuthenticated: false }));
vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => auth }));

const api = vi.hoisted(() => ({ getOcrBooks: vi.fn(), getOcrBook: vi.fn(), getOcrPage: vi.fn() }));
vi.mock("@/lib/ocrSoatApi", async (orig) => ({ ...(await orig<typeof import("@/lib/ocrSoatApi")>()), ...api }));

import DoiSoatOcrPage from "./DoiSoatOcrPage";

const SUM = { ho: null, dia_danh: "Quảng Nam", nien_dai: null, track: "1", nghi_ngo: 2, nguy_hiem: 1,
  trang_mot_nguon: 1, dong_mot_nguon: 8, nguon_mot_nguon: ["gemini_web_tool"] };
const LIST: OcrBookList = {
  co_du_lieu: true,
  bo: [
    { ...SUM, doc_id: "tq-1", ten: "Nguyễn thị gia phả", ten_han: "阮氏家譜", engines: ["deepseek", "paddle_v6"], so_trang: 2, so_dong: 20, lech: 3 },
  ],
};
const BOOK: OcrBook = {
  ...LIST.bo[0],
  tong_so_bo: 44,
  trang: [
    { page_id: "001", so_dong: 12, lech: 3, nghi_ngo: 2, nguy_hiem: 1, doi_chieu: true, nguon: ["deepseek", "paddle_v6"], co_dich: true },
    { page_id: "002", so_dong: 8, lech: 0, nghi_ngo: 0, nguy_hiem: 0, doi_chieu: false, nguon: ["gemini_web_tool"], co_dich: false },
  ],
};

/** Giả layout: hiện phụ đề và phần sidebar mà trang đưa vào. */
function FakeLayout({ children }: { children: ReactNode }) {
  const [slot, setSlot] = useState<SidebarSlot | null>(null);
  const loc = useLocation();
  return (
    <SidebarSlotContext.Provider value={setSlot}>
      <aside data-testid="sidebar">
        <p>{slot?.subtitle}</p>
        {slot?.extra}
      </aside>
      <output data-testid="url">{loc.search}</output>
      {children}
    </SidebarSlotContext.Provider>
  );
}

const renderPage = (url = "/nghien-cuu/doi-soat-ocr") =>
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[url]}>
        <FakeLayout>
          <DoiSoatOcrPage />
        </FakeLayout>
      </MemoryRouter>
    </QueryClientProvider>,
  );

describe("DoiSoatOcrPage", () => {
  beforeEach(() => {
    auth.isAuthenticated = false;
    api.getOcrBooks.mockReset().mockResolvedValue(LIST);
    api.getOcrBook.mockReset().mockResolvedValue(BOOK);
    api.getOcrPage.mockReset().mockResolvedValue({
      doc_id: "tq-1", ten: null, page_id: "001", doi_chieu: true, nguon: ["deepseek"], engines: ["deepseek"], vote_method: null,
      anh: null, ghi_chu: null, phien_am: null, dich_nghia: null,
      dong: [{ so: 1, han: "安", trang_thai: "chac_chan", n_agree: null, n_total: null, engines: { deepseek: "安" }, vi_tri_lech: [], phien_am: "an", dich: "yên" }],
    });
  });

  it("mặc định mở bộ đầu tiên, hiện số liệu tổng quan", async () => {
    renderPage();
    expect(await screen.findByRole("heading", { name: "tq-1 — Nguyễn thị gia phả" })).toBeInTheDocument();
    expect(api.getOcrBook).toHaveBeenCalledWith("tq-1");
    expect(screen.getByText("44")).toBeInTheDocument(); // tổng số bộ
    expect(screen.getByText("3 dòng")).toBeInTheDocument(); // dòng lệch
    expect(screen.getByText("Nghi ngờ 2 · Nguy hiểm 1 · + 8 dòng một nguồn (1 trang) chưa đối chiếu")).toBeInTheDocument();
    expect(screen.getByText("0/20 dòng")).toBeInTheDocument();
    expect(screen.getByText(/Đối chiếu DeepSeek \/ Paddle/)).toBeInTheDocument();
  });

  it("khách thấy dải Chỉ xem; đăng nhập rồi thì không", async () => {
    const { unmount } = renderPage();
    expect(await screen.findByText("Bạn đang ở chế độ Chỉ xem.")).toBeInTheDocument();
    unmount();
    auth.isAuthenticated = true;
    renderPage();
    await screen.findByRole("heading", { name: "tq-1 — Nguyễn thị gia phả" });
    expect(screen.queryByText("Bạn đang ở chế độ Chỉ xem.")).toBeNull();
  });

  it("đưa tên bộ và danh sách trang vào sidebar; bấm trang thì đổi URL", async () => {
    renderPage();
    const sidebar = await screen.findByTestId("sidebar");
    expect(await screen.findByText("Nguyễn thị gia phả · tq-1")).toBeInTheDocument();
    expect(screen.getByText("tq-1_p001")).toBeInTheDocument();
    expect(screen.getByText("3 lệch")).toBeInTheDocument();
    expect(screen.getByText("12 dòng · DeepSeek, Paddle")).toBeInTheDocument();
    expect(within(sidebar).getByText("1 nguồn")).toBeInTheDocument(); // trang một nguồn không ghi là khớp
    expect(screen.getByText("8 dòng · Gemini (web) · chưa đối chiếu")).toBeInTheDocument();
    expect(sidebar.querySelector('[aria-current="page"]')?.textContent).toContain("tq-1_p001");
    fireEvent.click(screen.getByText("tq-1_p002"));
    expect(screen.getByTestId("url").textContent).toContain("trang=002");
    expect(api.getOcrPage).toHaveBeenLastCalledWith("tq-1", "002");
  });

  it("bộ chỉ một nguồn thì nói rõ chưa đối chiếu được", async () => {
    api.getOcrBook.mockResolvedValue({ ...BOOK, engines: [] });
    renderPage();
    expect(await screen.findByText(/Chỉ có một nguồn OCR \(Gemini \(web\)\)/)).toBeInTheDocument();
  });

  it("máy chủ chưa có kho dữ liệu thì báo rõ", async () => {
    api.getOcrBooks.mockResolvedValue({ co_du_lieu: false, bo: [] });
    renderPage();
    expect(await screen.findByText("Chưa có dữ liệu OCR")).toBeInTheDocument();
  });
});
