/**
 * Chế độ nghiên cứu (VITE_RESEARCH_MODE=1): web chỉ còn phần nghiên cứu, mọi tính năng khác đóng lại,
 * gia phả chỉ xem. Máy chủ khoá ghi bằng cờ cùng tên (nlp_family_extractor/app/research_mode.py) —
 * ẩn ở đây chỉ là giao diện. Tắt cờ (mặc định) thì web như trước.
 */

/** Trang chủ của chế độ nghiên cứu: giới thiệu và dẫn sang từng tính năng. */
export const RESEARCH_START = "/nghien-cuu";
/** Trang đối chiếu & soát (mục đầu tiên của menu). */
export const RESEARCH_HOME = "/nghien-cuu/doi-chieu";

export function researchMode(): boolean {
  return ["1", "true", "yes"].includes(String(import.meta.env.VITE_RESEARCH_MODE ?? "").trim().toLowerCase());
}

/** Trang còn mở: nghiên cứu, gia phả công khai (chỉ xem), đăng nhập (đường dẫn riêng để soát). */
export function isResearchPath(pathname: string): boolean {
  const path = pathname.replace(/\/+$/, "") || "/";
  if (path === "/login" || path === "/403") return true;
  return ["/nghien-cuu", "/gia-pha"].some((base) => path === base || path.startsWith(`${base}/`));
}

export interface ResearchNavGroup {
  key: string;
  label: string;
  /** Một câu giới thiệu nhóm, hiện trên trang chủ. */
  desc: string;
  /** `desc` hiện trên trang chủ; `admin` = cần đăng nhập admin mới dùng được. */
  children: { key: string; label: string; desc: string; admin?: boolean }[];
}

/** Menu của chế độ nghiên cứu; `key` của mục con chính là đường dẫn. */
export const RESEARCH_NAV: ResearchNavGroup[] = [
  {
    key: "research-pipeline",
    label: "OCR · Dịch · Dóng",
    desc: "Ảnh gia phả Hán Nôm → OCR → phiên âm, dịch → dóng hàng từng chữ.",
    children: [
      { key: RESEARCH_HOME, label: "Đối chiếu & soát", desc: "Dóng hàng Hán – Việt sinh viên nộp, đặt cạnh bản máy (OCR + dịch máy); chấm và soát." },
      { key: "/nghien-cuu/tien-do", label: "Tiến độ", desc: "Tiến độ khung chữ và dóng hàng từng cuốn, tự làm mới." },
    ],
  },
  {
    key: "research-llm",
    label: "Trích xuất LLM",
    desc: "Đoạn gia phả văn xuôi → JSON người và quan hệ (Qwen2.5-7B + LoRA).",
    children: [
      { key: "/nghien-cuu/soat-llm", label: "Soát nhãn LLM", desc: "Xem, sửa nhãn người/quan hệ, đối chiếu sơ đồ gốc.", admin: true },
    ],
  },
  {
    key: "research-info",
    label: "Thông tin nghiên cứu",
    desc: "Tổng hợp đề tài luận văn và phần ôn tập bảo vệ.",
    children: [
      { key: "/nghien-cuu/quan-ly", label: "Quản lý nghiên cứu", desc: "Câu hỏi nghiên cứu, giả thuyết, phương pháp và kết quả đã đo." },
      { key: "/nghien-cuu/on-tap", label: "Ôn tập bảo vệ", desc: "Câu hỏi phản biện theo 5 trục để chuẩn bị bảo vệ." },
    ],
  },
];
