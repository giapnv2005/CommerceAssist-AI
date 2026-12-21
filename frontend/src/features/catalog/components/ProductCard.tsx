import { Link } from "react-router-dom";
import { Star } from "lucide-react";
import { money, ProductImage } from "../../../shared/catalog";
import type { Product } from "../../../shared/catalog";
import { extractSpecChips } from "../utils/catalogHelpers";

export function ProductCard({ product }: { product: Product }) {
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
    <Link className="product-card" to={`/product/${product.id}`}>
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
  );
}
