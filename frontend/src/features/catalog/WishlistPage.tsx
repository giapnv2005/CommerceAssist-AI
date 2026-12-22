import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../shared/auth";
import { money, ProductImage } from "../../shared/catalog";
import type { Product } from "../../shared/catalog";
import "./catalog.css";

export function WishlistPage() {
  const { api } = useAuth();
  const [items, setItems] = useState<Product[]>();
  const [error, setError] = useState("");

  useEffect(() => {
    const abort = new AbortController();
    api
      .get("/api/shop/wishlist", { signal: abort.signal })
      .then(({ data }) => setItems(data))
      .catch(() => {
        if (!abort.signal.aborted) setError("Không tải được danh sách yêu thích.");
      });
    return () => abort.abort();
  }, [api]);

  async function remove(id: string) {
    await api.delete(`/api/shop/wishlist/${id}`).catch(() => void 0);
    setItems(prev => prev?.filter(item => item.id !== id));
  }

  return (
    <section className="page-section">
      <h1>Sản phẩm yêu thích</h1>
      {error && <p className="error" role="alert">{error}</p>}
      {!items ? (
        !error && <p>Đang tải…</p>
      ) : items.length === 0 ? (
        <div className="panel empty">
          <p>Bạn chưa lưu sản phẩm yêu thích nào.</p>
          <Link className="primary" to="/">Khám phá cửa hàng</Link>
        </div>
      ) : (
        <div className="record-list">
          {items.map(product => (
            <div className="panel basket-line" key={product.id}>
              <ProductImage product={product} />
              <div>
                <Link to={`/product/${product.id}`}>{product.title}</Link>
                <strong>{money(product.price, product.currency)}</strong>
              </div>
              <button type="button" className="secondary" onClick={() => void remove(product.id)}>
                Bỏ thích
              </button>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
