import {
  CodeOutlined,
  DashboardOutlined,
  DatabaseOutlined,
  ExperimentOutlined,
  HomeOutlined,
  LoginOutlined,
  LogoutOutlined,
  PartitionOutlined,
  SettingOutlined,
  TeamOutlined,
  UnorderedListOutlined,
  UserAddOutlined,
  UserOutlined,
} from "@ant-design/icons";
import { Button, Card, Spin, Tag, Typography } from "antd";
import type { MenuProps } from "antd";
import { useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import AppShell from "@/layouts/AppShell";
import { useCoreNavItems } from "@/layouts/useCoreNavItems";
import { CORE_NAV_PATHS, isCoreNavKey, resolveMenuKey, roleHomePath, type NavRole } from "@/config/coreNav";
import { DEVELOPER_NAV_ITEMS, getDeveloperNavItem, isDeveloperPath } from "@/config/developerRoutes";
import { buildBreadcrumb } from "@/config/breadcrumbs";
import { getPageTitleKey } from "@/config/pages";
import { RESEARCH_START, researchMenu, researchMode } from "@/config/researchMode";
import { SidebarSlotContext, type SidebarSlot } from "@/layouts/sidebarSlot";
import { useAuth } from "@/contexts/AuthContext";

const DEVELOPER_ICON_MAP: Record<string, React.ReactNode> = {
  "developer-hannom": <CodeOutlined />,
  "developer-settings": <SettingOutlined />,
  "developer-storage": <DatabaseOutlined />,
  "developer-logs": <UnorderedListOutlined />,
};

/**
 * Layout duy nhất cho Guest/User/Admin: menu + ô tài khoản do VAI TRÒ người
 * đang đăng nhập quyết định, không do tiền tố URL. Trước đây mỗi vùng URL
 * (/, /user, /admin) có layout riêng nên Admin mở trang dùng chung (tải lên,
 * hướng dẫn, chi tiết bản ghi…) bị mất menu Admin, User/Admin mở link công
 * khai bị rơi về menu Guest. Quyền truy cập vẫn kiểm tra theo route
 * (ProtectedRoute/AdminRoute trong App.tsx).
 */
const RoleLayout = () => {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const { user, isAuthenticated, isAdmin, isLoading, logout } = useAuth();
  const [menuOpenKeys, setMenuOpenKeys] = useState<string[]>([]);
  const [slot, setSlot] = useState<SidebarSlot | null>(null);

  const role: NavRole = isAdmin ? "admin" : isAuthenticated ? "user" : "guest";
  const research = researchMode();

  useEffect(() => {
    if (research) {
      setMenuOpenKeys(researchMenu().map((group) => group.key));
      return;
    }
    setMenuOpenKeys(isDeveloperPath(location.pathname) ? ["developer"] : []);
  }, [location.pathname, research]);

  const coreNavItems = useCoreNavItems();
  const developerItem = getDeveloperNavItem(location.pathname);

  const menuItems = useMemo((): MenuProps["items"] => {
    // Chế độ nghiên cứu: một menu chung cho mọi vai trò.
    if (research) {
      return researchMenu().map((group) => ({
        key: group.key,
        label: group.label,
        icon: group.key === "research-pipeline" ? <PartitionOutlined /> : <ExperimentOutlined />,
        // Chỉ đưa key/label vào menu; desc, admin dành cho trang chủ (antd sẽ ghi trường lạ ra DOM).
        children: group.children.map(({ key, label }) => ({ key, label })),
      }));
    }
    if (role === "guest") return coreNavItems;
    const items: MenuProps["items"] = [
      {
        key: "dashboard",
        icon: <DashboardOutlined />,
        label:
          role === "admin"
            ? t("adminDashboard.title", { defaultValue: "Tổng quan" })
            : t("pages.userDashboard.title", { defaultValue: "Tổng quan" }),
      },
      ...coreNavItems,
      { key: "profile", icon: <UserOutlined />, label: t("profile.title", { defaultValue: "Tài khoản" }) },
    ];
    if (role === "admin") {
      items.push(
        { key: "history", icon: <UnorderedListOutlined />, label: t("adminHistory.title", { defaultValue: "Lịch sử" }) },
        { key: "users", icon: <TeamOutlined />, label: t("admin.menuUsers", { defaultValue: "Thành viên" }) },
        {
          key: "developer",
          icon: <CodeOutlined />,
          label: t("admin.developer.menu", { defaultValue: "Công cụ nghiên cứu" }),
          children: DEVELOPER_NAV_ITEMS.map((item) => ({
            key: item.key,
            icon: DEVELOPER_ICON_MAP[item.key],
            label: t(item.labelKey, { defaultValue: item.labelDefault }),
          })),
        },
      );
    }
    return items;
  }, [research, role, coreNavItems, t]);

  const handleMenuClick: MenuProps["onClick"] = ({ key }) => {
    if (research) return navigate(key);
    if (isCoreNavKey(key)) return navigate(CORE_NAV_PATHS[role][key]);
    if (key === "dashboard") return navigate(roleHomePath(role));
    if (key === "profile") return navigate("/user/profile");
    if (key === "history") return navigate("/admin/history");
    if (key === "users") return navigate("/admin/users");
    const devRoute = DEVELOPER_NAV_ITEMS.find((item) => item.key === key);
    if (devRoute) navigate(devRoute.path);
  };

  // Chế độ nghiên cứu: tiêu đề = tên web (bấm về trang chủ) › tên trang, thay cho dòng breadcrumb "Trang chủ".
  const researchPageLabel = researchMenu()
    .flatMap((g) => g.children)
    .find((c) => location.pathname === c.key || location.pathname.startsWith(`${c.key}/`))?.label;
  const pageTitle = research ? (
    <>
      <Link to={RESEARCH_START} style={{ color: "inherit" }}>
        {t("common.appName")}
      </Link>
      {researchPageLabel && <span style={{ fontWeight: 400, opacity: 0.75 }}> › {researchPageLabel}</span>}
    </>
  ) : developerItem ? (
    t(developerItem.breadcrumbKey, { defaultValue: developerItem.breadcrumbDefault })
  ) : location.pathname === "/" ? (
    t("docReader.pageTitle", { defaultValue: "Phòng đọc tư liệu gia phả" })
  ) : (
    t(getPageTitleKey(location.pathname), { defaultValue: t("common.appName") })
  );

  const breadcrumbItems = useMemo(
    () =>
      buildBreadcrumb(location.pathname, location.search, role, (key, defaultValue) => t(key, { defaultValue })).map((crumb) => ({
        title: crumb.to ? <Link to={crumb.to}>{crumb.label}</Link> : crumb.label,
      })),
    [location.pathname, location.search, role, t],
  );

  if (isLoading) {
    // Chưa biết vai trò — không hiện tạm menu Guest rồi đổi (nhấp nháy).
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Spin size="large" />
      </div>
    );
  }

  const panel = {
    guest: {
      title: t("common.appName"),
      subtitle: t("guide.zone.public", { defaultValue: "Khách" }),
    },
    user: { title: t("user.panelTitle", { defaultValue: "Tài khoản" }), subtitle: user?.full_name },
    admin: {
      title: t("admin.panelTitle", { defaultValue: "Admin" }),
      subtitle: t("admin.panelSubtitle", { defaultValue: "Quản trị hệ thống" }),
    },
  }[role];
  // Chế độ nghiên cứu: sidebar chỉ ghi tên web, bấm vào là về trang chủ (không ghi vai trò, không "Public").
  const researchPanel = {
    title: (
      <Link to={RESEARCH_START} style={{ color: "inherit" }}>
        {t("common.appName")}
      </Link>
    ),
  };

  // Khách thấy nút đăng nhập (không mời đăng ký), ai đã đăng nhập thấy đăng xuất. Về trang chủ: bấm tên web.
  // Đặt ngay dưới tên web, kèm nhãn chế độ: khách chỉ xem, đăng nhập rồi mới chốt / sửa.
  const researchAccountSlot = (
    <>
      {isAuthenticated ? (
        <Button block shape="round" icon={<LogoutOutlined />} danger onClick={logout}>
          {t("auth.logout", { defaultValue: "Đăng xuất" })}
        </Button>
      ) : (
        <Button
          block
          shape="round"
          type="primary"
          icon={<LoginOutlined />}
          onClick={() => navigate("/login", { state: { from: location.pathname + location.search } })}
        >
          {t("auth.loginBtn", { defaultValue: "Đăng nhập" })}
        </Button>
      )}
      <Tag variant="filled" className="!m-0 !rounded-full !px-3 !py-0.5">
        Chế độ: {isAuthenticated ? "Đối soát" : "Chỉ xem"}
      </Tag>
    </>
  );

  const accountSlot = research ? null : role === "guest" ? (
    <>
      <Button block type="primary" icon={<LoginOutlined />} onClick={() => navigate("/login")}>
        {t("auth.loginBtn", { defaultValue: "Đăng nhập" })}
      </Button>
      <Button block icon={<UserAddOutlined />} onClick={() => navigate("/register")}>
        {t("auth.registerBtn", { defaultValue: "Đăng ký" })}
      </Button>
    </>
  ) : (
    <>
      {role === "admin" && (
        <>
          <Card size="small" className="!bg-primary !text-primary-foreground !border-none">
            <Typography.Text className="!text-primary-foreground text-xs block mb-2">
              {t("guide.needHelp", { defaultValue: "Cần hỗ trợ?" })}
            </Typography.Text>
            <Button block size="small" onClick={() => navigate(CORE_NAV_PATHS.admin.guide)}>
              {t("guide.openGuide", { defaultValue: "Hướng dẫn" })}
            </Button>
          </Card>
          <Button block icon={<HomeOutlined />} onClick={() => navigate(roleHomePath(role))}>
            {t("common.backHome", { defaultValue: "Trang chủ" })}
          </Button>
        </>
      )}
      <Button block icon={<LogoutOutlined />} danger onClick={logout}>
        {t("auth.logout", { defaultValue: "Đăng xuất" })}
      </Button>
    </>
  );

  return (
    <SidebarSlotContext.Provider value={setSlot}>
      <AppShell
        panelTitle={research ? researchPanel.title : panel.title}
        panelSubtitle={research ? slot?.subtitle : panel.subtitle}
        menuItems={menuItems}
        selectedKeys={[research ? location.pathname : resolveMenuKey(location.pathname)]}
        openKeys={menuOpenKeys}
        onOpenChange={setMenuOpenKeys}
        onMenuClick={handleMenuClick}
        accountSlot={accountSlot}
        headerExtra={
          role === "admin" ? (
            <Typography.Text type="secondary">
              {user?.full_name} · {user?.role}
            </Typography.Text>
          ) : undefined
        }
        breadcrumbItems={research ? [] : breadcrumbItems}
        sidebarTop={research ? researchAccountSlot : undefined}
        sidebarExtra={research ? slot?.extra : undefined}
        pageTitle={pageTitle}
      />
    </SidebarSlotContext.Provider>
  );
};

export default RoleLayout;
