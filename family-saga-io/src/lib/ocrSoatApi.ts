import { apiRequest } from "@/lib/apiClient";

/**
 * Tóm tắt một trang: số dòng, số dòng lệch (nghi ngờ + nguy hiểm), nguồn OCR.
 * `doi_chieu: false` = trang chỉ có một nguồn OCR, không có gì để so — dòng "0 lệch" không có nghĩa là chắc chắn.
 */
export interface OcrPageSummary {
  page_id: string;
  so_dong: number;
  lech: number;
  nghi_ngo: number;
  nguy_hiem: number;
  doi_chieu: boolean;
  nguon: string[];
  co_dich: boolean;
}

export interface OcrBookSummary {
  doc_id: string;
  ten: string | null;
  ten_han: string | null;
  ho: string | null;
  dia_danh: string | null;
  nien_dai: string | null;
  track: string;
  engines: string[];
  so_trang: number;
  so_dong: number;
  lech: number;
  nghi_ngo: number;
  nguy_hiem: number;
  /** Trang / dòng chỉ một nguồn OCR (chưa đối chiếu được) và tên các nguồn đó. */
  trang_mot_nguon: number;
  dong_mot_nguon: number;
  nguon_mot_nguon: string[];
}

export interface OcrBookList {
  co_du_lieu: boolean;
  bo: OcrBookSummary[];
}

export interface OcrBook extends OcrBookSummary {
  tong_so_bo: number;
  trang: OcrPageSummary[];
}

const BASE = "/api/public/ocr-soat";

export const getOcrBooks = () => apiRequest<OcrBookList>(BASE);
export const getOcrBook = (docId: string) => apiRequest<OcrBook>(`${BASE}/${encodeURIComponent(docId)}`);

/** Tên hiển thị của engine OCR. */
export const ENGINE_LABEL: Record<string, string> = {
  deepseek: "DeepSeek",
  gemini: "Gemini",
  google_vision: "Google Vision",
  kim_hannom_lab: "Kim Hán Nôm",
  paddle_v6: "Paddle",
  gemini_web_tool: "Gemini (web)",
  claude_doc_anh: "Claude đọc ảnh",
};

export const engineLabel = (e: string) => ENGINE_LABEL[e] ?? e;
