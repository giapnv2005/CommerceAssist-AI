import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { errorMessage } from "../../shared/api/errors";
import { useAuth } from "../../shared/auth";
import { money } from "../../shared/catalog";
import "./backoffice.css";

type CategoryRecord = {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  sort_order: number;
  is_active: boolean;
};

type VoucherRecord = {
  code: string;
  discount_type: "percent" | "fixed";
  discount_value: number;
  min_order_amount: number;
  max_discount: number | null;
  usage_limit: number | null;
  used_count: number;
  is_active: boolean;
  expires_at: string | null;
};

type RevenueReport = {
  days: number;
  fulfilled_revenue: number;
  fulfilled_orders: number;
  pipeline_revenue: number;
  pipeline_orders: number;
  cancelled_orders: number;
  daily: { date: string; orders: number; revenue: number }[];
};

type AuditRecord = {
  id: string;
  actor_username: string;
  action: string;
  target_type: string;
  target_id: string;
  created_at: string;
};

export function ManageCategoriesPage() {
  const { api } = useAuth();
  const [items, setItems] = useState<CategoryRecord[]>([]);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const abort = new AbortController();
    api
      .get("/api/shop/manage/categories", { signal: abort.signal })
      .then(({ data }) => setItems(data))
      .catch(() => void 0);
    return () => abort.abort();
  }, [api]);

  async function createCategory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setNotice("");
    const form = event.currentTarget;
    const fields = new FormData(form);
    try {
      const { data } = await api.post("/api/shop/manage/categories", {
        name: fields.get("name"),
        slug: fields.get("slug"),
        description: String(fields.get("description") || "") || null,
        sort_order: Number(fields.get("sort_order") || 0),
        is_active: true,
      });
      setItems(prev => [...prev, data]);
      form.reset();
      setNotice(`Đã thêm danh mục "${data.name}".`);
    } catch (err) {
      setNotice(errorMessage(err, "Không thể tạo danh mục."));
    } finally {
      setBusy(false);
    }
  }

  async function removeCategory(cat: CategoryRecord) {
    setNotice("");
    try {
      await api.delete(`/api/shop/manage/categories/${cat.id}`);
      setItems(prev => prev.filter(item => item.id !== cat.id));
      setNotice(`Đã xóa danh mục "${cat.name}".`);
    } catch (err) {
      setNotice(errorMessage(err, "Không thể xóa danh mục."));
    }
  }

  return (
    <section className="page-section">
      <h1>Quản lý danh mục</h1>
      <form className="panel form-stack" style={{ marginBottom: "1rem" }} onSubmit={createCategory}>
        <h2>Thêm danh mục mới</h2>
        <div className="button-row">
          <input name="name" placeholder="Tên danh mục" required minLength={2} maxLength={120} />
          <input name="slug" placeholder="Slug (vd: dien-thoai)" required minLength={2} maxLength={140} />
          <input name="sort_order" type="number" min={0} defaultValue="0" style={{ width: 90 }} />
        </div>
        <input name="description" placeholder="Mô tả ngắn (tùy chọn)" maxLength={500} />
        {notice && <p role="status">{notice}</p>}
        <button className="primary" disabled={busy}>Thêm danh mục</button>
      </form>

      <div className="record-list">
        {items.map(cat => (
          <article className="panel record" key={cat.id}>
            <div className="section-title">
              <div>
                <strong>{cat.name}</strong> · <code>{cat.slug}</code>
                {cat.description && <p>{cat.description}</p>}
              </div>
              <button type="button" className="secondary" onClick={() => void removeCategory(cat)}>
                Xóa
              </button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

export function ManageVouchersPage() {
  const { api } = useAuth();
  const [items, setItems] = useState<VoucherRecord[]>([]);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const abort = new AbortController();
    api
      .get("/api/shop/manage/vouchers", { signal: abort.signal })
      .then(({ data }) => setItems(data))
      .catch(() => void 0);
    return () => abort.abort();
  }, [api]);

  async function createVoucher(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setNotice("");
    const form = event.currentTarget;
    const fields = new FormData(form);
    try {
      const { data } = await api.post("/api/shop/manage/vouchers", {
        code: fields.get("code"),
        discount_type: fields.get("discount_type"),
        discount_value: Number(fields.get("discount_value")),
        min_order_amount: Number(fields.get("min_order_amount") || 0),
        max_discount: fields.get("max_discount") ? Number(fields.get("max_discount")) : null,
        usage_limit: fields.get("usage_limit") ? Number(fields.get("usage_limit")) : null,
        is_active: true,
      });
      setItems(prev => [...prev, data]);
      form.reset();
      setNotice(`Đã tạo mã giảm giá ${data.code}.`);
    } catch (err) {
      setNotice(errorMessage(err, "Không thể tạo mã giảm giá."));
    } finally {
      setBusy(false);
    }
  }

  async function toggleVoucher(v: VoucherRecord) {
    try {
      const { data } = await api.patch(`/api/shop/manage/vouchers/${v.code}`, {
        is_active: !v.is_active,
      });
      setItems(prev => prev.map(item => (item.code === v.code ? data : item)));
    } catch (err) {
      setNotice(errorMessage(err, "Không thể cập nhật trạng thái mã."));
    }
  }

  async function deleteVoucher(code: string) {
    try {
      await api.delete(`/api/shop/manage/vouchers/${code}`);
      setItems(prev => prev.filter(item => item.code !== code));
      setNotice(`Đã xóa mã ${code}.`);
    } catch (err) {
      setNotice(errorMessage(err, "Không thể xóa mã giảm giá."));
    }
  }

  return (
    <section className="page-section">
      <h1>Quản lý khuyến mãi (Voucher)</h1>
      <form className="panel form-stack" style={{ marginBottom: "1rem" }} onSubmit={createVoucher}>
        <h2>Tạo mã giảm giá mới</h2>
        <div className="button-row">
          <input name="code" placeholder="Mã (vd: SALE10)" required minLength={2} maxLength={40} />
          <select name="discount_type" defaultValue="percent">
            <option value="percent">Phần trăm (%)</option>
            <option value="fixed">Số tiền cố định (₫)</option>
          </select>
          <input name="discount_value" type="number" min={1} placeholder="Giá trị giảm" required />
        </div>
        <div className="button-row">
          <input name="min_order_amount" type="number" min={0} placeholder="Đơn tối thiểu (₫)" defaultValue="0" />
          <input name="max_discount" type="number" min={0} placeholder="Giảm tối đa (₫)" />
          <input name="usage_limit" type="number" min={1} placeholder="Giới hạn lượt dùng" />
        </div>
        {notice && <p role="status">{notice}</p>}
        <button className="primary" disabled={busy}>Tạo mã giảm giá</button>
      </form>

      <div className="record-list">
        {items.map(v => (
          <article className="panel record" key={v.code}>
            <div className="section-title">
              <div>
                <strong>{v.code}</strong> ·{" "}
                {v.discount_type === "percent" ? `Giảm ${v.discount_value}%` : `Giảm ${money(v.discount_value)}`}
                <p>
                  Đơn tối thiểu: {money(v.min_order_amount)} · Đã dùng: {v.used_count}
                  {v.usage_limit ? `/${v.usage_limit}` : ""}
                </p>
              </div>
              <div className="button-row">
                <button type="button" className="secondary" onClick={() => void toggleVoucher(v)}>
                  {v.is_active ? "Đang bật" : "Đang tắt"}
                </button>
                <button type="button" className="secondary" onClick={() => void deleteVoucher(v.code)}>
                  Xóa
                </button>
              </div>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

export function RevenueReportPage() {
  const { api } = useAuth();
  const [days, setDays] = useState(30);
  const [report, setReport] = useState<RevenueReport | null>(null);
  const [audits, setAudits] = useState<AuditRecord[]>([]);

  useEffect(() => {
    const abort = new AbortController();
    api
      .get("/api/shop/manage/revenue-report", { params: { days }, signal: abort.signal })
      .then(({ data }) => setReport(data))
      .catch(() => void 0);
    api
      .get("/api/shop/operations/audit-logs", { params: { limit: 20 }, signal: abort.signal })
      .then(({ data }) => setAudits(data))
      .catch(() => void 0);
    return () => abort.abort();
  }, [api, days]);

  return (
    <section className="page-section">
      <div className="section-title">
        <h1>Báo cáo doanh thu</h1>
        <div className="button-row">
          {[7, 30, 90].map(d => (
            <button
              key={d}
              type="button"
              className={days === d ? "primary" : "secondary"}
              onClick={() => setDays(d)}
            >
              {d} ngày
            </button>
          ))}
        </div>
      </div>

      {report && (
        <div className="checkout-grid" style={{ marginBottom: "1.25rem" }}>
          <div className="panel form-stack">
            <h2>Tổng hợp {report.days} ngày gần nhất</h2>
            <p><strong>Doanh thu hoàn tất:</strong> {money(report.fulfilled_revenue)} ({report.fulfilled_orders} đơn)</p>
            <p><strong>Doanh thu đang xử lý:</strong> {money(report.pipeline_revenue)} ({report.pipeline_orders} đơn)</p>
            <p><strong>Đơn đã hủy:</strong> {report.cancelled_orders}</p>
          </div>

          <div className="panel form-stack">
            <h2>Doanh thu theo ngày</h2>
            {report.daily.length === 0 ? (
              <p>Chưa có đơn hoàn tất trong giai đoạn này.</p>
            ) : (
              <ul>
                {report.daily.map(row => (
                  <li key={row.date}>
                    <strong>{row.date}</strong>: {money(row.revenue)} ({row.orders} đơn)
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}

      <section className="panel form-stack">
        <h2>Nhật ký kiểm toán (Audit Logs)</h2>
        {audits.length === 0 ? (
          <p>Chưa có hoạt động quản trị nào.</p>
        ) : (
          <ul>
            {audits.map(log => (
              <li key={log.id}>
                {new Date(log.created_at).toLocaleString("vi-VN")} · <strong>{log.actor_username}</strong> ·{" "}
                {log.action} ({log.target_type} {log.target_id.slice(0, 8)})
              </li>
            ))}
          </ul>
        )}
      </section>
    </section>
  );
}
