import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { errorMessage } from "../../shared/api/errors";
import { useAuth } from "../../shared/auth";
import { money, ProductImage } from "../../shared/catalog";
import { basketItem, useBasket } from "./basketContext";
import "./orders.css";

type Order = {
  id: string;
  status: string;
  subtotal?: number;
  shipping_fee?: number;
  discount_amount?: number;
  voucher_code?: string | null;
  total: number;
  payment_method?: string;
  payment_status?: string;
  tracking_code?: string | null;
  recipient: string;
  address: string;
  phone: string;
  created_at: string;
  items: { product_id?: string; variant_name?: string; variant_sku?: string; title: string; quantity: number; price: number }[];
};

type SavedAddress = {
  id: string;
  label: string;
  recipient: string;
  phone: string;
  address: string;
  is_default: boolean;
};

type PricingSummary = {
  voucher_code: string | null;
  subtotal: number;
  shipping_fee: number;
  discount_amount: number;
  total: number;
};

const statuses: Record<string, string> = {
  pending: "Chờ xử lý",
  confirmed: "Đã xác nhận",
  shipping: "Đang giao hàng",
  fulfilled: "Đã hoàn tất",
  cancelled: "Đã hủy",
};

const paymentStatuses: Record<string, string> = {
  unpaid: "Chưa thanh toán",
  paid: "Đã thanh toán",
  refunded: "Đã hoàn tiền",
};

export function CartPage() {
  const { user } = useAuth();
  const { lines, change, syncing, syncError } = useBasket();
  const subtotal = lines.reduce((sum, line) => sum + line.quantity * line.product.price, 0);
  const shipping = subtotal > 0 && subtotal < 5_000_000 ? 30_000 : 0;
  const total = subtotal + shipping;

  return (
    <section className="page-section">
      <h1>Giỏ hàng</h1>
      {syncError && <p role="alert" className="error">{syncError}</p>}
      {syncing && !lines.length ? <p role="status">Đang tải giỏ hàng…</p> : lines.length === 0 ? (
        <div className="panel empty">
          <p>Giỏ hàng đang trống.</p>
          <Link className="primary" to="/products">Xem sản phẩm</Link>
        </div>
      ) : (
        <div className="checkout-grid">
          <div className="panel">
            {lines.map(({ product, quantity }) => (
              <div className="basket-line" key={product.variant_id ?? product.id}>
                <ProductImage product={product} />
                <div>
                  <Link to={`/product/${product.id}`}>{product.title}</Link>
                  {product.variant_id && <p>{product.variant_name} · {product.variant_sku}</p>}
                  <strong>{money(product.price)}</strong>
                </div>
                <div className="quantity">
                  <button
                    aria-label={`Giảm số lượng ${product.title} ${product.variant_name ?? ""}`}
                    disabled={syncing}
                    onClick={() => change(product, quantity - 1)}
                  >
                    −
                  </button>
                  <span>{quantity}</span>
                  <button
                    aria-label={`Tăng số lượng ${product.title} ${product.variant_name ?? ""}`}
                    disabled={syncing || quantity >= Math.min(product.stock, 20)}
                    onClick={() => change(product, quantity + 1)}
                  >
                    +
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="panel form-stack">
            <h2>Tóm tắt đơn hàng</h2>
            <p>Tạm tính: <strong>{money(subtotal)}</strong></p>
            <p>Phí giao hàng dự kiến: <strong>{shipping ? money(shipping) : "Miễn phí (đơn từ 5.000.000 ₫)"}</strong></p>
            <strong className="detail-price">{money(total)}</strong>
            {syncing ? <p role="status">Đang cập nhật giỏ hàng…</p> : user ? (
              <Link className="primary" to="/checkout">Tiến hành đặt hàng</Link>
            ) : (
              <>
                <p>Đăng nhập để đồng bộ giỏ hàng, áp mã giảm giá và chọn phương thức thanh toán.</p>
                <Link className="primary" to="/login" state={{ from: { pathname: "/checkout" } }}>
                  Đăng nhập để đặt hàng
                </Link>
              </>
            )}
            <Link className="secondary" to="/products">Tiếp tục mua sắm</Link>
          </div>
        </div>
      )}
    </section>
  );
}

export function CheckoutPage() {
  const { api, user } = useAuth();
  const { lines, clear, syncing, syncError } = useBasket();
  const navigate = useNavigate();
  const requestId = useRef("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [addresses, setAddresses] = useState<SavedAddress[]>([]);
  const [recipient, setRecipient] = useState("");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [paymentMethod, setPaymentMethod] = useState<"cod" | "vnpay_sandbox">("cod");
  const [voucherInput, setVoucherInput] = useState("");
  const [voucherNotice, setVoucherNotice] = useState("");
  const [appliedVoucher, setAppliedVoucher] = useState<{ signature: string; summary: PricingSummary } | null>(null);

  const subtotal = lines.reduce((sum, line) => sum + line.quantity * line.product.price, 0);
  const basketSignature = lines.map(line => `${line.product.id}:${line.product.variant_id ?? ""}:${line.quantity}:${line.product.price}`).join("|");
  const activeVoucher = appliedVoucher?.signature === basketSignature ? appliedVoucher.summary : null;
  const defaultShipping = subtotal > 0 && subtotal < 5_000_000 ? 30_000 : 0;
  const effectiveShipping = activeVoucher ? activeVoucher.shipping_fee : defaultShipping;
  const effectiveDiscount = activeVoucher ? activeVoucher.discount_amount : 0;
  const effectiveTotal = Math.max(0, subtotal + effectiveShipping - effectiveDiscount);

  useEffect(() => {
    requestId.current = "";
  }, [basketSignature]);

  useEffect(() => {
    if (user?.role !== "customer") return;
    const abort = new AbortController();
    api
      .get("/api/shop/addresses", { signal: abort.signal })
      .then(({ data }: { data: SavedAddress[] }) => {
        setAddresses(data);
        const preferred = data.find(item => item.is_default) ?? data[0];
        if (preferred) {
          setRecipient(prev => prev || preferred.recipient);
          setPhone(prev => prev || preferred.phone);
          setAddress(prev => prev || preferred.address);
        }
      })
      .catch(() => void 0);
    return () => abort.abort();
  }, [api, user]);

  async function previewVoucher() {
    if (!voucherInput.trim()) {
      setAppliedVoucher(null);
      setVoucherNotice("");
      return;
    }
    setVoucherNotice("");
    try {
      const { data } = await api.post("/api/shop/vouchers/preview", {
        code: voucherInput.trim(),
        subtotal,
      });
      setAppliedVoucher({ signature: basketSignature, summary: data });
      setVoucherNotice(`Đã áp dụng mã ${data.voucher_code} (-${money(data.discount_amount)}).`);
    } catch (err) {
      setAppliedVoucher(null);
      setVoucherNotice(errorMessage(err, "Không thể áp dụng mã giảm giá."));
    }
  }

  async function checkout(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    requestId.current ||= crypto.randomUUID();
    try {
      const { data } = await api.post("/api/shop/orders", {
        recipient,
        phone,
        address,
        payment_method: paymentMethod,
        voucher_code: activeVoucher?.voucher_code ?? null,
        request_id: requestId.current,
        items: lines.map(line => ({ ...basketItem(line), expected_price: line.product.price })),
      });
      requestId.current = "";
      clear();
      if (paymentMethod === "vnpay_sandbox") {
        navigate(`/payment/sandbox/${data.id}`);
      } else {
        navigate("/orders", { state: { success: true } });
      }
    } catch (err) {
      setError(errorMessage(err, "Không thể đặt hàng. Vui lòng thử lại."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="page-section">
      <div className="section-title">
        <h1>Đặt hàng</h1>
        <Link to="/cart">← Quay lại giỏ hàng</Link>
      </div>
      {syncError ? <p role="alert" className="error">{syncError}</p> : syncing ? (
        <p role="status">Đang đồng bộ giỏ hàng…</p>
      ) : lines.length === 0 ? (
        <div className="panel empty">
          <p>Giỏ hàng đang trống. Vui lòng chọn sản phẩm trước khi đặt hàng.</p>
          <Link className="primary" to="/products">Xem sản phẩm</Link>
        </div>
      ) : (
        <div className="checkout-grid">
          <div className="panel form-stack">
            <h2>Sản phẩm đặt mua ({lines.reduce((sum, l) => sum + l.quantity, 0)})</h2>
            {lines.map(({ product, quantity }) => (
              <div className="basket-line" key={product.variant_id ?? product.id}>
                <ProductImage product={product} />
                <div>
                  <Link to={`/product/${product.id}`}>{product.title}</Link>
                  {product.variant_id && <p>{product.variant_name} · {product.variant_sku}</p>}
                  <p>Số lượng: {quantity} × {money(product.price)}</p>
                </div>
                <strong>{money(product.price * quantity)}</strong>
              </div>
            ))}
          </div>

          {!user ? (
            <div className="panel form-stack">
              <h2>Tiến hành đặt hàng</h2>
              <p>Tạm tính: <strong>{money(subtotal)}</strong></p>
              <p>Phí giao hàng dự kiến: <strong>{effectiveShipping ? money(effectiveShipping) : "Miễn phí"}</strong></p>
              <strong className="detail-price">{money(effectiveTotal)}</strong>
              <p>Đăng nhập để đồng bộ giỏ hàng, áp mã giảm giá và chọn phương thức thanh toán.</p>
              <Link className="primary" to="/login" state={{ from: { pathname: "/cart" } }}>
                Đăng nhập để đặt hàng
              </Link>
            </div>
          ) : (
            <form className="panel form-stack" onSubmit={checkout}>
              <h2>Thông tin giao hàng</h2>
              {addresses.length > 0 && (
                <label>
                  Chọn từ sổ địa chỉ
                  <select
                    defaultValue=""
                    onChange={e => {
                      const chosen = addresses.find(a => a.id === e.target.value);
                      if (chosen) {
                        setRecipient(chosen.recipient);
                        setPhone(chosen.phone);
                        setAddress(chosen.address);
                      }
                    }}
                  >
                    <option value="">-- Nhập thủ công hoặc chọn địa chỉ đã lưu --</option>
                    {addresses.map(item => (
                      <option key={item.id} value={item.id}>
                        {item.label}: {item.recipient} · {item.phone}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              <label>
                Họ tên người nhận
                <input
                  name="recipient"
                  value={recipient}
                  onChange={e => setRecipient(e.target.value)}
                  required
                  minLength={2}
                  maxLength={120}
                  autoComplete="shipping name"
                />
              </label>
              <label>
                Điện thoại
                <input
                  name="phone"
                  type="tel"
                  value={phone}
                  onChange={e => setPhone(e.target.value)}
                  required
                  pattern="\+?[0-9]{9,15}"
                  autoComplete="shipping tel"
                />
              </label>
              <label>
                Địa chỉ giao hàng
                <textarea
                  name="address"
                  value={address}
                  onChange={e => setAddress(e.target.value)}
                  required
                  minLength={8}
                  maxLength={500}
                  autoComplete="shipping street-address"
                />
              </label>

              <label>
                Phương thức thanh toán
                <select
                  name="payment_method"
                  value={paymentMethod}
                  onChange={e => setPaymentMethod(e.target.value === "vnpay_sandbox" ? "vnpay_sandbox" : "cod")}
                >
                  <option value="cod">Thanh toán khi nhận hàng (COD)</option>
                  <option value="vnpay_sandbox">Thanh toán online Sandbox (VNPay / QR)</option>
                </select>
              </label>

              <div className="button-row">
                <input
                  aria-label="Mã giảm giá"
                  placeholder="Mã giảm giá (vd: TECHNOVA5, GIAM200K)"
                  value={voucherInput}
                  onChange={e => setVoucherInput(e.target.value)}
                  maxLength={40}
                />
                <button type="button" className="secondary" disabled={busy} onClick={() => void previewVoucher()}>
                  Áp dụng
                </button>
              </div>
              {voucherNotice && <p role="status">{voucherNotice}</p>}

              <p>Tạm tính: {money(subtotal)}</p>
              <p>Phí giao hàng: {effectiveShipping ? money(effectiveShipping) : "Miễn phí (đơn từ 5.000.000 ₫)"}</p>
              {effectiveDiscount > 0 && <p>Giảm giá: −{money(effectiveDiscount)}</p>}
              <strong className="detail-price">{money(effectiveTotal)}</strong>
              {error && <p role="alert" className="error">{error}</p>}
              <button className="primary" disabled={busy}>
                {busy ? "Đang đặt hàng…" : paymentMethod === "vnpay_sandbox" ? "Đặt hàng & Thanh toán online" : "Đặt hàng"}
              </button>
            </form>
          )}
        </div>
      )}
    </section>
  );
}

export function OrdersPage({ operations = false }: { operations?: boolean }) {
  const { api } = useAuth();
  const location = useLocation();
  const [orders, setOrders] = useState<Order[]>();
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [trackingInputs, setTrackingInputs] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const size = 15;
  const base = operations ? "/api/shop/operations/orders" : "/api/shop/orders";

  useEffect(() => {
    const controller = new AbortController();
    const params: Record<string, string | number> = { page, size };
    if (statusFilter) params.status = statusFilter;
    if (operations && searchQuery.trim()) params.q = searchQuery.trim();
    api
      .get(base, { params, signal: controller.signal })
      .then(res => {
        setOrders(res.data);
        setTotal(Number(res.headers["x-total-count"] ?? res.data.length));
        setError("");
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("Không tải được đơn hàng.");
      });
    return () => controller.abort();
  }, [api, base, operations, page, searchQuery, statusFilter]);

  async function update(id: string, status: string, trackingCode?: string) {
    setBusy(id);
    setError("");
    try {
      const { data } = operations
        ? await api.patch(`${base}/${id}`, { status, tracking_code: trackingCode || undefined })
        : await api.post(`${base}/${id}/cancel`);
      setOrders(previous => previous?.map(order => (order.id === id ? data : order)));
    } catch (err) {
      setError(errorMessage(err, "Không thể cập nhật đơn."));
    } finally {
      setBusy("");
    }
  }

  return (
    <section className="page-section">
      <h1>{operations ? "Xử lý đơn hàng" : "Đơn hàng của tôi"}</h1>
      {!operations && location.state?.success && (
        <p role="status">Đã ghi nhận đơn hàng. Cửa hàng sẽ xử lý sớm nhất.</p>
      )}
      {!operations && location.state?.cancelled && (
        <p role="status">Đã hủy giao dịch thanh toán và hoàn lại tồn kho.</p>
      )}

      <div className="button-row" style={{ marginBottom: "1rem" }}>
        <select
          aria-label="Lọc trạng thái đơn"
          value={statusFilter}
          onChange={e => {
            setPage(1);
            setStatusFilter(e.target.value);
          }}
        >
          <option value="">Tất cả trạng thái</option>
          {Object.entries(statuses).map(([key, label]) => (
            <option key={key} value={key}>{label}</option>
          ))}
        </select>
        {operations && (
          <input
            aria-label="Tìm theo tên, SĐT hoặc mã vận đơn"
            placeholder="Tìm tên người nhận, SĐT, mã vận đơn…"
            value={searchQuery}
            onChange={e => {
              setPage(1);
              setSearchQuery(e.target.value);
            }}
          />
        )}
      </div>

      {error && <p className="error" role="alert">{error}</p>}
      {!orders ? (
        !error && <p>Đang tải…</p>
      ) : orders.length === 0 ? (
        <p>Chưa có đơn hàng phù hợp.</p>
      ) : (
        <div className="record-list">
          {orders.map(order => (
            <article className="panel record" key={order.id}>
              <div className="section-title">
                <h2>Đơn {order.id.slice(0, 8)}</h2>
                <span className="status">{statuses[order.status] ?? order.status}</span>
              </div>
              <p>
                {new Date(order.created_at).toLocaleString("vi-VN")} ·{" "}
                {order.payment_method === "vnpay_sandbox" ? "VNPay Sandbox" : "COD"} ·{" "}
                {paymentStatuses[order.payment_status ?? "unpaid"] ?? order.payment_status}
                {order.tracking_code && <> · Mã vận đơn: <strong>{order.tracking_code}</strong></>}
              </p>
              <p>{order.recipient} · {order.phone} · {order.address}</p>
              <ul>
                {order.items.map((item, index) => (
                  <li key={index}>
                    {item.title}
                    {item.variant_name && ` · ${item.variant_name} (${item.variant_sku})`}
                    {" "}× {item.quantity} · {money(item.price)}
                  </li>
                ))}
              </ul>
              <p>
                {Boolean(order.shipping_fee) && <>Phí giao: {money(order.shipping_fee ?? 0)} · </>}
                {Boolean(order.discount_amount) && (
                  <>Giảm giá ({order.voucher_code}): −{money(order.discount_amount ?? 0)} · </>
                )}
                <strong>Tổng cộng: {money(order.total)}</strong>
              </p>

              <div className="button-row">
                {!operations && order.status === "pending" && order.payment_method === "vnpay_sandbox" && order.payment_status !== "paid" && (
                  <Link className="primary" to={`/payment/sandbox/${order.id}`}>Thanh toán ngay</Link>
                )}
                {operations && order.status === "pending" && (
                  <button
                    className="primary"
                    disabled={busy === order.id}
                    onClick={() => void update(order.id, "confirmed")}
                  >
                    Xác nhận đơn
                  </button>
                )}
                {operations && (order.status === "pending" || order.status === "confirmed") && (
                  <>
                    <input
                      aria-label={`Mã vận đơn cho ${order.id.slice(0, 8)}`}
                      placeholder="Mã vận đơn (tùy chọn)"
                      value={trackingInputs[order.id] ?? order.tracking_code ?? ""}
                      onChange={e => setTrackingInputs(prev => ({ ...prev, [order.id]: e.target.value }))}
                    />
                    <button
                      className="secondary"
                      disabled={busy === order.id}
                      onClick={() => void update(order.id, "shipping", trackingInputs[order.id])}
                    >
                      Chuyển giao hàng
                    </button>
                  </>
                )}
                {operations && ["pending", "confirmed", "shipping"].includes(order.status) && (
                  <button
                    className="primary"
                    disabled={busy === order.id}
                    onClick={() => void update(order.id, "fulfilled")}
                  >
                    Hoàn tất đơn
                  </button>
                )}
                {((operations && ["pending", "confirmed", "shipping"].includes(order.status)) ||
                  (!operations && ["pending", "confirmed"].includes(order.status))) && (
                  <button
                    className="secondary"
                    disabled={busy === order.id}
                    onClick={() => {
                      if (confirm("Bạn muốn hủy đơn hàng này?")) void update(order.id, "cancelled");
                    }}
                  >
                    Hủy đơn
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}

      {total > size && (
        <nav className="pager" aria-label="Phân trang đơn hàng">
          <button type="button" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>Trước</button>
          <span>Trang {page} / {Math.ceil(total / size)}</span>
          <button type="button" disabled={page * size >= total} onClick={() => setPage(p => p + 1)}>Sau</button>
        </nav>
      )}
    </section>
  );
}
