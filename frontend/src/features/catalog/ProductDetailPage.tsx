import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { CheckCircle2, Heart, PackageCheck, Scale } from "lucide-react";
import { errorMessage } from "../../shared/api/errors";
import { useAuth } from "../../shared/auth";
import { money, ProductImage } from "../../shared/catalog";
import type { Product, ProductVariant } from "../../shared/catalog";
import "./catalog.css";

type Review = {
  id: string;
  username: string;
  rating: number;
  comment: string;
  verified_purchase: boolean;
  created_at: string;
};

const COMPARE_KEY = "tech-compare:ids";

function readCompareIds(): string[] {
  try {
    return JSON.parse(localStorage.getItem(COMPARE_KEY) || "[]");
  } catch {
    return [];
  }
}

export function ProductPage({ onAddToCart }: { onAddToCart: (product: Product) => boolean }) {
  const { id } = useParams();
  const { api, user } = useAuth();
  const [state, setState] = useState<{ id?: string; product?: Product; error?: boolean }>({});
  const [feedback, setFeedback] = useState<{ id: string; added: boolean }>();
  const [activeImage, setActiveImage] = useState<string>("");
  const [selectedVariant, setSelectedVariant] = useState<ProductVariant | null>(null);
  const [reviews, setReviews] = useState<Review[]>([]);
  const [reviewNotice, setReviewNotice] = useState("");
  const [reviewBusy, setReviewBusy] = useState(false);
  const [savedWish, setSavedWish] = useState(false);
  const [compareIds, setCompareIds] = useState<string[]>(() => readCompareIds());

  useEffect(() => {
    const abort = new AbortController();
    api
      .get(`/api/shop/catalog/${id}`, { signal: abort.signal })
      .then(({ data }: { data: Product }) => {
        setState({ id, product: data });
        setActiveImage(data.gallery?.[0]?.url || data.image || "");
        setSelectedVariant(data.variants?.[0] ?? null);
      })
      .catch(() => {
        if (!abort.signal.aborted) setState({ id, error: true });
      });
    api
      .get(`/api/shop/catalog/${id}/reviews`, { signal: abort.signal })
      .then(({ data }) => setReviews(data))
      .catch(() => void 0);
    if (user?.role === "customer") {
      api
        .get("/api/shop/wishlist", { signal: abort.signal })
        .then(({ data }: { data: Product[] }) => setSavedWish(data.some(item => item.id === id)))
        .catch(() => void 0);
    }
    return () => abort.abort();
  }, [api, id, user]);

  useEffect(() => {
    const product = state.product;
    if (!product || state.id !== id) return;
    const prevTitle = document.title;
    document.title = `${product.title} · TechNova`;
    const script = document.createElement("script");
    script.type = "application/ld+json";
    script.text = JSON.stringify({
      "@context": "https://schema.org",
      "@type": "Product",
      name: product.title,
      brand: { "@type": "Brand", name: product.brand },
      description: product.description,
      image: product.image ? [product.image] : undefined,
      offers: {
        "@type": "Offer",
        priceCurrency: product.currency,
        price: product.price,
        availability: product.can_order ? "https://schema.org/InStock" : "https://schema.org/OutOfStock",
      },
    });
    document.head.appendChild(script);
    return () => {
      document.title = prevTitle;
      script.remove();
    };
  }, [id, state.id, state.product]);

  if (state.id !== id) return <div className="panel catalog-state">Đang tải sản phẩm…</div>;
  if (state.error || !state.product) {
    return (
      <div className="panel catalog-state error" role="alert">
        Không tải được sản phẩm.
      </div>
    );
  }

  const { product } = state;
  const displayPrice = selectedVariant ? selectedVariant.price : product.price;
  const displayStock = selectedVariant ? selectedVariant.stock : product.stock;
  const stockBadgeClass = product.can_order
    ? "badge-instock"
    : product.sale_price
      ? "badge-out"
      : "badge-ref";
  const inCompare = compareIds.includes(product.id);

  async function toggleWishlist() {
    if (user?.role !== "customer") return;
    if (savedWish) {
      await api.delete(`/api/shop/wishlist/${product.id}`).catch(() => void 0);
      setSavedWish(false);
    } else {
      await api.post(`/api/shop/wishlist/${product.id}`).catch(() => void 0);
      setSavedWish(true);
    }
  }

  function toggleCompare() {
    const next = inCompare
      ? compareIds.filter(item => item !== product.id)
      : [...compareIds.slice(-2), product.id];
    localStorage.setItem(COMPARE_KEY, JSON.stringify(next));
    setCompareIds(next);
  }

  async function submitReview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setReviewBusy(true);
    setReviewNotice("");
    const form = event.currentTarget;
    const fields = new FormData(form);
    try {
      const { data } = await api.post(`/api/shop/catalog/${product.id}/reviews`, {
        rating: Number(fields.get("rating")),
        comment: String(fields.get("comment")),
      });
      setReviews(prev => [data, ...prev]);
      form.reset();
      setReviewNotice("Cảm ơn bạn đã đánh giá sản phẩm.");
    } catch (err) {
      setReviewNotice(errorMessage(err, "Không thể gửi đánh giá."));
    } finally {
      setReviewBusy(false);
    }
  }

  return (
    <section className="page-section">
      <nav className="breadcrumb-bar" aria-label="Đường dẫn">
        <Link className="back-link" to={`/?category=${encodeURIComponent(product.category)}`}>
          ← {product.category}
        </Link>
        <span aria-hidden="true">/</span>
        <span>{product.brand}</span>
      </nav>

      <div className="detail-grid panel">
        <figure className="detail-gallery">
          {activeImage ? (
            <img src={activeImage} alt={product.title} />
          ) : (
            <ProductImage product={product} showFallbackLabel />
          )}
          {product.gallery && product.gallery.length > 1 && (
            <div className="button-row" style={{ marginTop: "0.75rem", flexWrap: "wrap" }}>
              {product.gallery.map((img, idx) => (
                <button
                  key={img.id ?? idx}
                  type="button"
                  className={activeImage === img.url ? "primary" : "secondary"}
                  onClick={() => setActiveImage(img.url)}
                >
                  Ảnh {idx + 1}
                </button>
              ))}
            </div>
          )}
        </figure>

        <div className="detail-buy-box">
          <div className="detail-kicker">
            <span>{product.brand}</span>
            {product.model && (
              <>
                <span aria-hidden="true">·</span>
                <span>{product.model}</span>
              </>
            )}
            <span className={`badge-pill ${stockBadgeClass}`}>
              {product.can_order
                ? `Còn ${displayStock} sản phẩm`
                : product.sale_price
                  ? "Hết hàng"
                  : "Chưa mở bán"}
            </span>
          </div>

          <h1>{product.title}</h1>

          <p className="rating">
            {product.rating > 0 && (
              <span className="rating-star">★ {product.rating.toFixed(1)}</span>
            )}
            <span>
              {product.can_order
                ? `Sẵn sàng giao hàng (${displayStock} sản phẩm)`
                : product.sale_price
                  ? "Tạm hết hàng"
                  : "Sản phẩm tham khảo · Chưa mở bán"}
            </span>
          </p>

          {product.variants && product.variants.length > 0 && (
            <div className="form-stack" style={{ marginBottom: "0.75rem" }}>
              <strong>Phiên bản / Cấu hình:</strong>
              <div className="button-row" style={{ flexWrap: "wrap" }}>
                {product.variants.map(variant => (
                  <button
                    key={variant.id}
                    type="button"
                    className={selectedVariant?.id === variant.id ? "primary" : "secondary"}
                    onClick={() => setSelectedVariant(variant)}
                  >
                    {variant.name} · {money(variant.price)}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="detail-price-box">
            <span className="detail-price-label">
              {product.can_order ? "Giá bán" : "Giá tham khảo"}
            </span>
            <p className={`detail-price ${product.can_order ? "" : "price-ref"}`}>
              {displayPrice ? money(displayPrice, product.currency) : "Chưa có giá bán"}
            </p>
          </div>

          <div className="detail-cta-row">
            {(user?.role === "customer" || !user) && product.can_order && (
              <button
                type="button"
                className="primary"
                onClick={() => setFeedback({ id: product.id, added: onAddToCart(product) })}
              >
                Thêm vào giỏ
              </button>
            )}
            {!user && product.can_order && (
              <Link
                className="secondary"
                state={{ from: { pathname: `/product/${product.id}` } }}
                to="/login"
              >
                Đăng nhập để thanh toán
              </Link>
            )}
            {user?.role === "customer" && (
              <button type="button" className="secondary" onClick={() => void toggleWishlist()}>
                <Heart size={16} fill={savedWish ? "currentColor" : "none"} aria-hidden="true" />{" "}
                {savedWish ? "Đã yêu thích" : "Yêu thích"}
              </button>
            )}
            <button type="button" className="secondary" onClick={toggleCompare}>
              <Scale size={16} aria-hidden="true" />{" "}
              {inCompare ? "Bỏ so sánh" : "So sánh"}
            </button>
            {compareIds.length >= 2 && (
              <Link className="secondary" to={`/compare?ids=${compareIds.join(",")}`}>
                Xem so sánh ({compareIds.length})
              </Link>
            )}
          </div>

          {feedback?.id === product.id && (
            <p className="status-banner" role="status">
              {feedback.added ? (
                <>
                  Đã thêm vào <Link to="/cart">giỏ hàng</Link>.
                </>
              ) : (
                "Bạn đã đạt số lượng tối đa có thể mua."
              )}
            </p>
          )}

          <ul className="detail-highlights">
            {product.can_order && (
              <li>
                <PackageCheck size={17} aria-hidden="true" />
                <span>Hỗ trợ COD và thanh toán online Sandbox (VNPay / QR).</span>
              </li>
            )}
            <li>
              <CheckCircle2 size={17} aria-hidden="true" />
              <span>Danh mục: {product.category} · Thương hiệu: {product.brand}.</span>
            </li>
          </ul>

          {!product.specifications?.length && product.description && (
            <p className="description">{product.description}</p>
          )}

          {product.source_url && (
            <p className="source-note">
              <a href={product.source_url} target="_blank" rel="noopener noreferrer">
                Xem nguồn {product.source_name || "Thế Giới Di Động"} ↗
              </a>
              {product.source_synced_at && (
                <> · Giá tham khảo ngày {new Date(product.source_synced_at).toLocaleDateString("vi-VN")}</>
              )}
            </p>
          )}
        </div>
      </div>

      {Boolean(product.specifications?.length) && (
        <section className="specification-panel panel">
          <h2>Thông số kỹ thuật</h2>
          <dl>
            {product.specifications?.map(({ name, value }) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      <section className="specification-panel panel">
        <h2>Đánh giá từ người mua ({reviews.length})</h2>
        {user?.role === "customer" && (
          <form className="form-stack" style={{ marginBottom: "1rem" }} onSubmit={submitReview}>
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
              Nhận xét (chỉ dành cho khách đã hoàn tất đơn mua sản phẩm này)
              <textarea name="comment" required minLength={5} maxLength={1500} placeholder="Chia sẻ trải nghiệm thực tế của bạn…" />
            </label>
            {reviewNotice && <p role="status">{reviewNotice}</p>}
            <button className="primary" disabled={reviewBusy}>Gửi đánh giá</button>
          </form>
        )}
        {reviews.length === 0 ? (
          <p>Chưa có đánh giá nào cho sản phẩm này.</p>
        ) : (
          <div className="record-list">
            {reviews.map(review => (
              <article className="panel record" key={review.id}>
                <div className="section-title">
                  <strong>{review.username} · ★ {review.rating}/5</strong>
                  <span className="status">Đã mua hàng</span>
                </div>
                <small>{new Date(review.created_at).toLocaleDateString("vi-VN")}</small>
                <p>{review.comment}</p>
              </article>
            ))}
          </div>
        )}
      </section>
    </section>
  );
}
