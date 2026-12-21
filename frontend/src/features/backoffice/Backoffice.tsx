import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../shared/api/errors";
import { useAuth } from "../../shared/auth";
import { categories, money } from "../../shared/catalog";
import type { Product } from "../../shared/catalog";
import "./backoffice.css";

type AccountRecord = { id: string; username: string; role: string };

export function Backoffice() {
  const { user } = useAuth();
  return <section className="page-section">
    <h1>{user?.role === "admin" ? "Quản trị cửa hàng" : "Vận hành cửa hàng"}</h1>
    <div className="backoffice-grid">
      <Link className="panel" to="/operations/orders">Xử lý đơn hàng</Link>
      <Link className="panel" to="/operations/support">Hỗ trợ khách hàng</Link>
      {user?.role === "admin" && <>
        <Link className="panel" to="/manage/inventory">Sản phẩm và tồn kho</Link>
        <Link className="panel" to="/manage/accounts">Tài khoản và phân quyền</Link>
        <Link className="panel" to="/manage/assistant">Cấu hình trợ lý</Link>
      </>}
    </div>
  </section>;
}

export function ManageAccounts() {
  const { api, user } = useAuth();
  const [accounts, setAccounts] = useState<AccountRecord[]>([]);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");
  useEffect(() => {
    const abort = new AbortController();
    api.get("/api/shop/accounts", { signal: abort.signal }).then(({ data }) => setAccounts(data))
      .catch(() => { if (!abort.signal.aborted) setNotice("Không tải được danh sách tài khoản."); });
    return () => abort.abort();
  }, [api]);
  async function update(id: string, role: string) {
    setBusy(id);
    try {
      await api.patch(`/api/shop/accounts/${id}`, { role });
      setAccounts(items => items.map(item => item.id === id ? { ...item, role } : item));
      setNotice("Đã cập nhật vai trò.");
    } catch (error) { setNotice(errorMessage(error, "Không cập nhật được vai trò.")); }
    finally { setBusy(""); }
  }
  return <section className="page-section"><h1>Tài khoản và phân quyền</h1>
    {notice && <p role="status">{notice}</p>}
    <div className="panel record-list">{accounts.map(account => <div className="inventory-row" key={account.id}>
      <strong>{account.username}</strong>
      <select aria-label={`Vai trò của ${account.username}`} value={account.role} disabled={user?.id === account.id || busy === account.id}
        onChange={e => { if (confirm(`Cập nhật quyền cho ${account.username}?`)) void update(account.id, e.target.value); }}>
        <option value="customer">Khách hàng</option><option value="staff">Nhân viên</option><option value="admin">Quản trị viên</option>
      </select>
    </div>)}</div>
  </section>;
}

export function Inventory() {
  const { api } = useAuth();
  const [products, setProducts] = useState<Product[]>([]);
  const [selected, setSelected] = useState<Product>();
  const [formVersion, setFormVersion] = useState(0);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const base = "/api/shop/inventory";
  useEffect(() => {
    const abort = new AbortController();
    api.get(base, { signal: abort.signal }).then(({ data }) => setProducts(data))
      .catch(() => { if (!abort.signal.aborted) setNotice("Không tải được danh sách sản phẩm."); });
    return () => abort.abort();
  }, [api]);
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setNotice(""); setBusy(true);
    const fields = new FormData(event.currentTarget);
    const image = fields.get("image");
    const data = {
      title: fields.get("title"), brand: fields.get("brand"), category: fields.get("category"),
      description: fields.get("description"), price: Number(fields.get("price")),
      stock: Number(fields.get("stock")), rating: Number(fields.get("rating")), is_active: fields.has("active"),
    };
    try {
      let saved: Product = (selected ? await api.put(`${base}/${selected.id}`, data) : await api.post(base, data)).data;
      function display(product: Product) {
        setSelected(product);
        setProducts(previous => previous.some(p => p.id === product.id) ? previous.map(p => p.id === product.id ? product : p) : [...previous, product]);
      }
      display(saved);
      if (image instanceof File && image.size) {
        const body = new FormData();
        body.append("image", image);
        try { saved = (await api.post(`${base}/${saved.id}/image`, body)).data; display(saved); }
        catch (error) { setNotice(errorMessage(error, "Đã lưu sản phẩm. Tải ảnh thất bại, hãy thử lại.")); return; }
      }
      setFormVersion(previous => previous + 1);
      setNotice("Đã lưu sản phẩm.");
    } catch (error) { setNotice(errorMessage(error, "Không lưu được sản phẩm.")); }
    finally { setBusy(false); }
  }
  return <section className="page-section"><h1>Sản phẩm và tồn kho</h1>
    {notice && <p role="status">{notice}</p>}
    <div className="checkout-grid">
      <div className="panel">
        <button className="secondary" disabled={busy} onClick={() => { setSelected(undefined); setFormVersion(v => v + 1); }}>Thêm sản phẩm</button>
        {products.map(product => <button key={product.id} className="inventory-row inventory-button" disabled={busy} onClick={() => { setSelected(product); setFormVersion(v => v + 1); }}>
          <span>{product.title}<small>{product.active ? product.category : "Đã ẩn"} · Tồn {product.stock}</small></span>
          <strong>{product.sale_price ? money(product.sale_price) : "Chưa đặt giá bán"}</strong>
        </button>)}
      </div>
      <form key={formVersion} className="panel form-stack" onSubmit={save}>
        <h2>{selected ? "Chỉnh sửa sản phẩm" : "Sản phẩm mới"}</h2>
        <label>Tên sản phẩm<input name="title" defaultValue={selected?.title} required minLength={2} maxLength={600} /></label>
        <label>Hãng<input name="brand" defaultValue={selected?.brand} required maxLength={80} /></label>
        <label>Danh mục<select name="category" defaultValue={selected?.category}>{categories.map(([name]) => <option key={name}>{name}</option>)}</select></label>
        <label>Mô tả / cấu hình<textarea name="description" defaultValue={selected?.description} maxLength={2000} /></label>
        <label>Giá bán VND (0 để chưa mở bán)<input name="price" type="number" defaultValue={selected?.sale_price ?? 0} min={0} max={99999999} required /></label>
        <label>Tồn kho<input name="stock" type="number" defaultValue={selected?.stock ?? 0} min={0} max={100000} required /></label>
        <label>Điểm đánh giá<input name="rating" type="number" defaultValue={selected?.rating ?? 0} min={0} max={5} step="0.01" /></label>
        <label>Ảnh sản phẩm<input name="image" type="file" accept="image/jpeg,image/png,image/webp" /></label>
        <label className="checkbox"><input type="checkbox" name="active" defaultChecked={selected?.active ?? true} /> Hiển thị trong cửa hàng</label>
        <button className="primary" disabled={busy}>Lưu sản phẩm</button>
      </form>
    </div>
  </section>;
}
