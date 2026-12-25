import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../shared/api/errors";
import { useAuth } from "../../shared/auth";
import { money, ProductImage } from "../../shared/catalog";
import type { Product } from "../../shared/catalog";
import "./catalog.css";

type SubmittedReview = {
  id: string;
  product_id: string;
  product_title: string;
  product_brand: string;
  product_image: string | null;
  rating: number;
  comment: string;
  created_at: string;
};

type MyReviewsResponse = {
  pending: Product[];
  submitted: SubmittedReview[];
};

export function MyReviewsPage() {
  const { api } = useAuth();
  const [data, setData] = useState<MyReviewsResponse | null>(null);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const abort = new AbortController();
    api
      .get("/api/shop/reviews/me", { signal: abort.signal })
      .then(({ data: payload }) => setData(payload))
      .catch(err => {
        if (!abort.signal.aborted) setError(errorMessage(err, "Không tải được danh sách đánh giá."));
      });
    return () => abort.abort();
  }, [api]);

  async function submitReview(product: Product, event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusyId(product.id);
    setNotice("");
    const form = event.currentTarget;
    const fields = new FormData(form);
    try {
      const { data: created } = await api.post(`/api/shop/catalog/${product.id}/reviews`, {
        rating: Number(fields.get("rating")),
        comment: String(fields.get("comment")),
      });
      setData(prev =>
        prev
          ? {
              pending: prev.pending.filter(item => item.id !== product.id),
              submitted: [
                {
                  id: created.id,
                  product_id: product.id,
                  product_title: product.title,
                  product_brand: product.brand,
                  product_image: product.image,
                  rating: created.rating,
                  comment: created.comment,
                  created_at: created.created_at,
                },
                ...prev.submitted,
              ],
            }
          : prev
      );
      setNotice(`Đã gửi đánh giá cho ${product.title}.`);
    } catch (err) {
      setNotice(errorMessage(err, "Không thể gửi đánh giá."));
    } finally {
      setBusyId("");
    }
  }

  return (
    <section className="page-section">
      <div className="section-title">
        <h1>Đánh giá sản phẩm của tôi</h1>
        <Link to="/orders">Xem đơn hàng</Link>
      </div>

      {notice && <p className="status-banner" role="status">{notice}</p>}
      {error && <p className="catalog-state error" role="alert">{error}</p>}

      {!data && !error ? (
        <div className="panel catalog-state">Đang tải dữ liệu đánh giá…</div>
      ) : data ? (
        <>
          <section className="panel form-stack" style={{ marginBottom: "1.25rem" }}>
            <h2>Sản phẩm chờ đánh giá ({data.pending.length})</h2>
            {data.pending.length === 0 ? (
              <p>Bạn không có sản phẩm nào chờ đánh giá. Các sản phẩm từ đơn hàng đã hoàn tất sẽ hiển thị tại đây.</p>
            ) : (
              <div className="record-list">
                {data.pending.map(product => (
                  <article className="panel record" key={product.id}>
                    <div className="basket-line">
                      <ProductImage product={product} />
                      <div>
                        <Link to={`/product/${product.id}`}><strong>{product.title}</strong></Link>
                        <p>{product.brand} · {money(product.price, product.currency)}</p>
                      </div>
                    </div>
                    <form className="form-stack" onSubmit={e => void submitReview(product, e)}>
                      <label>
                        Số sao
                        <select name="rating" defaultValue="5">
                          <option value="5">5 sao — Rất hài lòng</option>
                          <option value="4">4 sao — Hài lòng</option>
                          <option value="3">3 sao — Bình thường</option>
                          <option value="2">2 sao — Chưa tốt</option>
                          <option value="1">1 sao — Không hài lòng</option>
                        </select>
                      </label>
                      <label>
                        Nhận xét của bạn
                        <textarea
                          name="comment"
                          required
                          minLength={5}
                          maxLength={1500}
                          placeholder="Chia sẻ trải nghiệm thực tế sau khi sử dụng…"
                        />
                      </label>
                      <button className="primary" disabled={busyId === product.id}>
                        {busyId === product.id ? "Đang gửi…" : "Gửi đánh giá"}
                      </button>
                    </form>
                  </article>
                ))}
              </div>
            )}
          </section>

          <section className="panel form-stack">
            <h2>Đánh giá đã gửi ({data.submitted.length})</h2>
            {data.submitted.length === 0 ? (
              <p>Bạn chưa gửi đánh giá nào.</p>
            ) : (
              <div className="record-list">
                {data.submitted.map(review => (
                  <article className="panel record" key={review.id}>
                    <div className="section-title">
                      <Link to={`/product/${review.product_id}`}>
                        <strong>{review.product_title}</strong>
                      </Link>
                      <span className="status">★ {review.rating}/5</span>
                    </div>
                    <small>
                      {review.product_brand} · {new Date(review.created_at).toLocaleDateString("vi-VN")}
                    </small>
                    <p>{review.comment}</p>
                  </article>
                ))}
              </div>
            )}
          </section>
        </>
      ) : null}
    </section>
  );
}
