import { useQuery } from "@tanstack/react-query";
import { Alert, Card, Collapse, Image, Input, Progress, Radio, Space, Statistic, Table, Tag, Tooltip, Typography } from "antd";
import type { ColumnsType } from "antd/es/table";
import { useMemo, useState } from "react";

import {
  getChamCheo,
  getChamCheoOverview,
  type ChamCheoBook,
  pageImageUrl,
  type BookDetail,
  type ChamCheoNhan,
  type ChamCheoRow,
  type ChamCheoStage,
  type ChamCheoSummary,
  type Hang,
} from "@/lib/doiChieuApi";

const STAGE_LABEL: Record<ChamCheoStage, { text: string; color: string }> = {
  chua_cham: { text: "Chưa chấm", color: "default" },
  gemini_dang_cham: { text: "Gemini đang chấm", color: "processing" },
  cho_claude: { text: "Gemini xong, chờ Claude", color: "warning" },
  da_doi_chieu: { text: "Đã đối chiếu", color: "success" },
};

const HANG_STYLE: Record<Hang, { color: string; text: string }> = {
  A: { color: "green", text: "A · giữ nguyên bài sinh viên" },
  B: { color: "blue", text: "B · dùng bản hai bên cùng sửa" },
  C: { color: "red", text: "C · còn bất đồng, loại khỏi bộ huấn luyện" },
};

const VIET_LABEL: Record<string, string> = {
  dung: "Việt đúng",
  OMISSION: "Việt bỏ sót ý",
  ADDITION: "Việt thêm ý",
  SAI_NGHIA: "Việt sai nghĩa",
  MISSING: "Việt trống / lệch",
};

type Filter = "all" | "gemini_loi" | "cho_claude" | "bat_dong" | "B" | "C" | "trang_tay";

const batDong = (r: ChamCheoRow) => !!r.gemini && !!r.claude && r.gemini.co_loi !== r.claude.co_loi;

const FILTERS: { key: Filter; label: string; test: (r: ChamCheoRow) => boolean }[] = [
  { key: "all", label: "Tất cả", test: () => true },
  { key: "gemini_loi", label: "Gemini báo lỗi", test: (r) => !!r.gemini?.co_loi },
  { key: "cho_claude", label: "Chờ Claude", test: (r) => !!r.gemini?.co_loi && !r.claude },
  { key: "bat_dong", label: "Hai bên khác nhau", test: batDong },
  { key: "B", label: "Hạng B", test: (r) => r.ket_qua?.hang === "B" },
  { key: "C", label: "Hạng C", test: (r) => r.ket_qua?.hang === "C" },
  { key: "trang_tay", label: "Trang gán tay", test: (r) => !!r.trang_tay },
];

const pct = (a: number, b: number) => (b ? `${Math.round((a / b) * 100)}%` : "—");

/** Nhãn của một giám khảo, gọn trong một ô bảng. */
const NhanCell = ({ n, who }: { n: ChamCheoNhan | null; who: string }) => {
  if (!n) return <Typography.Text type="secondary">chưa chấm</Typography.Text>;
  return (
    <Space direction="vertical" size={2} style={{ maxWidth: 260 }}>
      <Space size={4} wrap>
        <Tag color={n.co_loi ? "volcano" : "green"} style={{ marginInlineEnd: 0 }}>
          {n.co_loi ? "Có lỗi" : "Đúng"}
        </Tag>
        {!n.han_dung && <Tag style={{ marginInlineEnd: 0 }}>Hán sai ảnh</Tag>}
        {n.viet_nhan !== "dung" && <Tag style={{ marginInlineEnd: 0 }}>{VIET_LABEL[n.viet_nhan] ?? n.viet_nhan}</Tag>}
        {!n.tron_y && <Tag style={{ marginInlineEnd: 0 }}>Không trọn ý</Tag>}
        {n.tin_cay && n.tin_cay !== "cao" && (
          <Tooltip title={`Độ tin cậy của ${who}`}>
            <Tag color="gold" style={{ marginInlineEnd: 0 }}>
              tin cậy {n.tin_cay}
            </Tag>
          </Tooltip>
        )}
      </Space>
      {n.loi_han?.length > 0 && <Typography.Text style={{ fontSize: 13 }}>{n.loi_han.join(" · ")}</Typography.Text>}
      {n.ghi_chu && (
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          {n.ghi_chu}
        </Typography.Text>
      )}
    </Space>
  );
};

/** Phần mở rộng một dòng: ảnh trang và bản sửa đầy đủ của từng bên. */
const RowDetail = ({ r, detail }: { r: ChamCheoRow; detail: BookDetail }) => (
  <Space align="start" size="large" wrap>
    <Image.PreviewGroup>
      <Space wrap>
        {r.trang.map((t) => (
          <Space key={t} direction="vertical" size={0}>
            <Typography.Text type="secondary">Trang {t}</Typography.Text>
            <Image src={pageImageUrl(detail.student, detail.book, t)} alt={`Trang ${t}`} width={260} />
          </Space>
        ))}
      </Space>
    </Image.PreviewGroup>
    <Space direction="vertical" style={{ maxWidth: 560 }}>
      {(["gemini", "claude"] as const).map((who) => {
        const n = r[who];
        if (!n || (!n.han_sua && !n.viet_sua)) return null;
        return (
          <div key={who}>
            <Typography.Text strong>{who === "gemini" ? "Gemini" : "Claude"} sửa</Typography.Text>
            {n.lo && <Typography.Text type="secondary"> (lô {n.lo}{n.che_do ? `, ${n.che_do}` : ""})</Typography.Text>}
            {n.han_sua && <div style={{ fontSize: 17 }}>{n.han_sua}</div>}
            {n.viet_sua && <div>{n.viet_sua}</div>}
          </div>
        );
      })}
      {r.vong2 && (
        <div>
          <Typography.Text strong>Vòng 2: </Typography.Text>
          {r.vong2.dong_y ? "hai bên thống nhất" : "vẫn bất đồng"}
          {r.vong2.ly_do && <Typography.Paragraph type="secondary">{r.vong2.ly_do}</Typography.Paragraph>}
        </div>
      )}
      {r.trang_tay && (
        <Typography.Text type="secondary">
          Trang ảnh gán tay ({r.trang_tay}); máy ghép chữ OCR không khớp được.
        </Typography.Text>
      )}
    </Space>
  </Space>
);

export const ChamCheoStats = ({ s }: { s: ChamCheoSummary }) => (
  <Space wrap size="large">
    <Statistic title="Cặp" value={s.so_cap} />
    <Statistic title="Lô Gemini xong" value={`${s.lo_gemini_xong}/${s.so_lo}`} />
    <Statistic title="Gemini báo lỗi" value={s.gemini_bao_loi} suffix={<small>/ {s.gemini_cham}</small>} />
    <Statistic title="Claude đã chấm" value={s.claude_cham} />
    <Statistic title="Chờ Claude" value={s.cho_claude} />
    <Statistic title="Gắn trang chắc" value={pct(s.gan_trang_chac, s.so_cap)} />
    {s.hang && (
      <Statistic
        title="Hạng A / B / C"
        value={`${s.hang.A} / ${s.hang.B} / ${s.hang.C}`}
        suffix={s.kappa != null ? <small> κ {s.kappa}</small> : undefined}
      />
    )}
  </Space>
);

const HUONG_DAN = (
  <Typography.Paragraph style={{ marginBottom: 0 }}>
    Mỗi cặp Hán – Việt của sinh viên được hai giám khảo máy chấm độc lập theo cùng một bảng tiêu chí, đối chiếu với ảnh trang gốc:
    <ol style={{ marginBottom: 4 }}>
      <li>
        <b>Gắn trang</b>: tìm trang ảnh chứa câu (so chữ Hán với OCR). Chỗ OCR không khớp được thì gán tay theo mốc trên ảnh.
      </li>
      <li>
        <b>Gemini</b> chấm toàn bộ theo lô (vài trang ảnh + tối đa 25 cặp): vế Hán có chép đúng ảnh không; vế Việt đúng, bỏ sót, thêm, sai nghĩa
        hay trống; cặp có trọn ý không.
      </li>
      <li>
        <b>Claude</b> đối chiếu lại ảnh mọi cặp Gemini báo lỗi, cộng một mẫu ngẫu nhiên các cặp Gemini cho là đúng (5% lô chế độ Carbon, 15% lô
        Neon) để đo phần Gemini bỏ sót.
      </li>
      <li>
        <b>Vòng 2</b>: dòng hai bên khác nhau, mỗi bên xem lập luận của bên kia rồi chốt.
      </li>
      <li>
        <b>Hạng</b>: <Tag color="green">A</Tag>giữ nguyên bài sinh viên · <Tag color="blue">B</Tag>dùng bản hai bên cùng sửa ·{" "}
        <Tag color="red">C</Tag>còn bất đồng hoặc không trọn ý, loại khỏi bộ huấn luyện. κ (Cohen&apos;s kappa) đo mức hai bên đồng ý về "có lỗi".
      </li>
    </ol>
    Đây là đồng thuận của hai máy, chưa phải chuẩn vàng do người chấm.
  </Typography.Paragraph>
);

const ChamCheoTab = ({ detail }: { detail: BookDetail }) => {
  const { data, error, isLoading } = useQuery({
    queryKey: ["cham-cheo", detail.student, detail.book],
    queryFn: () => getChamCheo(detail.student, detail.book),
    refetchInterval: 60_000,
  });
  const [filter, setFilter] = useState<Filter>("gemini_loi");
  const [q, setQ] = useState("");

  const counts = useMemo(() => {
    const out = {} as Record<Filter, number>;
    for (const f of FILTERS) out[f.key] = data ? data.rows.filter(f.test).length : 0;
    return out;
  }, [data]);

  const rows = useMemo(() => {
    if (!data) return [];
    const test = FILTERS.find((f) => f.key === filter)!.test;
    const needle = q.trim();
    return data.rows.filter((r) => test(r) && (!needle || r.han.includes(needle) || r.viet.includes(needle) || String(r.dong) === needle));
  }, [data, filter, q]);

  if (error) return <Alert type="error" showIcon title="Không tải được kết quả chấm chéo" description={String(error)} />;
  if (isLoading || !data) return <Table loading columns={[]} dataSource={[]} />;
  const s = data.summary;

  const columns: ColumnsType<ChamCheoRow> = [
    { title: "Dòng", dataIndex: "dong", width: 64 },
    {
      title: "Trang",
      dataIndex: "trang",
      width: 90,
      render: (t: string[], r) => (
        <Space size={2} wrap>
          {t.map((p) => (
            <Tag key={p} color={r.trang_tay ? "purple" : r.chac ? undefined : "gold"} style={{ marginInlineEnd: 0 }}>
              {p}
            </Tag>
          ))}
        </Space>
      ),
    },
    {
      title: "Bài sinh viên (Hán / Việt)",
      render: (_, r) => (
        <Space direction="vertical" size={2}>
          <span style={{ fontSize: 17 }}>{r.han}</span>
          <Typography.Text type="secondary">{r.viet}</Typography.Text>
        </Space>
      ),
    },
    { title: "Gemini", width: 230, render: (_, r) => <NhanCell n={r.gemini} who="Gemini" /> },
    { title: "Claude", width: 230, render: (_, r) => <NhanCell n={r.claude} who="Claude" /> },
    {
      title: "Kết quả",
      width: 220,
      render: (_, r) =>
        r.ket_qua ? (
          <Space direction="vertical" size={2}>
            <Tooltip title={HANG_STYLE[r.ket_qua.hang]?.text}>
              <Tag color={HANG_STYLE[r.ket_qua.hang]?.color}>Hạng {r.ket_qua.hang}</Tag>
            </Tooltip>
            {r.ket_qua.hang === "B" && (
              <>
                {r.ket_qua.han !== r.han && <span style={{ fontSize: 16 }}>{r.ket_qua.han}</span>}
                {r.ket_qua.viet !== r.viet && <Typography.Text style={{ fontSize: 13 }}>{r.ket_qua.viet}</Typography.Text>}
              </>
            )}
          </Space>
        ) : batDong(r) ? (
          <Tag color="orange">Khác nhau, chờ vòng 2</Tag>
        ) : (
          <Typography.Text type="secondary">chưa đối chiếu</Typography.Text>
        ),
    },
  ];

  return (
    <Space direction="vertical" size="middle" style={{ width: "100%" }}>
      <Space wrap align="center">
        <Tag color={STAGE_LABEL[s.giai_doan].color}>{STAGE_LABEL[s.giai_doan].text}</Tag>
        <Progress percent={s.so_lo ? Math.round((s.lo_gemini_xong / s.so_lo) * 100) : 0} size="small" style={{ width: 220 }} />
      </Space>
      <ChamCheoStats s={s} />
      <Collapse size="small" items={[{ key: "1", label: "Cách đọc kết quả chấm chéo", children: HUONG_DAN }]} />
      <Space wrap>
        <Radio.Group value={filter} onChange={(e) => setFilter(e.target.value)} optionType="button" size="small">
          {FILTERS.map((f) => (
            <Radio.Button key={f.key} value={f.key}>
              {f.label} ({counts[f.key]})
            </Radio.Button>
          ))}
        </Radio.Group>
        <Input.Search allowClear size="small" placeholder="Tìm chữ Hán, chữ Việt hoặc số dòng" onSearch={setQ} style={{ width: 280 }} />
      </Space>
      <Typography.Text type="secondary" style={{ fontSize: 12 }}>
        Trang: <Tag color="gold">vàng</Tag>gắn chưa chắc (gửi kèm trang kề) · <Tag color="purple">tím</Tag>gán tay theo ảnh. Bấm ▸ đầu dòng để xem
        ảnh và bản sửa đầy đủ.
      </Typography.Text>
      <Table
        rowKey="dong"
        size="small"
        columns={columns}
        dataSource={rows}
        expandable={{ expandedRowRender: (r) => <RowDetail r={r} detail={detail} /> }}
        pagination={{ pageSize: 50, showSizeChanger: false }}
      />
    </Space>
  );
};

/** Bảng tiến độ chấm chéo của mọi cuốn, đặt dưới danh sách đối chiếu. */
export const ChamCheoOverview = ({ onOpen }: { onOpen: (student: string, book: string) => void }) => {
  const { data } = useQuery({ queryKey: ["cham-cheo"], queryFn: getChamCheoOverview, refetchInterval: 60_000 });
  const books = data?.books ?? [];
  if (!books.length) return null;
  const tong = books.reduce(
    (a, b) => ({
      cap: a.cap + b.so_cap,
      lo: a.lo + b.so_lo,
      lo_xong: a.lo_xong + b.lo_gemini_xong,
      bao_loi: a.bao_loi + b.gemini_bao_loi,
      claude: a.claude + b.claude_cham,
      cho: a.cho + b.cho_claude,
      xong: a.xong + (b.giai_doan === "da_doi_chieu" ? 1 : 0),
    }),
    { cap: 0, lo: 0, lo_xong: 0, bao_loi: 0, claude: 0, cho: 0, xong: 0 },
  );
  const columns: ColumnsType<ChamCheoBook> = [
    { title: "Sinh viên", dataIndex: "student" },
    { title: "Cuốn", dataIndex: "book", render: (b: string, r) => <a onClick={() => onOpen(r.student, b)}>{b}</a> },
    {
      title: "Giai đoạn",
      dataIndex: "giai_doan",
      render: (g: ChamCheoStage) => <Tag color={STAGE_LABEL[g].color}>{STAGE_LABEL[g].text}</Tag>,
    },
    { title: "Cặp", dataIndex: "so_cap", align: "right" },
    {
      title: "Lô Gemini",
      render: (_, r) => <Progress percent={r.so_lo ? Math.round((r.lo_gemini_xong / r.so_lo) * 100) : 0} size="small" format={() => `${r.lo_gemini_xong}/${r.so_lo}`} style={{ width: 140 }} />,
    },
    { title: "Gemini báo lỗi", dataIndex: "gemini_bao_loi", align: "right" },
    { title: "Claude chấm", dataIndex: "claude_cham", align: "right" },
    { title: "Chờ Claude", dataIndex: "cho_claude", align: "right" },
    { title: "Gắn trang chắc", align: "right", render: (_, r) => pct(r.gan_trang_chac, r.so_cap) },
    {
      title: "A / B / C",
      render: (_, r) => (r.hang ? `${r.hang.A} / ${r.hang.B} / ${r.hang.C}` : "—"),
    },
    { title: "κ", dataIndex: "kappa", align: "right", render: (k: number | null) => k ?? "—" },
  ];
  return (
    <Card title="Chấm chéo Claude × Gemini (bộ song ngữ sinh viên)" style={{ marginTop: 16 }}>
      <Space wrap size="large" style={{ marginBottom: 12 }}>
        <Statistic title="Cuốn" value={books.length} />
        <Statistic title="Cặp" value={tong.cap} />
        <Statistic title="Lô Gemini xong" value={`${tong.lo_xong}/${tong.lo}`} />
        <Statistic title="Gemini báo lỗi" value={tong.bao_loi} />
        <Statistic title="Claude đã chấm" value={tong.claude} />
        <Statistic title="Chờ Claude" value={tong.cho} />
        <Statistic title="Cuốn đã đối chiếu" value={tong.xong} />
      </Space>
      <Collapse size="small" style={{ marginBottom: 12 }} items={[{ key: "1", label: "Cách đọc kết quả chấm chéo", children: HUONG_DAN }]} />
      <Table rowKey={(r) => `${r.student}/${r.book}`} size="small" pagination={false} columns={columns} dataSource={books} />
    </Card>
  );
};

export default ChamCheoTab;
