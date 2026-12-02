import { CheckCircleOutlined, FileTextOutlined, LoginOutlined, WarningOutlined, BlockOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { Alert, Button, Card, Col, Empty, Progress, Row, Select, Skeleton, Space, Tag, Typography } from "antd";
import type { ReactNode } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { useAuth } from "@/contexts/AuthContext";
import { useSidebarSlot } from "@/layouts/sidebarSlot";
import OcrLineTable from "./OcrLineTable";
import { engineLabel, getOcrBook, getOcrBooks, type OcrBook, type OcrPageSummary } from "@/lib/ocrSoatApi";

/** Mục trong menu riêng của trang (cuộn tới phần tương ứng); mục chưa làm thì mờ. */
const SECTIONS: { id: string; label: string; ready: boolean }[] = [
  { id: "tong-quan", label: "Tổng quan", ready: true },
  { id: "doi-soat", label: "Đối soát dòng", ready: true },
  { id: "train-val-test", label: "Train / Val / Test", ready: false },
];

const pct = (a: number, b: number) => (b ? Math.round((a / b) * 100) : 0);
const pageName = (docId: string, pageId: string) => `${docId}_p${pageId}`;

/**
 * Đối soát OCR Hán Nôm theo dòng (dữ liệu thật từ kho hannom-bilingual-dataset).
 * URL: ?bo=<doc_id>&trang=<page_id>. Tổng quan bộ, danh sách trang, bảng đối soát từng dòng của trang đang chọn (chỉ đọc).
 * Chốt dòng chưa lưu được nên mọi số "đã chốt" là 0.
 */
export default function DoiSoatOcrPage() {
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const [sp, setSp] = useSearchParams();

  const list = useQuery({ queryKey: ["ocr-soat"], queryFn: getOcrBooks });
  const bo = sp.get("bo") ?? list.data?.bo[0]?.doc_id ?? null;
  const book = useQuery({ queryKey: ["ocr-soat", bo], queryFn: () => getOcrBook(bo!), enabled: !!bo });
  const trang = sp.get("trang") ?? book.data?.trang[0]?.page_id ?? null;

  const setParam = (patch: Record<string, string | null>) => {
    const next = new URLSearchParams(sp);
    Object.entries(patch).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
    setSp(next);
  };

  const b = book.data;
  const pickPage = (p: string) => {
    setParam({ trang: p });
    document.getElementById("doi-soat")?.scrollIntoView?.({ behavior: "smooth", block: "start" });
  };
  useSidebarSlot(
    {
      subtitle: b ? (
        <span className="line-clamp-2" title={[b.ten, b.dia_danh, b.doc_id].filter(Boolean).join(" · ")}>
          {[b.ten, b.doc_id].filter(Boolean).join(" · ")}
        </span>
      ) : undefined,
      extra: b ? <SidebarPages book={b} current={trang} onPick={pickPage} /> : null,
    },
    [b, trang],
  );

  if (list.error) return <Alert type="error" showIcon title="Không tải được danh sách bộ" description={String(list.error)} />;
  if (list.data && !list.data.co_du_lieu)
    return (
      <Alert type="info" showIcon title="Chưa có dữ liệu OCR"
        description="Máy chủ chưa thấy kho hannom-bilingual-dataset/data (đặt biến HANNOM_DATASET_DIR)." />
    );

  return (
    <Space orientation="vertical" size="large" style={{ width: "100%" }}>
      {!isAuthenticated && (
        <Card size="small">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <Typography.Text>
              <strong>Bạn đang ở chế độ Chỉ xem.</strong> Đăng nhập để chốt dòng, sửa phiên âm / dịch nghĩa và tạo phiên bản dataset.
            </Typography.Text>
            <Button type="primary" shape="round" icon={<LoginOutlined />}
              onClick={() => navigate("/login", { state: { from: `/nghien-cuu/doi-soat-ocr?${sp}` } })}>
              Đăng nhập để đối soát
            </Button>
          </div>
        </Card>
      )}

      <section id="tong-quan">
        {!b ? (
          <Card><Skeleton active /></Card>
        ) : (
          <Overview book={b} books={list.data?.bo.map((x) => ({ value: x.doc_id, label: `${x.doc_id} — ${x.ten ?? ""}` })) ?? []}
            onPickBook={(id) => setParam({ bo: id, trang: null })} />
        )}
      </section>

      <section id="doi-soat">
        {b && trang && <OcrLineTable docId={b.doc_id} pageId={trang} pageIds={b.trang.map((x) => x.page_id)} onPick={pickPage} />}
      </section>

      {SECTIONS.filter((s) => !s.ready).map((s) => (
        <Card key={s.id} id={s.id} size="small" title={s.label}>
          <Typography.Text type="secondary">Đang làm — sẽ có ở bước sau.</Typography.Text>
        </Card>
      ))}
    </Space>
  );
}

function Overview({ book: b, books, onPickBook }: { book: OcrBook; books: { value: string; label: string }[]; onPickBook: (id: string) => void }) {
  const chot = 0; // chưa lưu chốt (việc 3)
  return (
    <Card styles={{ body: { padding: 0 } }}>
      <div className="flex flex-wrap items-start justify-between gap-3 p-5 pb-4">
        <div className="min-w-0">
          <Typography.Text type="secondary" className="!text-xs !font-semibold uppercase tracking-[0.2em]" style={{ color: "var(--ant-color-primary)" }}>
            Tổng quan bộ
          </Typography.Text>
          <Typography.Title level={3} className="!mb-1 !mt-1">
            {b.doc_id} — {b.ten}
          </Typography.Title>
          <Typography.Text type="secondary">
            {[b.ten_han, `${b.so_trang} trang`, b.engines.length
              ? `Đối chiếu ${b.engines.map(engineLabel).join(" / ")} rồi chốt từng dòng.`
              : `Chỉ có một nguồn OCR (${b.nguon_mot_nguon.map(engineLabel).join(", ")}) — chưa đối chiếu được, cần soát với ảnh.`]
              .filter(Boolean)
              .join(" · ")}
          </Typography.Text>
        </div>
        <Space orientation="vertical" align="end" size={6}>
          <Select showSearch size="small" style={{ width: 300 }} value={b.doc_id} options={books} onChange={onPickBook}
            optionFilterProp="label" aria-label="Chọn bộ" />
          <Typography.Text strong>
            <span style={{ color: "var(--ant-color-primary)" }}>●</span> Tiến độ chốt: {pct(chot, b.so_dong)}%
          </Typography.Text>
        </Space>
      </div>
      <div className="border-t border-border p-5">
        <Row gutter={[16, 16]}>
          <Stat title="Tổng số bộ" icon={<BlockOutlined />} value={String(b.tong_so_bo)} note={`${b.doc_id} · ${b.ten ?? ""}`} />
          <Stat title="Tổng số trang" icon={<FileTextOutlined />} value={String(b.so_trang)}
            note={b.trang.length ? `${pageName(b.doc_id, b.trang[0].page_id)} → p${b.trang[b.trang.length - 1].page_id}` : ""} />
          <Stat title="Dòng đã chốt" icon={<CheckCircleOutlined />} value={`${pct(chot, b.so_dong)}%`} note={`${chot}/${b.so_dong} dòng`} />
          <Stat title="Dòng lệch cần đối soát" icon={<WarningOutlined />} value={`${b.lech} dòng`}
            note={[`Nghi ngờ ${b.nghi_ngo} · Nguy hiểm ${b.nguy_hiem}`,
              b.dong_mot_nguon ? `+ ${b.dong_mot_nguon} dòng một nguồn (${b.trang_mot_nguon} trang) chưa đối chiếu` : ""]
              .filter(Boolean).join(" · ")} />
        </Row>
        <div className="mt-5 flex justify-between text-sm">
          <Typography.Text type="secondary">Bắt đầu đối soát</Typography.Text>
          <Typography.Text type="secondary">{chot}/{b.so_dong} dòng đã chốt</Typography.Text>
        </div>
        <Progress percent={pct(chot, b.so_dong)} showInfo={false} size={{ height: 10 }} aria-label="Tiến độ chốt" />
        <Typography.Text type="secondary">Chưa có dòng nào được chốt; trạng thái chốt sẽ lưu trên máy chủ ở bước sau.</Typography.Text>
      </div>
    </Card>
  );
}

function Stat({ title, icon, value, note }: { title: string; icon: ReactNode; value: string; note: string }) {
  return (
    <Col xs={24} sm={12} xl={6}>
      <Card size="small" className="h-full">
        <div className="flex items-center justify-between">
          <Typography.Text type="secondary">{title}</Typography.Text>
          <span style={{ color: "var(--ant-color-primary)" }}>{icon}</span>
        </div>
        <div className="my-2 text-4xl font-bold" style={{ color: "var(--ant-color-primary)" }}>
          {value}
        </div>
        <Typography.Text type="secondary" className="!text-xs">
          {note}
        </Typography.Text>
      </Card>
    </Col>
  );
}

/** Sidebar: menu của trang, danh sách trang (số dòng lệch, tiến độ chốt), cách đọc. */
function SidebarPages({ book, current, onPick }: { book: OcrBook; current: string | null; onPick: (pageId: string) => void }) {
  const go = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3 px-3 pb-4 text-[hsl(var(--sidebar-foreground))]">
      <nav aria-label="Phần của trang" className="flex flex-col">
        {SECTIONS.map((s) => (
          <button key={s.id} type="button" onClick={() => go(s.id)} disabled={!s.ready}
            className="rounded-md px-2 py-2 text-left font-semibold hover:bg-white/10 disabled:opacity-50">
            {s.label}
          </button>
        ))}
      </nav>
      <div className="flex items-baseline justify-between px-1">
        <span className="font-semibold">Danh sách trang</span>
        <span className="text-xs opacity-75">{book.trang.length} trang</span>
      </div>
      <ul aria-label="Danh sách trang" className="flex max-h-[45vh] flex-col gap-2 overflow-y-auto pr-1">
        {book.trang.map((p) => (
          <PageItem key={p.page_id} docId={book.doc_id} page={p} active={p.page_id === current} onPick={onPick} />
        ))}
        {!book.trang.length && <Empty description="Không có trang" />}
      </ul>
      <div className="rounded-lg bg-black/20 p-3 text-xs leading-relaxed opacity-90">
        <strong>Cách đọc:</strong> chữ giống nhau ở mọi engine thường đã chắc chắn. Dòng "Nghi ngờ" (đa số đồng ý) / "Nguy hiểm" (không có
        đa số) cần nhìn ảnh và phiên âm trước khi chốt. Trang "1 nguồn" chỉ có một bản OCR, chưa đối chiếu được — mọi dòng đều cần soát.
      </div>
    </div>
  );
}

function PageItem({ docId, page: p, active, onPick }: { docId: string; page: OcrPageSummary; active: boolean; onPick: (id: string) => void }) {
  const chot = 0;
  return (
    <li>
      <button type="button" onClick={() => onPick(p.page_id)} aria-current={active ? "page" : undefined}
        className={`w-full rounded-lg border px-3 py-2 text-left transition-colors ${active ? "border-sky-300/70 bg-white/10" : "border-transparent hover:bg-white/5"}`}>
        <div className="flex items-center justify-between gap-2">
          <span className="truncate font-semibold">{pageName(docId, p.page_id)}</span>
          {p.doi_chieu ? (
            p.lech > 0 && <Tag color="gold" variant="filled" className="!m-0">{p.lech} lệch</Tag>
          ) : (
            <Tag variant="filled" className="!m-0" title="Chỉ có một nguồn OCR, không có gì để so">1 nguồn</Tag>
          )}
        </div>
        <div className="mt-0.5 text-xs opacity-75">
          {p.so_dong} dòng · {p.nguon.map(engineLabel).join(", ")}{!p.doi_chieu && " · chưa đối chiếu"}
        </div>
        <div className="mt-1 flex items-center gap-2">
          <Progress percent={pct(chot, p.so_dong)} showInfo={false} size="small" className="!m-0 flex-1" />
          <span className="text-xs opacity-75">{chot}/{p.so_dong}</span>
        </div>
      </button>
    </li>
  );
}
