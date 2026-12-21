import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useAuth } from "../../shared/auth";
import { categoryItems } from "../../shared/catalog";
import type { Product } from "../../shared/catalog";
import { CategoryStrip } from "./components/CategoryStrip";
import { HeroBanner } from "./components/HeroBanner";
import { ProductCard } from "./components/ProductCard";
import { StorePillars } from "./components/StorePillars";
import { selectQuickBrands } from "./utils/catalogHelpers";
import "./catalog.css";

export function Catalog() {
  const { api } = useAuth();
  const [params, setParams] = useSearchParams();
  const [result, setResult] = useState<{ items: Product[]; total: number; brands: string[] }>();
  const [error, setError] = useState(false);

  const query = params.toString();
  const category = params.get("category") ?? "";
  const activeBrand = params.get("brand") ?? "";
  const activeMaxPrice = params.get("max_price") ?? "";
  const activeSort = params.get("sort") ?? "featured";
  const searchQuery = params.get("q") ?? "";
  const page = Number(params.get("page")) || 1;
  const browsing = Boolean(query);
  const hasFilters = Boolean(category || activeBrand || activeMaxPrice || searchQuery || params.get("sort"));

  useEffect(() => {
    const abort = new AbortController();
    api
      .get("/api/shop/catalog", { params: new URLSearchParams(query), signal: abort.signal })
      .then(({ data }) => {
        setResult(data);
        setError(false);
      })
      .catch(() => {
        if (!abort.signal.aborted) setError(true);
      });
    return () => abort.abort();
  }, [api, query]);

  function setFilter(name: string, value: string) {
    setParams(previous => {
      const next = new URLSearchParams(previous);
      if (name !== "page") next.delete("page");
      if (value) next.set(name, value);
      else next.delete(name);
      return next;
    });
  }

  const quickBrands = selectQuickBrands(result?.brands);

  return (
    <>
      {!browsing && <HeroBanner />}
      {!browsing && <CategoryStrip activeCategory={category} />}

      <section id="san-pham" className="catalog-section module-card">
        <div className="section-title">
          <div>
            <h2>
              {searchQuery ? `Kết quả cho “${searchQuery}”` : category || "Gợi ý cho bạn"}
            </h2>
            {result && <p>{result.total} sản phẩm</p>}
          </div>
          {hasFilters && <Link to="/">Xóa bộ lọc</Link>}
        </div>

        {!searchQuery && (
          <div className="tgdd-tabs" role="tablist" aria-label="Lọc nhanh theo danh mục">
            <button
              type="button"
              role="tab"
              aria-selected={!category}
              className={`tgdd-tab ${!category ? "active" : ""}`}
              onClick={() => setFilter("category", "")}
            >
              Tất cả
            </button>
            {categoryItems.map(({ name, icon: Icon }) => {
              const isSelected = category === name;
              return (
                <button
                  type="button"
                  role="tab"
                  aria-selected={isSelected}
                  key={name}
                  className={`tgdd-tab ${isSelected ? "active" : ""}`}
                  onClick={() => setFilter("category", name)}
                >
                  <Icon size={15} strokeWidth={1.85} aria-hidden="true" />
                  <span>{name}</span>
                </button>
              );
            })}
          </div>
        )}

        <div className="tgdd-toolbar">
          <div className="brand-pills" aria-label="Lọc nhanh thương hiệu">
            {quickBrands.map(brand => (
              <button
                key={brand}
                type="button"
                className={`filter-chip ${activeBrand === brand ? "active" : ""}`}
                onClick={() => setFilter("brand", activeBrand === brand ? "" : brand)}
              >
                {brand}
              </button>
            ))}
          </div>

          <div className="filters">
            <select
              aria-label="Thương hiệu"
              value={activeBrand}
              onChange={e => setFilter("brand", e.target.value)}
            >
              <option value="">Tất cả thương hiệu</option>
              {result?.brands.map(brand => (
                <option key={brand} value={brand}>
                  {brand}
                </option>
              ))}
            </select>

            <select
              aria-label="Mức giá"
              value={activeMaxPrice}
              onChange={e => setFilter("max_price", e.target.value)}
            >
              <option value="">Tất cả mức giá</option>
              <option value="5000000">Đến 5 triệu</option>
              <option value="15000000">Đến 15 triệu</option>
              <option value="30000000">Đến 30 triệu</option>
            </select>

            <select
              aria-label="Sắp xếp"
              value={activeSort}
              onChange={e => setFilter("sort", e.target.value === "featured" ? "" : e.target.value)}
            >
              <option value="featured">Nổi bật</option>
              <option value="new">Mới nhất</option>
              <option value="price_asc">Giá tăng dần</option>
              <option value="price_desc">Giá giảm dần</option>
            </select>
          </div>
        </div>

        {error ? (
          <p className="catalog-state error" role="alert">
            Không tải được danh sách sản phẩm.
          </p>
        ) : !result ? (
          <div className="skeleton-grid" aria-busy="true" aria-label="Đang tải sản phẩm">
            {Array.from({ length: 8 }).map((_, idx) => (
              <div className="skeleton-card" key={idx} />
            ))}
          </div>
        ) : result.items.length === 0 ? (
          <div className="catalog-state">
            <p>Không tìm thấy sản phẩm phù hợp với bộ lọc hiện tại.</p>
          </div>
        ) : (
          <div className="product-grid">
            {result.items.map(product => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        )}

        {result && result.total > 12 && (
          <nav className="pager" aria-label="Phân trang">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setFilter("page", String(page - 1))}
            >
              <ChevronLeft size={17} aria-hidden="true" />
              Trước
            </button>
            <span>
              Trang {page} / {Math.ceil(result.total / 12)}
            </span>
            <button
              type="button"
              disabled={page * 12 >= result.total}
              onClick={() => setFilter("page", String(page + 1))}
            >
              Sau
              <ChevronRight size={17} aria-hidden="true" />
            </button>
          </nav>
        )}
      </section>

      {!browsing && <StorePillars />}
    </>
  );
}
