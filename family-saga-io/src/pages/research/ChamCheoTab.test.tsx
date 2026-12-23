import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { BookDetail, ChamCheoResult } from "@/lib/doiChieuApi";

import ChamCheoTab from "./ChamCheoTab";

if (typeof globalThis.ResizeObserver === "undefined") {
  globalThis.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
}

const dung = { han_dung: true, loi_han: [], han_sua: "", viet_nhan: "dung", viet_sua: "", tron_y: true, tin_cay: "cao", ghi_chu: "", lo: "01", che_do: "Carbon", giam_khao: "gemini-web", co_loi: false };

const result: ChamCheoResult = {
  tong_ket: null,
  summary: {
    so_cap: 3, so_lo: 2, lo_gemini_xong: 1, gemini_cham: 2, gemini_bao_loi: 1, claude_cham: 0, cho_claude: 1,
    gan_trang_chac: 2, gan_trang_tay: 1, hang: null, kappa: null, giai_doan: "gemini_dang_cham",
  },
  rows: [
    { dong: 1, han: "始祖", viet: "Thủy tổ", trang: ["001"], chac: true, trang_tay: null, gemini: dung, claude: null, vong2: null, ket_qua: null },
    {
      dong: 2, han: "葉", viet: "Nghiệp", trang: ["001"], chac: false, trang_tay: "x",
      gemini: { ...dung, han_dung: false, loi_han: ["葉→業"], han_sua: "業", co_loi: true }, claude: null, vong2: null, ket_qua: null,
    },
    { dong: 3, han: "公", viet: "Ông", trang: ["002"], chac: true, trang_tay: null, gemini: null, claude: null, vong2: null, ket_qua: null },
  ],
};

const detail = { student: "sv-a", book: "hxh-1" } as BookDetail;

describe("tab chấm chéo", () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("mặc định lọc cặp Gemini báo lỗi, đổi bộ lọc thì hiện đủ", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(result), { status: 200, headers: { "Content-Type": "application/json" } })));
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <ChamCheoTab detail={detail} />
      </QueryClientProvider>,
    );
    expect(await screen.findByText("葉→業")).toBeTruthy();
    expect(screen.queryByText("始祖")).toBeNull();
    expect(screen.getByText("Gemini đang chấm")).toBeTruthy();
    fireEvent.click(screen.getByText("Tất cả (3)"));
    expect(await screen.findByText("始祖")).toBeTruthy();
    expect(screen.getByText("Chờ Claude (1)")).toBeTruthy();
  }, 30_000);
});
