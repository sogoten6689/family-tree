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

/** Gia phả công khai (chỉ xem) — không nằm trong menu, chỉ có thẻ ở trang chủ khi được bật. */
export const PUBLIC_TREES = "/gia-pha";

/**
 * Tính năng đang hiện, ghi bằng đường dẫn (mục trong RESEARCH_NAV hoặc PUBLIC_TREES).
 * Rỗng = web trống: chỉ còn trang chủ trống, đăng nhập/đăng xuất. Mở lại tính năng nào thì thêm
 * đường dẫn của nó vào đây — menu, thẻ trang chủ và quyền vào trang tự theo.
 */
export const RESEARCH_ENABLED: readonly string[] = [];

/** Trang còn mở: trang chủ, đăng nhập và các tính năng đang bật (kể cả trang con của chúng). */
export function isResearchPath(pathname: string, enabled: readonly string[] = RESEARCH_ENABLED): boolean {
  const path = pathname.replace(/\/+$/, "") || "/";
  if (path === "/login" || path === "/403" || path === RESEARCH_START) return true;
  return enabled.some((base) => path === base || path.startsWith(`${base}/`));
}

/** Menu chỉ gồm tính năng đang bật; nhóm không còn mục nào thì ẩn luôn. */
export function visibleResearchNav(enabled: readonly string[] = RESEARCH_ENABLED): ResearchNavGroup[] {
  return RESEARCH_NAV.map((g) => ({ ...g, children: g.children.filter((c) => enabled.includes(c.key)) })).filter(
    (g) => g.children.length > 0,
  );
}

export interface ResearchNavGroup {
  key: string;
  label: string;
  /** Một câu giới thiệu nhóm, hiện trên trang chủ. */
  desc: string;
  /** `desc` hiện trên trang chủ; `admin` = cần đăng nhập admin mới dùng được. */
  children: { key: string; label: string; desc: string; admin?: boolean }[];
}

/** Mọi tính năng của chế độ nghiên cứu (danh mục); `key` của mục con chính là đường dẫn. Hiện hay ẩn do RESEARCH_ENABLED. */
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
