import { useLayoutEffect } from "react";
import { BrowserRouter, Link, Route, Routes, useLocation, useNavigate, useNavigationType, useSearchParams } from "react-router-dom";
import { ArrowRight, Headphones, LogIn, LogOut, Package, Search, ShoppingBag, UserRound, Zap } from "lucide-react";
import { AuthProvider, useAuth } from "./shared/auth";
import { categoryItems } from "./shared/catalog";
import { Access, Account, ProfilePage } from "./features/accounts";
import { Assistant, AssistantAdmin } from "./features/assistant";
import {
  AdminLayout,
  Backoffice,
  Inventory,
  ManageAccounts,
  ManageCategoriesPage,
  ManageVouchersPage,
  RevenueReportPage,
  StaffInventoryPage,
  StaffReviewsPage,
} from "./features/backoffice";
import { Catalog, ComparePage, CompareProvider, CompareTray, HomePage, MyReviewsPage, ProductPage, WishlistPage } from "./features/catalog";
import { BasketProvider, CartPage, CheckoutPage, OrdersPage, SandboxPaymentPage, useBasket } from "./features/orders";
import { PoliciesPage } from "./features/policies";
import { Support } from "./features/support";
import "./App.css";

const customers = ["customer"];
const allRoles = ["customer", "staff", "admin"];
const staff = ["staff", "admin"];
const admins = ["admin"];

function isBackoffice(path: string) {
  return path.startsWith("/operations") || path.startsWith("/manage");
}

function Header() {
  const { user, logout } = useAuth();
  const { lines } = useBasket();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const quantity = lines.reduce((total, line) => total + line.quantity, 0);
  const { pathname } = useLocation();
  const activeCategory = params.get("category") ?? "";
  const inBackoffice = isBackoffice(pathname);

  return (
    <header className="site-header">
      <div className="shell header-content">
        <Link className="wordmark" to="/" aria-label="TechNova trang chủ">
          <span>
            <Zap fill="currentColor" size={18} aria-hidden="true" />
          </span>
          Tech<b>Nova</b>
        </Link>

        {!inBackoffice && <form
          className="site-search"
          key={params.get("q") || ""}
          onSubmit={e => {
            e.preventDefault();
            const q = String(new FormData(e.currentTarget).get("q") ?? "").trim();
            navigate(q ? `/products?q=${encodeURIComponent(q)}` : "/products");
          }}
        >
          <Search size={17} aria-hidden="true" />
          <input
            name="q"
            type="search"
            aria-label="Tìm sản phẩm"
            placeholder="Tìm điện thoại, laptop, phụ kiện…"
            maxLength={120}
            defaultValue={params.get("q") ?? ""}
          />
          <button type="submit" aria-label="Tìm kiếm">
            <ArrowRight size={16} aria-hidden="true" />
          </button>
        </form>}

        <nav className="header-actions" aria-label="Tài khoản">
          {user ? (
            <>
              {user.role === "customer" ? (
                <Link to="/orders">
                  <Package size={18} aria-hidden="true" />
                  <span>Đơn hàng</span>
                </Link>
              ) : (
                <Link to="/operations">
                  <UserRound size={18} aria-hidden="true" />
                  <span>Quản lý</span>
                </Link>
              )}
              <Link to="/profile">
                <UserRound size={18} aria-hidden="true" />
                <span>Tài khoản</span>
              </Link>
              <button type="button" onClick={logout} aria-label="Thoát tài khoản">
                <LogOut size={16} aria-hidden="true" />
                <span>Thoát</span>
              </button>
            </>
          ) : (
            <Link to="/login">
              <LogIn size={18} aria-hidden="true" />
              <span>Đăng nhập</span>
            </Link>
          )}
          {(!user || user.role === "customer") && (
            <Link className="basket-link" to="/cart" aria-label={`Giỏ hàng, ${quantity} sản phẩm`}>
              <ShoppingBag size={18} aria-hidden="true" />
              <span>Giỏ hàng</span>
              {quantity > 0 && <b>{quantity}</b>}
            </Link>
          )}
        </nav>
      </div>

      {!inBackoffice && (pathname !== "/products" || params.get("q")) && (
        <div className={pathname === "/" ? "header-nav home-nav" : "header-nav"}>
        <nav className="shell" aria-label="Danh mục sản phẩm">
          <Link to="/products">
            <span>Sản phẩm</span>
          </Link>
          {categoryItems.map(({ name, icon: Icon }) => {
            const isActive = activeCategory === name;
            return (
              <Link
                className={isActive ? "active" : ""}
                aria-current={isActive ? "page" : undefined}
                key={name}
                to={`/products?category=${encodeURIComponent(name)}`}
              >
                <Icon size={16} strokeWidth={1.85} aria-hidden="true" />
                <span>{name}</span>
              </Link>
            );
          })}
          {user?.role === "customer" && (
            <>
              <Link className="help-link" to="/wishlist">
                <span>Yêu thích</span>
              </Link>
              <Link className="help-link" to="/reviews">
                <span>Đánh giá</span>
              </Link>
              <Link className="help-link" to="/support">
                <Headphones size={16} aria-hidden="true" />
                <span>Hỗ trợ</span>
              </Link>
            </>
          )}
        </nav>
        </div>
      )}
    </header>
  );
}

function Footer() {
  const { user } = useAuth();
  return (
    <footer className="site-footer">
      <div className="shell">
        <div className="footer-grid">
          <div className="footer-brand">
            <Link to="/" className="wordmark">
              <span>
                <Zap fill="currentColor" size={17} aria-hidden="true" />
              </span>
              Tech<b>Nova</b>
            </Link>
            <p>
              Điện thoại, máy tính và phụ kiện cho học tập, làm việc và giải trí.
            </p>
          </div>

          <div className="footer-col">
            <h3>Danh mục sản phẩm</h3>
            <div className="footer-links">
              {categoryItems.map(({ name }) => (
                <Link key={name} to={`/products?category=${encodeURIComponent(name)}`}>
                  {name}
                </Link>
              ))}
            </div>
          </div>

          <div className="footer-col">
            <h3>Chính sách &amp; Hỗ trợ</h3>
            <div className="footer-links single-col">
              <Link to="/policies?tab=warranty">Chính sách bảo hành</Link>
              <Link to="/policies?tab=returns">Chính sách đổi trả 1 đổi 1</Link>
              <Link to="/policies?tab=shipping">Giao hàng &amp; Thanh toán</Link>
              <Link to="/policies?tab=privacy">Bảo mật thông tin</Link>
            </div>
          </div>

          <div className="footer-col">
            <h3>Tài khoản &amp; Mua sắm</h3>
            <div className="footer-links single-col">
              {(!user || user.role === "customer") && <Link to="/cart">Giỏ hàng</Link>}
              {user?.role === "customer" ? (
                <>
                  <Link to="/orders">Đơn hàng của tôi</Link>
                  <Link to="/reviews">Đánh giá của tôi</Link>
                  <Link to="/assistant">Trợ lý mua sắm</Link>
                  <Link to="/support">Hỗ trợ khách hàng</Link>
                </>
              ) : user ? (
                <Link to="/operations">Bảng quản lý cửa hàng</Link>
              ) : (
                <>
                  <Link to="/login">Đăng nhập</Link>
                  <Link to="/register">Tạo tài khoản</Link>
                </>
              )}
            </div>
          </div>
        </div>

        <div className="footer-bottom">
          <span>TechNova · Cửa hàng công nghệ</span>
          <span>Điện thoại · Laptop · Máy tính bảng · Linh kiện PC · Phụ kiện</span>
        </div>
      </div>
    </footer>
  );
}

function ProductDetailRoute() {
  const { add } = useBasket();
  return <ProductPage onAddToCart={add} />;
}

function AssistantRoute() {
  const { add } = useBasket();
  return <Assistant onAddToCart={add} />;
}

function Store() {
  const { pathname } = useLocation();
  const navigationType = useNavigationType();
  useLayoutEffect(() => {
    if (navigationType !== "POP") window.scrollTo({ top: 0, behavior: "instant" });
  }, [pathname, navigationType]);
  const { user } = useAuth();
  const account = String(user?.id ?? "guest");
  const inBackoffice = isBackoffice(pathname);
  return (
    <CompareProvider>
      <BasketProvider account={account} key={account}>
        <Header />
      <main className={inBackoffice ? "shell main-shell operations-shell" : "shell main-shell"}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/products" element={<Catalog />} />
          <Route path="/product/:id" element={<ProductDetailRoute />} />
          <Route path="/compare" element={<ComparePage />} />
          <Route path="/policies" element={<PoliciesPage />} />
          <Route path="/wishlist" element={<Access roles={customers}><WishlistPage /></Access>} />
          <Route path="/reviews" element={<Access roles={customers}><MyReviewsPage /></Access>} />
          <Route path="/login" element={<Account key="login" />} />
          <Route path="/register" element={<Account key="register" register />} />
          <Route path="/profile" element={<Access roles={allRoles}><ProfilePage /></Access>} />
          <Route path="/cart" element={<CartPage />} />
          <Route path="/checkout" element={<Access roles={customers}><CheckoutPage /></Access>} />
          <Route path="/payment/sandbox/:orderId" element={<Access roles={customers}><SandboxPaymentPage /></Access>} />
          <Route path="/orders" element={<Access roles={customers}><OrdersPage /></Access>} />
          <Route path="/assistant" element={<AssistantRoute />} />
          <Route path="/support" element={<Access roles={customers}><Support /></Access>} />
          <Route path="/operations" element={<Access roles={staff}><AdminLayout><Backoffice /></AdminLayout></Access>} />
          <Route path="/operations/orders" element={<Access roles={staff}><AdminLayout><OrdersPage operations /></AdminLayout></Access>} />
          <Route path="/operations/inventory" element={<Access roles={staff}><AdminLayout><StaffInventoryPage /></AdminLayout></Access>} />
          <Route path="/operations/reviews" element={<Access roles={staff}><AdminLayout><StaffReviewsPage /></AdminLayout></Access>} />
          <Route path="/operations/support" element={<Access roles={staff}><AdminLayout><Support operations /></AdminLayout></Access>} />
          <Route path="/manage/inventory" element={<Access roles={admins}><AdminLayout><Inventory /></AdminLayout></Access>} />
          <Route path="/manage/categories" element={<Access roles={admins}><AdminLayout><ManageCategoriesPage /></AdminLayout></Access>} />
          <Route path="/manage/vouchers" element={<Access roles={admins}><AdminLayout><ManageVouchersPage /></AdminLayout></Access>} />
          <Route path="/manage/accounts" element={<Access roles={admins}><AdminLayout><ManageAccounts /></AdminLayout></Access>} />
          <Route path="/manage/reports" element={<Access roles={admins}><AdminLayout><RevenueReportPage /></AdminLayout></Access>} />
          <Route path="/manage/assistant" element={<Access roles={admins}><AdminLayout><AssistantAdmin /></AdminLayout></Access>} />
          <Route
            path="*"
            element={
              <section className="page-section panel empty">
                <h1>Không tìm thấy trang</h1>
                <Link className="primary" to="/">Về cửa hàng</Link>
              </section>
            }
          />
        </Routes>
      </main>
      {(pathname === "/products" || pathname.startsWith("/product/")) && (!user || user.role === "customer") && (
        <Link to="/assistant" className="chat-launch" aria-label="Tư vấn sản phẩm">
          <Headphones size={18} aria-hidden="true" />
          <span>Tư vấn sản phẩm</span>
        </Link>
      )}
      <CompareTray />
      {!inBackoffice && <Footer />}
    </BasketProvider>
    </CompareProvider>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Store />
      </AuthProvider>
    </BrowserRouter>
  );
}
