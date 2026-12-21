import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { CheckCircle2, PackageCheck } from "lucide-react";
import { useAuth } from "../../shared/auth";
import { money, ProductImage } from "../../shared/catalog";
import type { Product } from "../../shared/catalog";
import "./catalog.css";

export function ProductPage({ onAddToCart }: { onAddToCart: (product: Product) => boolean }) {
  const { id } = useParams();
  const { api, user } = useAuth();
  const [state, setState] = useState<{ id?: string; product?: Product; error?: boolean }>({});
  const [feedback, setFeedback] = useState<{ id: string; added: boolean }>();

  useEffect(() => {
    const abort = new AbortController();
    api
      .get(`/api/shop/catalog/${id}`, { signal: abort.signal })
      .then(({ data }) => setState({ id, product: data }))
      .catch(() => {
        if (!abort.signal.aborted) setState({ id, error: true });
      });
    return () => abort.abort();
  }, [api, id]);

  if (state.id !== id) return <div className="panel catalog-state">Đang tải sản phẩm…</div>;
  if (state.error || !state.product) {
    return (
      <div className="panel catalog-state error" role="alert">
        Không tải được sản phẩm.
      </div>
    );
  }

  const { product } = state;
  const stockBadgeClass = product.can_order
    ? "badge-instock"
    : product.sale_price
      ? "badge-out"
      : "badge-ref";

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
          <ProductImage product={product} showFallbackLabel />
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
                ? `Còn ${product.stock} sản phẩm`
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
                ? `Sẵn sàng giao hàng (${product.stock} sản phẩm)`
                : product.sale_price
                  ? "Tạm hết hàng"
                  : "Sản phẩm tham khảo · Chưa mở bán"}
            </span>
          </p>

          <div className="detail-price-box">
            <span className="detail-price-label">
              {product.can_order ? "Giá bán" : "Giá tham khảo"}
            </span>
            <p className={`detail-price ${product.can_order ? "" : "price-ref"}`}>
              {product.price ? money(product.price, product.currency) : "Chưa có giá bán"}
            </p>
          </div>

          {(user?.role === "customer" || !user) && product.can_order && (
            <div className="detail-cta-row">
              {user?.role === "customer" && (
                <button
                  type="button"
                  className="primary"
                  onClick={() => setFeedback({ id: product.id, added: onAddToCart(product) })}
                >
                  Thêm vào giỏ
                </button>
              )}
              {!user && (
                <Link
                  className="primary"
                  state={{ from: { pathname: `/product/${product.id}` } }}
                  to="/login"
                >
                  Đăng nhập để mua
                </Link>
              )}
            </div>
          )}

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
                <span>Hỗ trợ thanh toán khi nhận hàng (COD).</span>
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
              {product.currency === "USD" && <> · Giá tham khảo trong dữ liệu Amazon 2023</>}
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
    </section>
  );
}
