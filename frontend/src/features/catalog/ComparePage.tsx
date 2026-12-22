import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useAuth } from "../../shared/auth";
import { money, ProductImage } from "../../shared/catalog";
import type { Product } from "../../shared/catalog";
import "./catalog.css";

const COMPARE_KEY = "tech-compare:ids";

export function ComparePage() {
  const { api } = useAuth();
  const [params, setParams] = useSearchParams();
  const [items, setItems] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);

  const idsParam = params.get("ids") || (() => {
    try {
      const saved: string[] = JSON.parse(localStorage.getItem(COMPARE_KEY) || "[]");
      return saved.join(",");
    } catch {
      return "";
    }
  })();

  useEffect(() => {
    const abort = new AbortController();
    if (!idsParam) {
      Promise.resolve().then(() => {
        if (!abort.signal.aborted) {
          setItems([]);
          setLoading(false);
        }
      });
      return () => abort.abort();
    }
    api
      .get("/api/shop/catalog/compare", { params: { ids: idsParam }, signal: abort.signal })
      .then(({ data }) => {
        setItems(data);
        setLoading(false);
      })
      .catch(() => {
        if (!abort.signal.aborted) setLoading(false);
      });
    return () => abort.abort();
  }, [api, idsParam]);

  const specNames = Array.from(
    new Set(items.flatMap(item => (item.specifications ?? []).map(s => s.name))),
  );

  function clearCompare() {
    localStorage.removeItem(COMPARE_KEY);
    setParams({});
    setItems([]);
  }

  return (
    <section className="page-section">
      <div className="section-title">
        <h1>So sánh sản phẩm</h1>
        {items.length > 0 && (
          <button type="button" className="secondary" onClick={clearCompare}>Xóa danh sách so sánh</button>
        )}
      </div>
      {loading ? (
        <p>Đang tải dữ liệu so sánh…</p>
      ) : items.length === 0 ? (
        <div className="panel empty">
          <p>Chưa chọn sản phẩm nào để so sánh. Hãy bấm “So sánh” ở trang chi tiết 2–3 sản phẩm.</p>
          <Link className="primary" to="/">Về cửa hàng</Link>
        </div>
      ) : (
        <div className="panel" style={{ overflowX: "auto" }}>
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead>
              <tr>
                <th style={{ textAlign: "left", padding: "0.75rem" }}>Tiêu chí</th>
                {items.map(item => (
                  <th key={item.id} style={{ textAlign: "left", padding: "0.75rem", minWidth: 220 }}>
                    <ProductImage product={item} />
                    <div><Link to={`/product/${item.id}`}>{item.title}</Link></div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                <td style={{ padding: "0.5rem 0.75rem", fontWeight: 600 }}>Giá</td>
                {items.map(item => (
                  <td key={item.id} style={{ padding: "0.5rem 0.75rem" }}>
                    <strong>{money(item.price, item.currency)}</strong>
                  </td>
                ))}
              </tr>
              <tr>
                <td style={{ padding: "0.5rem 0.75rem", fontWeight: 600 }}>Thương hiệu</td>
                {items.map(item => <td key={item.id} style={{ padding: "0.5rem 0.75rem" }}>{item.brand}</td>)}
              </tr>
              <tr>
                <td style={{ padding: "0.5rem 0.75rem", fontWeight: 600 }}>Đánh giá</td>
                {items.map(item => <td key={item.id} style={{ padding: "0.5rem 0.75rem" }}>★ {item.rating.toFixed(1)}</td>)}
              </tr>
              <tr>
                <td style={{ padding: "0.5rem 0.75rem", fontWeight: 600 }}>Tình trạng</td>
                {items.map(item => (
                  <td key={item.id} style={{ padding: "0.5rem 0.75rem" }}>
                    {item.can_order ? `Còn ${item.stock}` : "Tham khảo / Hết hàng"}
                  </td>
                ))}
              </tr>
              {specNames.map(name => (
                <tr key={name}>
                  <td style={{ padding: "0.5rem 0.75rem", fontWeight: 600 }}>{name}</td>
                  {items.map(item => {
                    const found = item.specifications?.find(s => s.name === name);
                    return <td key={item.id} style={{ padding: "0.5rem 0.75rem" }}>{found?.value ?? "—"}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
