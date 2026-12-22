import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../shared/api/errors";
import { useAuth } from "../../shared/auth";
import { categories, money } from "../../shared/catalog";
import type { Product, ProductVariant } from "../../shared/catalog";
import "./backoffice.css";

type AccountRecord = { id: string; username: string; role: string; is_active: boolean };

type DashboardData = {
  total_orders: number;
  orders_by_status: Record<string, number>;
  fulfilled_revenue: number;
  pipeline_revenue: number;
  top_products: { id: string; title: string; brand: string; units_sold: number; sales_amount: number }[];
  low_stock_products: { id: string; title: string; brand: string; stock: number; price: number }[];
};

type AuditRecord = {
  id: string;
  actor_username: string;
  action: string;
  target_type: string;
  target_id: string;
  created_at: string;
};

export function Backoffice() {
  const { api, user } = useAuth();
  const [metrics, setMetrics] = useState<DashboardData>();
  const [audits, setAudits] = useState<AuditRecord[]>([]);

  useEffect(() => {
    const abort = new AbortController();
    api
      .get("/api/shop/operations/dashboard", { signal: abort.signal })
      .then(({ data }) => setMetrics(data))
      .catch(() => void 0);
    if (user?.role === "admin") {
      api
        .get("/api/shop/operations/audit-logs", { params: { limit: 10 }, signal: abort.signal })
        .then(({ data }) => setAudits(data))
        .catch(() => void 0);
    }
    return () => abort.abort();
  }, [api, user]);

  return (
    <section className="page-section">
      <h1>{user?.role === "admin" ? "Quản trị cửa hàng" : "Vận hành cửa hàng"}</h1>
      <div className="backoffice-grid">
        <Link className="panel" to="/operations/orders">Xử lý đơn hàng</Link>
        <Link className="panel" to="/operations/support">Hỗ trợ khách hàng</Link>
        {user?.role === "admin" && (
          <>
            <Link className="panel" to="/manage/inventory">Sản phẩm và tồn kho</Link>
            <Link className="panel" to="/manage/accounts">Tài khoản và phân quyền</Link>
            <Link className="panel" to="/manage/assistant">Cấu hình trợ lý</Link>
          </>
        )}
      </div>

      {metrics && (
        <div className="checkout-grid" style={{ marginTop: "1.5rem" }}>
          <div className="panel form-stack">
            <h2>Tổng quan vận hành</h2>
            <p><strong>Doanh thu hoàn tất:</strong> {money(metrics.fulfilled_revenue)}</p>
            <p><strong>Doanh thu đang xử lý:</strong> {money(metrics.pipeline_revenue)}</p>
            <p><strong>Tổng số đơn hàng:</strong> {metrics.total_orders}</p>
            <p>
              Chờ xử lý: {metrics.orders_by_status.pending ?? 0} · Đã xác nhận: {metrics.orders_by_status.confirmed ?? 0} ·
              Đang giao: {metrics.orders_by_status.shipping ?? 0} · Hoàn tất: {metrics.orders_by_status.fulfilled ?? 0} ·
              Hủy: {metrics.orders_by_status.cancelled ?? 0}
            </p>

            <h3>Top sản phẩm bán chạy</h3>
            {metrics.top_products.length === 0 ? (
              <p>Chưa có dữ liệu bán hàng.</p>
            ) : (
              <ul>
                {metrics.top_products.map(item => (
                  <li key={item.id}>
                    {item.title} ({item.brand}) — {item.units_sold} sp · {money(item.sales_amount)}
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="panel form-stack">
            <h2>Cảnh báo sắp hết hàng (≤ 5)</h2>
            {metrics.low_stock_products.length === 0 ? (
              <p>Không có sản phẩm nào sắp hết hàng.</p>
            ) : (
              <ul>
                {metrics.low_stock_products.map(item => (
                  <li key={item.id}>
                    {item.title} ({item.brand}) — Còn <strong>{item.stock}</strong>
                  </li>
                ))}
              </ul>
            )}

            {user?.role === "admin" && (
              <>
                <h3>Nhật ký kiểm toán gần đây</h3>
                {audits.length === 0 ? (
                  <p>Chưa có hoạt động quản trị nào được ghi nhận.</p>
                ) : (
                  <ul>
                    {audits.map(log => (
                      <li key={log.id}>
                        {new Date(log.created_at).toLocaleString("vi-VN")} · <strong>{log.actor_username}</strong> · {log.action} ({log.target_type} {log.target_id.slice(0, 8)})
                      </li>
                    ))}
                  </ul>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </section>
  );
}

export function ManageAccounts() {
  const { api, user } = useAuth();
  const [accounts, setAccounts] = useState<AccountRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");
  const size = 25;

  useEffect(() => {
    const abort = new AbortController();
    api
      .get("/api/shop/accounts", { params: { q: q.trim() || undefined, page, size }, signal: abort.signal })
      .then(res => {
        setAccounts(res.data);
        setTotal(Number(res.headers["x-total-count"] ?? res.data.length));
      })
      .catch(() => {
        if (!abort.signal.aborted) setNotice("Không tải được danh sách tài khoản.");
      });
    return () => abort.abort();
  }, [api, page, q]);

  async function update(id: string, payload: { role?: string; is_active?: boolean }) {
    setBusy(id);
    try {
      const { data } = await api.patch(`/api/shop/accounts/${id}`, payload);
      setAccounts(items => items.map(item => (item.id === id ? data : item)));
      setNotice("Đã cập nhật tài khoản.");
    } catch (error) {
      setNotice(errorMessage(error, "Không cập nhật được tài khoản."));
    } finally {
      setBusy("");
    }
  }

  return (
    <section className="page-section">
      <h1>Tài khoản và phân quyền</h1>
      <div className="button-row" style={{ marginBottom: "1rem" }}>
        <input
          aria-label="Tìm tài khoản"
          placeholder="Tìm theo tên đăng nhập…"
          value={q}
          onChange={e => {
            setPage(1);
            setQ(e.target.value);
          }}
        />
      </div>
      {notice && <p role="status">{notice}</p>}
      <div className="panel record-list">
        {accounts.map(account => (
          <div className="inventory-row" key={account.id}>
            <span>
              <strong>{account.username}</strong>
              <small>{account.is_active ? "Đang hoạt động" : "Đã khóa"}</small>
            </span>
            <div className="button-row">
              <select
                aria-label={`Vai trò của ${account.username}`}
                value={account.role}
                disabled={user?.id === account.id || busy === account.id}
                onChange={e => {
                  if (confirm(`Cập nhật quyền cho ${account.username}?`)) void update(account.id, { role: e.target.value });
                }}
              >
                <option value="customer">Khách hàng</option>
                <option value="staff">Nhân viên</option>
                <option value="admin">Quản trị viên</option>
              </select>
              <button
                type="button"
                className="secondary"
                disabled={user?.id === account.id || busy === account.id}
                onClick={() => {
                  const next = !account.is_active;
                  if (confirm(`${next ? "Mở khóa" : "Khóa"} tài khoản ${account.username}?`)) {
                    void update(account.id, { is_active: next });
                  }
                }}
              >
                {account.is_active ? "Khóa" : "Mở khóa"}
              </button>
            </div>
          </div>
        ))}
      </div>
      {total > size && (
        <nav className="pager" aria-label="Phân trang tài khoản">
          <button type="button" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>Trước</button>
          <span>Trang {page} / {Math.ceil(total / size)}</span>
          <button type="button" disabled={page * size >= total} onClick={() => setPage(p => p + 1)}>Sau</button>
        </nav>
      )}
    </section>
  );
}

export function Inventory() {
  const { api } = useAuth();
  const [products, setProducts] = useState<Product[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [selected, setSelected] = useState<Product>();
  const [variants, setVariants] = useState<ProductVariant[]>([]);
  const [formVersion, setFormVersion] = useState(0);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const size = 25;
  const base = "/api/shop/inventory";

  useEffect(() => {
    const abort = new AbortController();
    api
      .get(base, { params: { q: q.trim() || undefined, page, size }, signal: abort.signal })
      .then(res => {
        setProducts(res.data);
        setTotal(Number(res.headers["x-total-count"] ?? res.data.length));
      })
      .catch(() => {
        if (!abort.signal.aborted) setNotice("Không tải được danh sách sản phẩm.");
      });
    return () => abort.abort();
  }, [api, page, q]);

  useEffect(() => {
    if (!selected) return;
    const abort = new AbortController();
    api
      .get(`/api/shop/catalog/${selected.id}`, { signal: abort.signal })
      .then(({ data }) => setVariants(data.variants ?? []))
      .catch(() => void 0);
    return () => abort.abort();
  }, [api, selected]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setNotice("");
    setBusy(true);
    const fields = new FormData(event.currentTarget);
    const image = fields.get("image");
    const extraImage = fields.get("extra_image");
    const data = {
      title: fields.get("title"),
      brand: fields.get("brand"),
      category: fields.get("category"),
      description: fields.get("description"),
      price: Number(fields.get("price")),
      stock: Number(fields.get("stock")),
      rating: Number(fields.get("rating")),
      is_active: fields.has("active"),
    };
    try {
      let saved: Product = (selected ? await api.put(`${base}/${selected.id}`, data) : await api.post(base, data)).data;
      function display(product: Product) {
        setSelected(product);
        setProducts(previous =>
          previous.some(p => p.id === product.id)
            ? previous.map(p => (p.id === product.id ? product : p))
            : [...previous, product],
        );
      }
      display(saved);
      if (image instanceof File && image.size) {
        const body = new FormData();
        body.append("image", image);
        saved = (await api.post(`${base}/${saved.id}/image`, body)).data;
        display(saved);
      }
      if (extraImage instanceof File && extraImage.size) {
        const body = new FormData();
        body.append("image", extraImage);
        await api.post(`${base}/${saved.id}/images`, body);
      }
      setFormVersion(previous => previous + 1);
      setNotice("Đã lưu sản phẩm.");
    } catch (error) {
      setNotice(errorMessage(error, "Không lưu được sản phẩm."));
    } finally {
      setBusy(false);
    }
  }

  async function addVariant(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    const form = event.currentTarget;
    const fields = new FormData(form);
    try {
      const { data } = await api.post(`${base}/${selected.id}/variants`, {
        sku: fields.get("sku"),
        name: fields.get("name"),
        price: Number(fields.get("variant_price")),
        stock: Number(fields.get("variant_stock")),
      });
      setVariants(prev => [...prev, data]);
      form.reset();
      setNotice("Đã thêm biến thể SKU.");
    } catch (error) {
      setNotice(errorMessage(error, "Không thêm được biến thể."));
    } finally {
      setBusy(false);
    }
  }

  async function removeVariant(variantId: string) {
    if (!selected) return;
    await api.delete(`${base}/${selected.id}/variants/${variantId}`).catch(() => void 0);
    setVariants(prev => prev.filter(v => v.id !== variantId));
  }

  return (
    <section className="page-section">
      <h1>Sản phẩm và tồn kho</h1>
      {notice && <p role="status">{notice}</p>}
      <div className="checkout-grid">
        <div className="panel">
          <div className="button-row" style={{ marginBottom: "0.75rem" }}>
            <input
              aria-label="Tìm sản phẩm trong kho"
              placeholder="Tìm tên, hãng, danh mục…"
              value={q}
              onChange={e => {
                setPage(1);
                setQ(e.target.value);
              }}
            />
            <button
              className="secondary"
              disabled={busy}
              onClick={() => {
                setSelected(undefined);
                setVariants([]);
                setFormVersion(v => v + 1);
              }}
            >
              Thêm sản phẩm
            </button>
          </div>
          {products.map(product => (
            <button
              key={product.id}
              className="inventory-row inventory-button"
              disabled={busy}
              onClick={() => {
                setSelected(product);
                setFormVersion(v => v + 1);
              }}
            >
              <span>
                {product.title}
                <small>{product.active ? product.category : "Đã ẩn"} · Tồn {product.stock}</small>
              </span>
              <strong>{product.sale_price ? money(product.sale_price) : "Chưa đặt giá bán"}</strong>
            </button>
          ))}
          {total > size && (
            <nav className="pager" aria-label="Phân trang kho">
              <button type="button" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>Trước</button>
              <span>Trang {page} / {Math.ceil(total / size)}</span>
              <button type="button" disabled={page * size >= total} onClick={() => setPage(p => p + 1)}>Sau</button>
            </nav>
          )}
        </div>

        <div className="form-stack">
          <form key={formVersion} className="panel form-stack" onSubmit={save}>
            <h2>{selected ? "Chỉnh sửa sản phẩm" : "Sản phẩm mới"}</h2>
            <label>Tên sản phẩm<input name="title" defaultValue={selected?.title} required minLength={2} maxLength={600} /></label>
            <label>Hãng<input name="brand" defaultValue={selected?.brand} required maxLength={80} /></label>
            <label>Danh mục<select name="category" defaultValue={selected?.category}>{categories.map(([name]) => <option key={name}>{name}</option>)}</select></label>
            <label>Mô tả / cấu hình<textarea name="description" defaultValue={selected?.description} maxLength={2000} /></label>
            <label>Giá bán VND (0 để chưa mở bán)<input name="price" type="number" defaultValue={selected?.sale_price ?? 0} min={0} max={999999999} required /></label>
            <label>Tồn kho<input name="stock" type="number" defaultValue={selected?.stock ?? 0} min={0} max={100000} required /></label>
            <label>Điểm đánh giá<input name="rating" type="number" defaultValue={selected?.rating ?? 0} min={0} max={5} step="0.01" /></label>
            <label>Ảnh đại diện chính<input name="image" type="file" accept="image/jpeg,image/png,image/webp" /></label>
            {selected && <label>Thêm ảnh vào thư viện ảnh<input name="extra_image" type="file" accept="image/jpeg,image/png,image/webp" /></label>}
            <label className="checkbox"><input type="checkbox" name="active" defaultChecked={selected?.active ?? true} /> Hiển thị trong cửa hàng</label>
            <button className="primary" disabled={busy}>Lưu sản phẩm</button>
          </form>

          {selected && (
            <div className="panel form-stack">
              <h3>Biến thể / SKU ({variants.length})</h3>
              {variants.map(v => (
                <div className="inventory-row" key={v.id}>
                  <span><strong>{v.name}</strong><small>{v.sku} · Tồn {v.stock}</small></span>
                  <div className="button-row">
                    <strong>{money(v.price)}</strong>
                    <button type="button" className="secondary" onClick={() => void removeVariant(v.id)}>Xóa</button>
                  </div>
                </div>
              ))}
              <form className="form-stack" onSubmit={addVariant}>
                <label>Mã SKU<input name="sku" required placeholder="VD: IP16-BLK-256" maxLength={80} /></label>
                <label>Tên phiên bản<input name="name" required placeholder="VD: Đen · 256GB" maxLength={120} /></label>
                <label>Giá VND<input name="variant_price" type="number" required min={1} max={999999999} /></label>
                <label>Tồn kho<input name="variant_stock" type="number" required min={0} max={100000} defaultValue={5} /></label>
                <button className="secondary" disabled={busy}>Thêm biến thể</button>
              </form>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
