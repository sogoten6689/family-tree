import { ApartmentOutlined, LoginOutlined } from "@ant-design/icons";
import { Alert, Button, Card, Col, Row, Space, Tag, Typography } from "antd";
import { Link, Navigate, useNavigate } from "react-router-dom";

import { PUBLIC_TREES, RESEARCH_ENABLED, researchLanding, visibleResearchNav } from "@/config/researchMode";
import { useAuth } from "@/contexts/AuthContext";

/**
 * Trang chủ chế độ nghiên cứu: một thẻ cho mỗi tính năng đang bật (RESEARCH_ENABLED).
 * Có trang làm việc chính (`menu: false`) thì chuyển thẳng vào đó; chưa bật tính năng nào thì trang để trống.
 */
export default function ResearchHomePage({ enabled = RESEARCH_ENABLED }: { enabled?: readonly string[] }) {
  const { isAuthenticated, isAdmin } = useAuth();
  const navigate = useNavigate();
  const landing = researchLanding(enabled);
  const groups = visibleResearchNav(enabled);
  const showTrees = enabled.includes(PUBLIC_TREES);
  if (landing) return <Navigate to={landing} replace />;
  if (!groups.length && !showTrees) return null;

  return (
    <Space orientation="vertical" size="large" style={{ width: "100%" }}>
      <div>
        <Typography.Title level={2} style={{ marginBottom: 4 }}>
          Gia phả Hán Nôm → cây gia phả
        </Typography.Title>
        <Typography.Paragraph type="secondary" style={{ margin: 0 }}>
          Web nghiên cứu của luận văn: từ ảnh hoặc chữ gia phả Hán Nôm, qua OCR, dịch, dóng hàng và trích xuất người – quan hệ, ra cây gia
          phả. Chọn một tính năng bên dưới hoặc ở menu bên trái.
        </Typography.Paragraph>
      </div>

      {!isAuthenticated && (
        <Alert
          type="info"
          showIcon
          title="Đang xem với tư cách khách"
          description="Một số trang (soát nhãn, sửa) cần đăng nhập. Đăng nhập một lần được giữ 360 ngày trên trình duyệt này."
          action={
            <Button type="primary" icon={<LoginOutlined />} onClick={() => navigate("/login", { state: { from: "/nghien-cuu" } })}>
              Đăng nhập
            </Button>
          }
        />
      )}

      {groups.map((group) => (
        <section key={group.key} aria-labelledby={`nhom-${group.key}`}>
          <Typography.Title level={4} id={`nhom-${group.key}`} style={{ marginBottom: 2 }}>
            {group.label}
          </Typography.Title>
          <Typography.Paragraph type="secondary">{group.desc}</Typography.Paragraph>
          <Row gutter={[16, 16]}>
            {group.children.map((item) => (
              <Col key={item.key} xs={24} sm={12} lg={8}>
                <Link to={item.key} style={{ display: "block", height: "100%" }}>
                  <Card hoverable size="small" style={{ height: "100%" }}
                    title={
                      <Space size={6}>
                        {item.label}
                        {item.admin && !isAdmin && <Tag>cần admin</Tag>}
                      </Space>
                    }>
                    <Typography.Text type="secondary">{item.desc}</Typography.Text>
                  </Card>
                </Link>
              </Col>
            ))}
          </Row>
        </section>
      ))}

      {showTrees && (
      <section aria-labelledby="nhom-gia-pha">
        <Typography.Title level={4} id="nhom-gia-pha" style={{ marginBottom: 2 }}>
          Gia phả
        </Typography.Title>
        <Typography.Paragraph type="secondary">Các cây gia phả công khai, chỉ xem.</Typography.Paragraph>
        <Row gutter={[16, 16]}>
          <Col xs={24} sm={12} lg={8}>
            <Link to={PUBLIC_TREES} style={{ display: "block", height: "100%" }}>
              <Card hoverable size="small" style={{ height: "100%" }} title={<Space size={6}><ApartmentOutlined />Gia phả công khai</Space>}>
                <Typography.Text type="secondary">Danh sách cây gia phả đã dựng, mở từng cây để xem sơ đồ.</Typography.Text>
              </Card>
            </Link>
          </Col>
        </Row>
      </section>
      )}
    </Space>
  );
}
