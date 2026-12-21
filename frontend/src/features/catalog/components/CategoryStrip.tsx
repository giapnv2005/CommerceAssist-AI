import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { categoryItems } from "../../../shared/catalog";

export function CategoryStrip({ activeCategory }: { activeCategory: string }) {
  return (
    <section className="category-section module-card" aria-label="Danh mục nổi bật">
      <div className="section-title">
        <h2>Danh mục sản phẩm</h2>
        <a href="#san-pham">
          Xem tất cả <ArrowRight size={15} aria-hidden="true" />
        </a>
      </div>
      <div className="category-grid">
        {categoryItems.map(({ name, icon: Icon }) => (
          <Link
            key={name}
            className={activeCategory === name ? "selected" : ""}
            to={`/?category=${encodeURIComponent(name)}`}
          >
            <span className="category-icon-wrap" aria-hidden="true">
              <Icon size={22} strokeWidth={1.75} />
            </span>
            <span>{name}</span>
          </Link>
        ))}
      </div>
    </section>
  );
}
