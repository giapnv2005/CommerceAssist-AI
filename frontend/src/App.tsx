import { BrowserRouter, Link, Route, Routes, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowUpRight, Headphones, LogIn, LogOut, Search, ShoppingBag, UserRound, Zap } from "lucide-react";
import { AuthProvider, useAuth } from "./shared/auth";
import { categoryItems } from "./shared/catalog";
import { Access, Account, ProfilePage } from "./features/accounts";
import { Assistant, AssistantAdmin } from "./features/assistant";
import { Backoffice, Inventory, ManageAccounts } from "./features/backoffice";
import { Catalog, ComparePage, ProductPage, WishlistPage } from "./features/catalog";
import { BasketProvider, CheckoutPage, OrdersPage, SandboxPaymentPage, useBasket } from "./features/orders";
import { Support } from "./features/support";
import "./App.css";

const customers = ["customer"];
const allRoles = ["customer", "staff", "admin"];
const staff = ["staff", "admin"];
const admins = ["admin"];

function Header() {
  const { user, logout } = useAuth();
  const { lines } = useBasket();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const quantity = lines.reduce((total, line) => total + line.quantity, 0);
  const activeCategory = params.get("category") ?? "";

  return (
    <header className="site-header">
      <div className="shell header-content">
        <Link className="wordmark" to="/" aria-label="TechNova trang chủ">
          <span>
            <Zap fill="currentColor" size={18} aria-hidden="true" />
          </span>
          Tech<b>Nova</b>
        </Link>

        <form
          className="site-search"
          key={params.get("q") || ""}
          onSubmit={e => {
            e.preventDefault();
            const q = String(new FormData(e.currentTarget).get("q") ?? "").trim();
            navigate(q ? `/?q=${encodeURIComponent(q)}` : "/");
          }}
        >
          <Search size={17} aria-hidden="true" />
          <input
            name="q"
            aria-label="Tìm sản phẩm"
            placeholder="Bạn tìm gì… (điện thoại, laptop, linh kiện)"
            defaultValue={params.get("q") ?? ""}
          />
          <button type="submit" aria-label="Tìm kiếm">
            <ArrowUpRight size={16} aria-hidden="true" />
          </button>
        </form>

        <nav className="header-actions" aria-label="Tài khoản">
          {user ? (
            <>
              {user.role === "customer" ? (
                <Link to="/orders">
                  <UserRound size={18} aria-hidden="true" />
                  <span>Đơn hàng</span>
                </Link>
              ) : (
                <Link to="/operations">
                  <UserRound size={18} aria-hidden="true" />
                  <span>Quản lý</span>
                </Link>
              )}
              <Link to="/profile">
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
            <Link className="basket-link" to="/cart">
              <ShoppingBag size={18} aria-hidden="true" />
              <span>Giỏ hàng</span>
              {quantity > 0 && <b>{quantity}</b>}
            </Link>
          )}
        </nav>
      </div>

      <div className="header-nav">
        <nav className="shell" aria-label="Danh mục sản phẩm">
          {categoryItems.map(({ name, icon: Icon }) => {
            const isActive = activeCategory === name;
            return (
              <Link
                className={isActive ? "active" : ""}
                aria-current={isActive ? "page" : undefined}
                key={name}
                to={`/?category=${encodeURIComponent(name)}`}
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
              <Link className="help-link" to="/support">
                <Headphones size={16} aria-hidden="true" />
                <span>Hỗ trợ</span>
              </Link>
            </>
          )}
          <Link className="help-link" to="/compare">
            <span>So sánh</span>
          </Link>
        </nav>
      </div>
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
              Cửa hàng thiết bị công nghệ với bố cục trực quan, thông số kỹ thuật rõ ràng và trải
              nghiệm mua sắm tối giản.
            </p>
          </div>

          <div className="footer-col">
            <h3>Danh mục sản phẩm</h3>
            <div className="footer-links">
              {categoryItems.map(({ name }) => (
                <Link key={name} to={`/?category=${encodeURIComponent(name)}`}>
                  {name}
                </Link>
              ))}
            </div>
          </div>

          <div className="footer-col">
            <h3>Tài khoản &amp; Mua sắm</h3>
            <div className="footer-links single-col">
              {(!user || user.role === "customer") && <Link to="/cart">Giỏ hàng</Link>}
              {user?.role === "customer" ? (
                <>
                  <Link to="/orders">Đơn hàng của tôi</Link>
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
  const { user } = useAuth();
  const account = String(user?.id ?? "guest");
  return (
    <BasketProvider account={account} key={account}>
      <Header />
      <main className="shell main-shell">
        <Routes>
          <Route path="/" element={<Catalog />} />
          <Route path="/product/:id" element={<ProductDetailRoute />} />
          <Route path="/compare" element={<ComparePage />} />
          <Route path="/wishlist" element={<Access roles={customers}><WishlistPage /></Access>} />
          <Route path="/login" element={<Account key="login" />} />
          <Route path="/register" element={<Account key="register" register />} />
          <Route path="/profile" element={<Access roles={allRoles}><ProfilePage /></Access>} />
          <Route path="/cart" element={<CheckoutPage />} />
          <Route path="/payment/sandbox/:orderId" element={<Access roles={customers}><SandboxPaymentPage /></Access>} />
          <Route path="/orders" element={<Access roles={customers}><OrdersPage /></Access>} />
          <Route path="/assistant" element={<AssistantRoute />} />
          <Route path="/support" element={<Access roles={customers}><Support /></Access>} />
          <Route path="/operations" element={<Access roles={staff}><Backoffice /></Access>} />
          <Route path="/operations/orders" element={<Access roles={staff}><OrdersPage operations /></Access>} />
          <Route path="/operations/support" element={<Access roles={staff}><Support operations /></Access>} />
          <Route path="/manage/inventory" element={<Access roles={admins}><Inventory /></Access>} />
          <Route path="/manage/accounts" element={<Access roles={admins}><ManageAccounts /></Access>} />
          <Route path="/manage/assistant" element={<Access roles={admins}><AssistantAdmin /></Access>} />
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
      {(!user || user.role === "customer") && (
        <Link to="/assistant" className="chat-launch">
          <Headphones size={18} aria-hidden="true" />
          <span>Tư vấn sản phẩm</span>
        </Link>
      )}
      <Footer />
    </BasketProvider>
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
