import { LeftOutlined, RightOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { Alert, Button, Card, Empty, Segmented, Skeleton, Space, Table, Tag, Typography } from "antd";
import type { ColumnsType } from "antd/es/table";
import { useMemo, useState } from "react";

import { engineLabel, getOcrPage, type OcrLine, type OcrLineStatus } from "@/lib/ocrSoatApi";

const STATUS: Record<OcrLineStatus, { label: string; color: string; desc: string }> = {
  chac_chan: { label: "Chắc chắn", color: "green", desc: "mọi engine đọc giống nhau" },
  nghi_ngo: { label: "Nghi ngờ", color: "gold", desc: "đa số đồng ý, vẫn có engine đọc khác" },
  nguy_hiem: { label: "Nguy hiểm", color: "red", desc: "không có đa số, phải nhìn ảnh" },
  mot_nguon: { label: "1 nguồn", color: "default", desc: "chỉ có một bản OCR, chưa đối chiếu được" },
};

type Filter = "tat_ca" | "can_soat" | OcrLineStatus;

const HAN = { fontFamily: '"Noto Serif TC", "Noto Serif SC", "Songti TC", "PMingLiU", serif', fontSize: 18, lineHeight: 1.6 };

/** Chữ Hán, tô nền những vị trí cần chú ý. */
function HanText({ text, marks }: { text: string; marks: Set<number> }) {
  return (
    <span style={HAN}>
      {Array.from(text).map((ch, i) =>
        marks.has(i) ? (
          <mark key={i} className="rounded-sm bg-amber-300/60 px-px text-inherit">
            {ch}
          </mark>
        ) : (
          <span key={i}>{ch}</span>
        ),
      )}
    </span>
  );
}

/** Vị trí chữ của engine khác bản vote (so theo vị trí; dài ngắn khác nhau thì phần dư cũng tính là khác). */
function diffMarks(text: string, voted: string): Set<number> {
  const a = Array.from(text);
  const b = Array.from(voted);
  return new Set(a.map((ch, i) => (ch !== b[i] ? i : -1)).filter((i) => i >= 0));
}

/**
 * Bảng đối soát theo dòng của một trang: chữ từng engine, bản vote, phiên âm, dịch nghĩa, trạng thái.
 * Chỉ xem — chốt / sửa là bước sau.
 */
export default function OcrLineTable({
  docId,
  pageId,
  pageIds,
  onPick,
}: {
  docId: string;
  pageId: string;
  pageIds: string[];
  onPick: (pageId: string) => void;
}) {
  const q = useQuery({ queryKey: ["ocr-soat", docId, pageId], queryFn: () => getOcrPage(docId, pageId) });
  const [filter, setFilter] = useState<Filter>("tat_ca");
  const p = q.data;

  const counts = useMemo(() => {
    const c: Record<OcrLineStatus, number> = { chac_chan: 0, nghi_ngo: 0, nguy_hiem: 0, mot_nguon: 0 };
    p?.dong.forEach((d) => (c[d.trang_thai] += 1));
    return c;
  }, [p]);

  const rows = useMemo(
    () =>
      (p?.dong ?? []).filter((d) =>
        filter === "tat_ca" ? true : filter === "can_soat" ? d.trang_thai === "nghi_ngo" || d.trang_thai === "nguy_hiem" : d.trang_thai === filter,
      ),
    [p, filter],
  );

  const idx = pageIds.indexOf(pageId);
  const nav = (
    <Space size={4}>
      <Button size="small" icon={<LeftOutlined />} disabled={idx <= 0} onClick={() => onPick(pageIds[idx - 1])} aria-label="Trang trước" />
      <Button size="small" icon={<RightOutlined />} disabled={idx < 0 || idx >= pageIds.length - 1} onClick={() => onPick(pageIds[idx + 1])}
        aria-label="Trang sau" />
    </Space>
  );

  if (q.error) return <Alert type="error" showIcon title="Không tải được trang" description={String(q.error)} />;
  if (!p) return <Card><Skeleton active /></Card>;

  const columns: ColumnsType<OcrLine> = [
    { title: "Dòng", dataIndex: "so", width: 64, fixed: "left" },
    ...p.engines.map((e) => ({
      title: engineLabel(e),
      key: e,
      width: 220,
      render: (_: unknown, d: OcrLine) => {
        const t = d.engines[e] ?? "";
        return t === d.han ? <span style={{ ...HAN, opacity: 0.55 }}>{t}</span> : <HanText text={t} marks={diffMarks(t, d.han)} />;
      },
    })),
    {
      title: p.doi_chieu ? "Voting" : `Bản OCR (${p.nguon.map(engineLabel).join(", ")})`,
      key: "han",
      width: 240,
      render: (_, d) => <HanText text={d.han} marks={new Set(d.vi_tri_lech)} />,
    },
    { title: "Phiên âm", dataIndex: "phien_am", width: 260, render: (v: string | null) => v ?? <Typography.Text type="secondary">—</Typography.Text> },
    { title: "Dịch nghĩa", dataIndex: "dich", width: 280, render: (v: string | null) => v ?? <Typography.Text type="secondary">—</Typography.Text> },
    {
      title: "Trạng thái",
      key: "trang_thai",
      width: 130,
      fixed: "right",
      render: (_, d) => (
        <Space orientation="vertical" size={0}>
          <Tag color={STATUS[d.trang_thai].color} className="!m-0">
            {STATUS[d.trang_thai].label}
          </Tag>
          {d.n_total ? (
            <Typography.Text type="secondary" className="!text-xs">
              {d.n_agree}/{d.n_total} engine
            </Typography.Text>
          ) : null}
        </Space>
      ),
    },
  ];

  const opt = (value: Filter, label: string, n: number) => ({ value, label: `${label} (${n})` });

  return (
    <Card
      title={
        <Space size={8} wrap>
          <span>Đối soát dòng · {p.doc_id}_p{p.page_id}</span>
          {!p.doi_chieu && <Tag>1 nguồn · chưa đối chiếu</Tag>}
        </Space>
      }
      extra={nav}
    >
      <Space orientation="vertical" size="middle" style={{ width: "100%" }}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Segmented<Filter>
            value={filter}
            onChange={setFilter}
            options={[
              opt("tat_ca", "Tất cả", p.dong.length),
              opt("can_soat", "Cần soát", counts.nghi_ngo + counts.nguy_hiem),
              opt("nguy_hiem", "Nguy hiểm", counts.nguy_hiem),
              opt("nghi_ngo", "Nghi ngờ", counts.nghi_ngo),
              opt("chac_chan", "Chắc chắn", counts.chac_chan),
              ...(counts.mot_nguon ? [opt("mot_nguon", "1 nguồn", counts.mot_nguon)] : []),
            ]}
          />
        </div>

        <Table<OcrLine>
          rowKey="so"
          size="small"
          columns={columns}
          dataSource={rows}
          pagination={false}
          scroll={{ x: "max-content" }}
          locale={{ emptyText: <Empty description="Không có dòng nào ở bộ lọc này" /> }}
        />

        <div aria-label="Chú thích" className="flex flex-wrap gap-x-5 gap-y-2 text-xs">
          {(Object.keys(STATUS) as OcrLineStatus[]).map((k) => (
            <span key={k}>
              <Tag color={STATUS[k].color} className="!mr-1">{STATUS[k].label}</Tag>
              <Typography.Text type="secondary">{STATUS[k].desc}</Typography.Text>
            </span>
          ))}
          <span>
            <mark className="rounded-sm bg-amber-300/60 px-1">字</mark>{" "}
            <Typography.Text type="secondary">chữ các engine đọc khác nhau; cột engine mờ = giống bản vote</Typography.Text>
          </span>
        </div>

        {(p.phien_am || (p.dich_nghia && p.dong.every((d) => !d.dich))) && (
          <div className="grid gap-4 md:grid-cols-2">
            {p.phien_am && (
              <Card size="small" title="Phiên âm cả trang (không chia được theo dòng)">
                <Typography.Paragraph className="!mb-0 whitespace-pre-line">{p.phien_am}</Typography.Paragraph>
              </Card>
            )}
            {p.dich_nghia && p.dong.every((d) => !d.dich) && (
              <Card size="small" title="Dịch nghĩa cả trang">
                <Typography.Paragraph className="!mb-0 whitespace-pre-line">{p.dich_nghia}</Typography.Paragraph>
              </Card>
            )}
          </div>
        )}
        {p.ghi_chu && <Alert type="info" showIcon title="Ghi chú trang" description={p.ghi_chu} />}
      </Space>
    </Card>
  );
}
