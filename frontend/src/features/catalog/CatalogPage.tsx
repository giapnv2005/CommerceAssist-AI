import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useAuth } from "../../shared/auth";
import { categoryItems } from "../../shared/catalog";
import type { Product } from "../../shared/catalog";
import { ProductCard } from "./components/ProductCard";
import { selectQuickBrands } from "./utils/catalogHelpers";
import "./catalog.css";

const pageSize = 12;

type CatalogResult = { items: Product[]; total: number; brands: string[] };

export function Catalog() {
  const { api } = useAuth();
  const [params, setParams] = useSearchParams();
  const [response, setResponse] = useState<{ query: string; data?: CatalogResult }>();
  const [attempt, setAttempt] = useState(0);

  const query = params.toString();
  const result = response?.query === query ? response.data : undefined;
  const error = response?.query === query && !result;
  const category = params.get("category") ?? "";
  const activeBrand = params.get("brand") ?? "";
  const activeMaxPrice = params.get("max_price") ?? "";
  const activeSort = params.get("sort") ?? "featured";
  const searchQuery = params.get("q") ?? "";
  const requestedPage = Number(params.get("page"));
  const page = Number.isSafeInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1;
  const hasFilters = Boolean(category || activeBrand || activeMaxPrice || searchQuery || params.get("sort") || page > 1);

  useEffect(() => {
    const abort = new AbortController();
    const filters = new URLSearchParams(query);
    filters.set("page", String(page));
    filters.set("size", String(pageSize));
    api
      .get<CatalogResult>("/api/shop/catalog", { params: filters, signal: abort.signal })
      .then(({ data }) => {
        if (abort.signal.aborted) return;
        const lastPage = Math.max(1, Math.ceil(data.total / pageSize));
        if (page > lastPage) {
          filters.delete("size");
          filters.set("page", String(lastPage));
          setParams(filters, { replace: true });
          return;
        }
        setResponse({ query, data });
      })
      .catch(() => {
        if (!abort.signal.aborted) setResponse({ query });
      });
    return () => abort.abort();
  }, [api, query, page, attempt, setParams]);

  function setFilter(name: string, value: string) {
    if (name === "page") window.scrollTo({ top: 0, behavior: "instant" });
    setParams(previous => {
      const next = new URLSearchParams(previous);
      if (name !== "page") next.delete("page");
      if (name === "category") next.delete("brand");
      if (value) next.set(name, value);
      else next.delete(name);
      return next;
    });
  }

  const quickBrands = selectQuickBrands(result?.brands);

  return (
    <section id="san-pham" className="catalog-section module-card">
      <div className="section-title">
        <div>
          <h1>
            {searchQuery ? `Kết quả cho “${searchQuery}”` : category || "Tất cả sản phẩm"}
          </h1>
          {result && <p>{result.total} sản phẩm</p>}
        </div>
        {hasFilters && <Link to="/products">Xóa bộ lọc</Link>}
      </div>

      {!searchQuery && (
        <div className="catalog-tabs" role="group" aria-label="Lọc theo danh mục">
          <button
            type="button"
            aria-pressed={!category}
            className={`catalog-tab ${!category ? "active" : ""}`}
            onClick={() => setFilter("category", "")}
          >
            Tất cả
          </button>
          {categoryItems.map(({ name, icon: Icon }) => {
            const isSelected = category === name;
            return (
              <button
                type="button"
                aria-pressed={isSelected}
                key={name}
                className={`catalog-tab ${isSelected ? "active" : ""}`}
                onClick={() => setFilter("category", name)}
              >
                <Icon size={15} strokeWidth={1.85} aria-hidden="true" />
                <span>{name}</span>
              </button>
            );
          })}
        </div>
      )}

      <div className="catalog-toolbar">
        <div className="brand-pills" role="group" aria-label="Lọc nhanh theo thương hiệu">
          {quickBrands.map(brand => (
            <button
              key={brand}
              type="button"
              className={`filter-chip ${activeBrand === brand ? "active" : ""}`}
              aria-pressed={activeBrand === brand}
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
        <div className="catalog-state" role="alert">
          <p>Không tải được danh sách sản phẩm.</p>
          <button className="secondary" onClick={() => {
            setResponse(undefined);
            setAttempt(value => value + 1);
          }}>Thử lại</button>
        </div>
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

      {result && result.total > pageSize && (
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
            Trang {page} / {Math.ceil(result.total / pageSize)}
          </span>
          <button
            type="button"
            disabled={page * pageSize >= result.total}
            onClick={() => setFilter("page", String(page + 1))}
          >
            Sau
            <ChevronRight size={17} aria-hidden="true" />
          </button>
        </nav>
      )}
    </section>
  );
}
