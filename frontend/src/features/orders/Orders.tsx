import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { errorMessage } from "../../shared/api/errors";
import { useAuth } from "../../shared/auth";
import { money, ProductImage } from "../../shared/catalog";
import { useBasket } from "./basketContext";
import "./orders.css";

type Order = {
  id: string; status: string; total: number; recipient: string; address: string; phone: string; created_at: string;
  items: { title: string; quantity: number; price: number }[];
};
const statuses: Record<string, string> = { pending: "Chờ xử lý", fulfilled: "Đã hoàn tất", cancelled: "Đã hủy" };

export function CheckoutPage() {
  const { api } = useAuth();
  const { lines, change, clear } = useBasket();
  const navigate = useNavigate();
  const requestId = useRef("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function checkout(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    requestId.current ||= crypto.randomUUID();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    try {
      await api.post("/api/shop/orders", {
        ...form, request_id: requestId.current,
        items: lines.map(line => ({ id: line.product.id, quantity: line.quantity })),
      });
      clear();
      navigate("/orders", { state: { success: true } });
    } catch (err) {
      setError(errorMessage(err, "Không thể đặt hàng. Vui lòng thử lại."));
    } finally { setBusy(false); }
  }
  return <section className="page-section"><h1>Giỏ hàng</h1>
    {lines.length === 0 ? <div className="panel empty"><p>Giỏ hàng đang trống.</p><Link className="primary" to="/">Xem sản phẩm</Link></div> :
      <div className="checkout-grid"><div className="panel">
        {lines.map(({ product, quantity }) => <div className="basket-line" key={product.id}>
          <ProductImage product={product} /><div><Link to={`/product/${product.id}`}>{product.title}</Link><strong>{money(product.price)}</strong></div>
          <div className="quantity"><button aria-label={`Giảm số lượng ${product.title}`} disabled={busy} onClick={() => change(product.id, quantity - 1)}>−</button>
          <span>{quantity}</span><button aria-label={`Tăng số lượng ${product.title}`} disabled={busy || quantity >= Math.min(product.stock, 20)} onClick={() => change(product.id, quantity + 1)}>+</button></div>
        </div>)}
      </div><form className="panel form-stack" onSubmit={checkout}>
        <h2>Thông tin giao hàng</h2>
        <label>Họ tên người nhận<input name="recipient" required minLength={2} maxLength={120} autoComplete="shipping name" /></label>
        <label>Điện thoại<input name="phone" type="tel" required pattern="\+?[0-9]{9,15}" autoComplete="shipping tel" /></label>
        <label>Địa chỉ giao hàng<textarea name="address" required minLength={8} maxLength={500} autoComplete="shipping street-address" /></label>
        <p>Thanh toán khi nhận hàng (COD)</p>
        <strong className="detail-price">{money(lines.reduce((sum, line) => sum + line.quantity * line.product.price, 0))}</strong>
        {error && <p role="alert" className="error">{error}</p>}
        <button className="primary" disabled={busy}>{busy ? "Đang đặt hàng…" : "Đặt hàng"}</button>
      </form></div>}
  </section>;
}

export function OrdersPage({ operations = false }: { operations?: boolean }) {
  const { api } = useAuth();
  const location = useLocation();
  const [orders, setOrders] = useState<Order[]>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const base = operations ? "/api/shop/operations/orders" : "/api/shop/orders";
  useEffect(() => {
    const controller = new AbortController();
    api.get(base, { signal: controller.signal }).then(({ data }) => setOrders(data))
      .catch(() => { if (!controller.signal.aborted) setError("Không tải được đơn hàng."); });
    return () => controller.abort();
  }, [api, base]);
  async function update(id: string, status: string) {
    setBusy(id); setError("");
    try {
      const { data } = operations ? await api.patch(`${base}/${id}`, { status }) : await api.post(`${base}/${id}/cancel`);
      setOrders(previous => previous?.map(order => order.id === id ? data : order));
    } catch (err) { setError(errorMessage(err, "Không thể cập nhật đơn.")); }
    finally { setBusy(""); }
  }
  return <section className="page-section"><h1>{operations ? "Xử lý đơn hàng" : "Đơn hàng của tôi"}</h1>
    {!operations && location.state?.success && <p role="status">Đã đặt hàng. Cửa hàng sẽ xử lý đơn của bạn.</p>}
    {error && <p className="error" role="alert">{error}</p>}
    {!orders ? !error && <p>Đang tải…</p> : orders.length === 0 ? <p>Chưa có đơn hàng.</p> :
      <div className="record-list">{orders.map(order => <article className="panel record" key={order.id}>
        <div className="section-title"><h2>Đơn {order.id.slice(0, 8)}</h2><span className="status">{statuses[order.status]}</span></div>
        <p>{new Date(order.created_at).toLocaleString("vi-VN")} · COD</p>
        <p>{order.recipient} · {order.phone} · {order.address}</p>
        <ul>{order.items.map((item, index) => <li key={index}>{item.title} × {item.quantity} · {money(item.price)}</li>)}</ul>
        <strong>{money(order.total)}</strong>
        {order.status === "pending" && <div className="button-row">
          {operations && <button className="primary" disabled={busy === order.id} onClick={() => void update(order.id, "fulfilled")}>Hoàn tất đơn</button>}
          <button className="secondary" disabled={busy === order.id} onClick={() => { if (confirm("Bạn muốn hủy đơn hàng này?")) void update(order.id, "cancelled"); }}>Hủy đơn</button>
        </div>}
      </article>)}</div>}
  </section>;
}
