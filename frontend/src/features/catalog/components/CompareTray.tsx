import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ChevronDown, ChevronUp, Plus, X } from "lucide-react";
import { ProductImage } from "../../../shared/catalog";
import { useCompare } from "../compareContext";

const MAX_SLOTS = 3;

export function CompareTray() {
  const { items, remove } = useCompare();
  const [collapsed, setCollapsed] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();

  if (
    items.length === 0 ||
    (!["/", "/products", "/wishlist"].includes(location.pathname) &&
      !location.pathname.startsWith("/product/"))
  ) {
    return null;
  }

  const idsParam = items.map(item => item.id).join(",");
  const emptySlots = Math.max(0, MAX_SLOTS - items.length);

  if (collapsed) {
    return (
      <div className="compare-tray-pill">
        <button type="button" className="primary" onClick={() => setCollapsed(false)}>
          So sánh ({items.length})
          <ChevronUp size={16} aria-hidden="true" />
        </button>
      </div>
    );
  }

  return (
    <aside className="compare-tray" aria-label="Thanh so sánh sản phẩm">
      <div className="compare-tray-inner">
        <div className="compare-tray-slots">
          {items.map(item => (
            <div className="compare-slot" key={item.id}>
              <button
                type="button"
                className="compare-slot-remove"
                aria-label={`Bỏ ${item.title} khỏi so sánh`}
                onClick={() => remove(item.id)}
              >
                <X size={13} aria-hidden="true" />
              </button>
              <div className="compare-slot-thumb">
                <ProductImage product={item} />
              </div>
              <span className="compare-slot-title">{item.title}</span>
            </div>
          ))}

          {Array.from({ length: emptySlots }).map((_, idx) => (
            <Link className="compare-slot compare-slot-empty" key={idx} to="/products" aria-label="Thêm sản phẩm so sánh">
              <span className="compare-slot-plus">
                <Plus size={16} aria-hidden="true" />
              </span>
              <span>Thêm sản phẩm</span>
            </Link>
          ))}
        </div>

        <div className="compare-tray-actions">
          <button
            type="button"
            className="primary compare-go-btn"
            disabled={items.length < 2}
            onClick={() => navigate(`/compare?ids=${encodeURIComponent(idsParam)}`)}
          >
            So sánh ngay
          </button>
          <button
            type="button"
            className="secondary compare-collapse-btn"
            onClick={() => setCollapsed(true)}
          >
            <span>Thu gọn</span>
            <ChevronDown size={15} aria-hidden="true" />
          </button>
        </div>
      </div>
    </aside>
  );
}
