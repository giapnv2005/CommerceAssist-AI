import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";
import {
  BarChart3,
  Boxes,
  ClipboardList,
  FolderTree,
  Headphones,
  LayoutDashboard,
  MessageSquareText,
  Package,
  Sparkles,
  Tag,
  Users,
} from "lucide-react";
import { useAuth } from "../../shared/auth";
import "./backoffice.css";

const staffMenu = [
  { to: "/operations", label: "Tổng quan", icon: LayoutDashboard, end: true },
  { to: "/operations/orders", label: "Đơn hàng", icon: ClipboardList },
  { to: "/operations/inventory", label: "Tồn kho", icon: Boxes },
  { to: "/operations/reviews", label: "Đánh giá", icon: MessageSquareText },
  { to: "/operations/support", label: "Ticket hỗ trợ", icon: Headphones },
];

const adminMenu = [
  { to: "/manage/inventory", label: "Sản phẩm & Giá", icon: Package },
  { to: "/manage/categories", label: "Danh mục", icon: FolderTree },
  { to: "/manage/vouchers", label: "Khuyến mãi", icon: Tag },
  { to: "/manage/accounts", label: "Tài khoản & NV", icon: Users },
  { to: "/manage/reports", label: "Báo cáo doanh thu", icon: BarChart3 },
  { to: "/manage/assistant", label: "Cấu hình trợ lý", icon: Sparkles },
];

export function AdminLayout({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";

  return (
    <div className="admin-shell">
      <aside className="admin-sidebar panel" aria-label="Điều hướng quản lý">
        <div className="admin-role-badge">
          <strong>{String(user?.username ?? "")}</strong>
          <span>{isAdmin ? "Quản lý (Admin)" : "Nhân viên (Staff)"}</span>
        </div>

        <nav className="admin-nav">
          <div className="admin-nav-group">
            <span className="admin-nav-label">Vận hành</span>
            {staffMenu.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) => `admin-nav-link ${isActive ? "active" : ""}`}
              >
                <Icon size={16} aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            ))}
          </div>

          {isAdmin && (
            <div className="admin-nav-group">
              <span className="admin-nav-label">Quản trị</span>
              {adminMenu.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  className={({ isActive }) => `admin-nav-link ${isActive ? "active" : ""}`}
                >
                  <Icon size={16} aria-hidden="true" />
                  <span>{label}</span>
                </NavLink>
              ))}
            </div>
          )}
        </nav>
      </aside>

      <div className="admin-main">{children}</div>
    </div>
  );
}
