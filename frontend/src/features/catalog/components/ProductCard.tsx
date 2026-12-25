import { Link } from "react-router-dom";
import { Check, PlusCircle, Star } from "lucide-react";
import { money, ProductImage } from "../../../shared/catalog";
import type { Product } from "../../../shared/catalog";
import { useCompare } from "../compareContext";
import { extractSpecChips } from "../utils/catalogHelpers";

export function ProductCard({ product }: { product: Product }) {
  const { has, toggle } = useCompare();
  const inCompare = has(product.id);
  const specChips = extractSpecChips(product.specifications);
  const badgeClass = product.can_order
    ? "badge-instock"
    : product.sale_price
      ? "badge-out"
      : "badge-ref";
  const badgeText = product.can_order
    ? "Còn hàng"
    : product.sale_price
      ? "Hết hàng"
      : "Giá tham khảo";

  return (
    <article className="product-card">
      <Link className="product-card-link" to={`/product/${product.id}`}>
        <div className="card-badges">
          <span className={`badge-pill ${badgeClass}`}>{badgeText}</span>
          <span className="badge-brand">{product.brand}</span>
        </div>

        <div className="product-thumb">
          <ProductImage product={product} />
        </div>

        <div className="product-copy">
          <h3>{product.title}</h3>
          {specChips.length > 0 && (
            <div className="spec-chips">
              {specChips.map(chip => (
                <span className="spec-chip" key={chip}>
                  {chip}
                </span>
              ))}
            </div>
          )}

          <div className="product-price-wrap">
            <strong className={product.can_order ? "" : "price-ref"}>
              {product.has_variants && "Từ "}
              {product.price ? money(product.price, product.currency) : "Chưa có giá"}
            </strong>
            <div className="product-meta">
              {product.rating > 0 ? (
                <span className="product-rating">
                  <Star size={13} fill="currentColor" aria-hidden="true" />
                  {product.rating.toFixed(1)}
                </span>
              ) : (
                <span>{product.brand}</span>
              )}
              <span>{product.category}</span>
            </div>
          </div>
        </div>
      </Link>

      <div className="product-card-footer">
        <button
          type="button"
          className={`compare-toggle-btn ${inCompare ? "active" : ""}`}
          aria-pressed={inCompare}
          aria-label={`So sánh ${product.title}`}
          onClick={() => toggle(product)}
        >
          {inCompare ? (
            <>
              <Check size={14} aria-hidden="true" />
              <span>Đã thêm so sánh</span>
            </>
          ) : (
            <>
              <PlusCircle size={14} aria-hidden="true" />
              <span>So sánh</span>
            </>
          )}
        </button>
      </div>
    </article>
  );
}
