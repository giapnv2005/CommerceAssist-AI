import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { errorMessage } from "../../shared/api/errors";
import { useAuth } from "../../shared/auth";
import "./backoffice.css";

type StockItem = {
  variant_id: string | null;
  sku: string | null;
  variant_name: string | null;
  id: string;
  title: string;
  brand: string;
  category: string;
  stock: number;
  is_active: boolean;
};

type OperationsReview = {
  id: string;
  product_id: string;
  product_title: string;
  product_brand: string;
  username: string;
  rating: number;
  comment: string;
  reply_content: string | null;
  replied_by: string | null;
  replied_at: string | null;
  created_at: string;
};

function stockKey(item: StockItem) {
  return item.variant_id ?? item.id;
}

export function StaffInventoryPage() {
  const { api } = useAuth();
  const [loading, setLoading] = useState(true);
  const [items, setItems] = useState<StockItem[]>([]);
  const [q, setQ] = useState("");
  const [lowOnly, setLowOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const pageSize = 25;
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState("");
  const [busyId, setBusyId] = useState("");
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    const abort = new AbortController();
    const timer = setTimeout(() => {
      setLoading(true);
      setNotice("");
      api
        .get("/api/shop/operations/inventory", {
          params: { q: q.trim() || undefined, low_stock: lowOnly || undefined, page, limit: pageSize },
          signal: abort.signal,
        })
        .then(({ data, headers }) => {
          if (abort.signal.aborted) return;
          setItems(data);
          setDrafts({});
          setTotal(Number(headers["x-total-count"] ?? data.length));
        })
        .catch(() => {
          if (!abort.signal.aborted) {
            setItems([]);
            setNotice("Không tải được dữ liệu kho. Vui lòng thử lại.");
          }
        })
        .finally(() => {
          if (!abort.signal.aborted) setLoading(false);
        });
    }, 250);
    return () => {
      clearTimeout(timer);
      abort.abort();
    };
  }, [api, q, lowOnly, page, refresh]);

  function canSaveStock(item: StockItem) {
    const value = drafts[stockKey(item)];
    const stock = Number(value);
    return Boolean(value) && Number.isInteger(stock) && stock >= 0 && stock <= 100000 && stock !== item.stock;
  }

  async function saveStock(item: StockItem) {
    const key = stockKey(item);
    if (busyId || !canSaveStock(item)) return;
    const nextStock = Number(drafts[key]);
    setBusyId(key);
    setNotice("");
    try {
      const { data } = await api.patch(`/api/shop/operations/inventory/${item.id}/stock`, {
        stock: nextStock,
        variant_id: item.variant_id,
        expected_stock: item.stock,
      });
      setItems(prev => prev
        .map(row => stockKey(row) === key ? { ...row, stock: data.stock } : row)
        .filter(row => !lowOnly || row.stock <= 5));
      if (lowOnly && data.stock > 5) {
        setTotal(count => Math.max(0, count - 1));
        if (items.length === 1 && page > 1) setPage(page - 1);
      }
      setDrafts(prev => {
        const next = { ...prev };
        delete next[key];
        return next;
      });
      setNotice(`Đã cập nhật tồn kho "${item.sku ?? item.title}" thành ${data.stock}.`);
    } catch (err) {
      setNotice(errorMessage(err, "Không thể cập nhật tồn kho."));
      setDrafts(current => {
        const next = { ...current };
        delete next[key];
        return next;
      });
    } finally {
      setBusyId("");
    }
  }

  return (
    <section className="page-section">
      <h1>Quản lý tồn kho</h1>
      <div className="panel form-stack" style={{ marginBottom: "1rem" }}>
        <div className="button-row stock-filters">
          <input
            aria-label="Tìm sản phẩm"
            placeholder="Tìm sản phẩm, hãng hoặc SKU…"
            type="search"
            maxLength={120}
            value={q}
            onChange={e => {
              setPage(1);
              setQ(e.target.value);
            }}
          />
          <label className="checkbox">
            <input
              type="checkbox"
              checked={lowOnly}
              onChange={e => {
                setPage(1);
                setLowOnly(e.target.checked);
              }}
            />
            <span>Chỉ hiện sắp hết hàng (≤ 5)</span>
          </label>
        </div>
        {notice && <p role="status">{notice}</p>}
        <button className="secondary" type="button" disabled={loading || Boolean(busyId)} onClick={() => setRefresh(value => value + 1)}>
          Tải lại tồn kho
        </button>
        {total > pageSize && (
          <nav className="pager" aria-label="Phân trang tồn kho">
            <button disabled={loading || page <= 1} onClick={() => setPage(page - 1)}>Trước</button>
            <span>Trang {page} / {Math.ceil(total / pageSize)}</span>
            <button disabled={loading || page * pageSize >= total} onClick={() => setPage(page + 1)}>Sau</button>
          </nav>
        )}
      </div>

      <div className="record-list">
        {loading && <p role="status">Đang tải tồn kho…</p>}
        {!loading && !items.length && !notice && <p>Không tìm thấy sản phẩm.</p>}
        {!loading && items.map(item => (
          <article className="panel record stock-record" key={stockKey(item)}>
            <div className="section-title">
              <div>
                <strong>{item.title}</strong>
                {item.sku && <p>{item.variant_name} · <code>{item.sku}</code></p>}
                <p>{item.brand} · {item.category}</p>
              </div>
              <span className={`badge-pill ${item.stock <= 5 ? "badge-out" : "badge-instock"}`}>
                Tồn: {item.stock}
              </span>
            </div>
            <div className="button-row">
              <input
                type="number"
                min={0}
                max={100000}
                aria-label={`Số lượng tồn của ${item.title} ${item.sku ?? ""}`}
                value={drafts[stockKey(item)] ?? String(item.stock)}
                onChange={e => setDrafts(prev => ({ ...prev, [stockKey(item)]: e.target.value }))}
                disabled={Boolean(busyId)}
              />
              <button
                type="button"
                className="primary"
                disabled={Boolean(busyId) || !canSaveStock(item)}
                onClick={() => void saveStock(item)}
              >
                {busyId === stockKey(item) ? "Đang lưu…" : "Cập nhật tồn"}
              </button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

export function StaffReviewsPage() {
  const { api } = useAuth();
  const [reviews, setReviews] = useState<OperationsReview[]>([]);
  const [status, setStatus] = useState<"all" | "unreplied" | "replied">("unreplied");
  const [notice, setNotice] = useState("");
  const [busyId, setBusyId] = useState("");

  useEffect(() => {
    const abort = new AbortController();
    api
      .get("/api/shop/operations/reviews", { params: { status }, signal: abort.signal })
      .then(({ data }) => setReviews(data))
      .catch(() => void 0);
    return () => abort.abort();
  }, [api, status]);

  async function sendReply(reviewId: string, event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const replyContent = String(new FormData(form).get("reply_content") ?? "").trim();
    if (!replyContent) return;
    setBusyId(reviewId);
    setNotice("");
    try {
      const { data } = await api.post(`/api/shop/operations/reviews/${reviewId}/reply`, {
        reply_content: replyContent,
      });
      setReviews(prev =>
        prev.map(r =>
          r.id === reviewId
            ? { ...r, reply_content: data.reply_content, replied_by: data.replied_by, replied_at: data.replied_at }
            : r
        )
      );
      form.reset();
      setNotice("Đã gửi phản hồi đánh giá.");
    } catch (err) {
      setNotice(errorMessage(err, "Không thể gửi phản hồi."));
    } finally {
      setBusyId("");
    }
  }

  return (
    <section className="page-section">
      <h1>Trả lời đánh giá sản phẩm</h1>
      <div className="button-row" style={{ marginBottom: "1rem" }}>
        <button
          type="button"
          className={status === "unreplied" ? "primary" : "secondary"}
          onClick={() => setStatus("unreplied")}
        >
          Chưa trả lời
        </button>
        <button
          type="button"
          className={status === "replied" ? "primary" : "secondary"}
          onClick={() => setStatus("replied")}
        >
          Đã trả lời
        </button>
        <button
          type="button"
          className={status === "all" ? "primary" : "secondary"}
          onClick={() => setStatus("all")}
        >
          Tất cả
        </button>
      </div>
      {notice && <p className="status-banner" role="status" style={{ marginBottom: "1rem" }}>{notice}</p>}

      {reviews.length === 0 ? (
        <div className="panel empty">
          <p>Không có đánh giá nào trong mục này.</p>
        </div>
      ) : (
        <div className="record-list">
          {reviews.map(review => (
            <article className="panel record" key={review.id}>
              <div className="section-title">
                <div>
                  <strong>{review.product_title}</strong> ({review.product_brand})
                </div>
                <span className="status">★ {review.rating}/5</span>
              </div>
              <small>
                Khách hàng: <strong>{review.username}</strong> ·{" "}
                {new Date(review.created_at).toLocaleDateString("vi-VN")}
              </small>
              <p>{review.comment}</p>

              {review.reply_content && (
                <div className="review-reply-box">
                  <strong>Phản hồi ({review.replied_by}):</strong>
                  <p>{review.reply_content}</p>
                </div>
              )}

              <form className="form-stack" onSubmit={e => void sendReply(review.id, e)}>
                <textarea
                  name="reply_content"
                  required
                  minLength={2}
                  maxLength={1500}
                  defaultValue={review.reply_content ?? ""}
                  placeholder="Nhập phản hồi của cửa hàng…"
                />
                <button className="primary" disabled={busyId === review.id}>
                  {busyId === review.id ? "Đang gửi…" : review.reply_content ? "Cập nhật phản hồi" : "Gửi phản hồi"}
                </button>
              </form>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
