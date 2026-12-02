import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { OcrPage } from "@/lib/ocrSoatApi";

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

const api = vi.hoisted(() => ({ getOcrPage: vi.fn() }));
vi.mock("@/lib/ocrSoatApi", async (orig) => ({ ...(await orig<typeof import("@/lib/ocrSoatApi")>()), ...api }));

import OcrLineTable from "./OcrLineTable";

const PAGE: OcrPage = {
  doc_id: "nom-308", ten: "Nguyễn Đường phả kí", page_id: "002", doi_chieu: true, nguon: ["gemini", "kim_hannom_lab"],
  engines: ["gemini", "kim_hannom_lab"], vote_method: "kim_hannom_lab_backbone_line_vote", anh: null, ghi_chu: null,
  phien_am: null, dich_nghia: "Bài tựa ...",
  dong: [
    { so: 1, han: "阮堂家譜序", trang_thai: "chac_chan", n_agree: null, n_total: null,
      engines: { gemini: "阮堂家譜序", kim_hannom_lab: "阮堂家譜序" }, vi_tri_lech: [], phien_am: "nguyễn đường gia phả tự", dich: "Bài tựa" },
    { so: 2, han: "從來家譜", trang_thai: "nguy_hiem", n_agree: 1, n_total: 2,
      engines: { gemini: "從事家譜", kim_hannom_lab: "從來家譜" }, vi_tri_lech: [1], phien_am: "tòng lai gia phổ", dich: "Xưa nay" },
    { so: 3, han: "安民", trang_thai: "nghi_ngo", n_agree: 2, n_total: 3,
      engines: { gemini: "安氏", kim_hannom_lab: "安民" }, vi_tri_lech: [1], phien_am: null, dich: null },
  ],
};

const renderTable = (onPick = vi.fn()) =>
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <OcrLineTable docId="nom-308" pageId="002" pageIds={["001", "002", "003"]} onPick={onPick} />
    </QueryClientProvider>,
  );

const bodyRows = () => document.querySelectorAll(".ant-table-tbody tr.ant-table-row");

describe("OcrLineTable", () => {
  beforeEach(() => api.getOcrPage.mockReset().mockResolvedValue(PAGE));

  it("hiện mỗi dòng với chữ engine, phiên âm, dịch và trạng thái", async () => {
    renderTable();
    expect(await screen.findByText("Đối soát dòng · nom-308_p002")).toBeInTheDocument();
    expect(api.getOcrPage).toHaveBeenCalledWith("nom-308", "002");
    expect(bodyRows()).toHaveLength(3);
    expect(screen.getByRole("columnheader", { name: "Kim Hán Nôm" })).toBeInTheDocument();
    expect(screen.getByText("tòng lai gia phổ")).toBeInTheDocument();
    expect(screen.getByText("Xưa nay")).toBeInTheDocument();
    const row2 = bodyRows()[1] as HTMLElement;
    expect(within(row2).getByText("Nguy hiểm")).toBeInTheDocument();
    expect(within(row2).getByText("1/2 engine")).toBeInTheDocument();
    // chữ Gemini đọc khác (事) và vị trí lệch ở bản vote (來) được tô
    const marks = Array.from(row2.querySelectorAll("mark")).map((m) => m.textContent);
    expect(marks).toEqual(expect.arrayContaining(["事", "來"]));
  });

  it("lọc theo trạng thái", async () => {
    renderTable();
    await screen.findByText("Đối soát dòng · nom-308_p002");
    fireEvent.click(screen.getByText("Cần soát (2)"));
    expect(bodyRows()).toHaveLength(2);
    fireEvent.click(screen.getByText("Nguy hiểm (1)"));
    expect(bodyRows()).toHaveLength(1);
  });

  it("nút trang trước / sau", async () => {
    const onPick = vi.fn();
    renderTable(onPick);
    await screen.findByText("Đối soát dòng · nom-308_p002");
    fireEvent.click(screen.getByLabelText("Trang sau"));
    fireEvent.click(screen.getByLabelText("Trang trước"));
    expect(onPick.mock.calls).toEqual([["003"], ["001"]]);
  });

  it("trang một nguồn: không có cột engine, ghi rõ chưa đối chiếu, hiện phiên âm cả trang", async () => {
    api.getOcrPage.mockResolvedValue({
      ...PAGE, doi_chieu: false, engines: [], nguon: ["gemini_web_tool"], phien_am: "an dân",
      dong: [{ ...PAGE.dong[2], trang_thai: "mot_nguon", engines: {}, n_agree: null, n_total: null, vi_tri_lech: [] }],
    });
    renderTable();
    expect(await screen.findByText("1 nguồn · chưa đối chiếu")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Bản OCR (Gemini (web))" })).toBeInTheDocument();
    expect(screen.getByText("an dân")).toBeInTheDocument();
    expect(screen.getByText("Bài tựa ...")).toBeInTheDocument();
  });
});
