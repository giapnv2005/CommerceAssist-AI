import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../shared/auth";
import type { Product } from "../../shared/catalog";
import { CategoryStrip } from "./components/CategoryStrip";
import { HeroBanner } from "./components/HeroBanner";
import { ProductCard } from "./components/ProductCard";
import { StorePillars } from "./components/StorePillars";
import "./catalog.css";

export function HomePage() {
  const { api } = useAuth();
  const [featured, setFeatured] = useState<Product[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const abort = new AbortController();
    api
      .get("/api/shop/catalog", { params: { sort: "featured", size: 8 }, signal: abort.signal })
      .then(({ data }) => {
        if (!abort.signal.aborted) setFeatured(data.items);
      })
      .catch(() => {
        if (!abort.signal.aborted) setFailed(true);
      });
    return () => abort.abort();
  }, [api, attempt]);

  return (
    <>
      <HeroBanner />
      <CategoryStrip />

      <section className="catalog-section module-card" aria-label="Sản phẩm nổi bật">
        <div className="section-title">
          <h2>Sản phẩm nổi bật</h2>
          <Link to="/products">Xem tất cả →</Link>
        </div>

        {failed ? (
          <div className="catalog-state" role="alert">
            <p>Không tải được sản phẩm nổi bật.</p>
            <button className="secondary" onClick={() => {
              setFailed(false);
              setAttempt(value => value + 1);
            }}>Thử lại</button>
          </div>
        ) : !featured ? (
          <div className="skeleton-grid" aria-busy="true" aria-label="Đang tải sản phẩm nổi bật">
            {Array.from({ length: 8 }).map((_, idx) => (
              <div className="skeleton-card" key={idx} />
            ))}
          </div>
        ) : featured.length === 0 ? (
          <div className="catalog-state">
            <p>Hiện chưa có sản phẩm nổi bật.</p>
          </div>
        ) : (
          <div className="product-grid">
            {featured.map(product => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        )}
      </section>

      <StorePillars />
    </>
  );
}
