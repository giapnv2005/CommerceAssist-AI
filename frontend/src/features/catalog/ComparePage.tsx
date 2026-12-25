import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Plus, X } from "lucide-react";
import { useAuth } from "../../shared/auth";
import { money, ProductImage } from "../../shared/catalog";
import type { Product } from "../../shared/catalog";
import { useCompare } from "./compareContext";
import "./catalog.css";

const MAX_SLOTS = 3;

export function ComparePage() {
  const { api } = useAuth();
  const { items: savedItems, remove, clear } = useCompare();
  const [params, setParams] = useSearchParams();
  const [result, setResult] = useState<{ ids: string; products?: Product[] }>();
  const [attempt, setAttempt] = useState(0);
  const idsParam = params.get("ids") || savedItems.map(item => item.id).join(",");
  const items = result?.ids === idsParam ? result.products ?? [] : [];

  useEffect(() => {
    if (!idsParam) return;
    const abort = new AbortController();
    api
      .get<Product[]>("/api/shop/catalog/compare", { params: { ids: idsParam }, signal: abort.signal })
      .then(({ data }) => {
        if (!abort.signal.aborted) setResult({ ids: idsParam, products: data });
      })
      .catch(() => {
        if (!abort.signal.aborted) setResult({ ids: idsParam });
      });
    return () => abort.abort();
  }, [api, idsParam, attempt]);

  const specNames = Array.from(
    new Set(items.flatMap(item => (item.specifications ?? []).map(s => s.name))),
  );
  const emptySlots = Math.max(0, MAX_SLOTS - items.length);

  function handleRemove(id: string) {
    remove(id);
    const next = items.filter(item => item.id !== id);
    if (next.length > 0) {
      setParams({ ids: next.map(item => item.id).join(",") }, { replace: true });
    } else {
      setParams({}, { replace: true });
    }
  }

  function handleClear() {
    clear();
    setParams({}, { replace: true });
  }

  return (
    <section className="page-section">
      <div className="section-title">
        <h1>So sánh sản phẩm</h1>
        {items.length > 0 && (
          <button type="button" className="secondary" onClick={handleClear}>
            Xóa tất cả
          </button>
        )}
      </div>
      {idsParam && result?.ids !== idsParam ? (
        <p>Đang tải dữ liệu so sánh…</p>
      ) : idsParam && !result?.products ? (
        <div className="panel empty" role="alert">
          <p>Không tải được dữ liệu so sánh.</p>
          <button className="secondary" onClick={() => {
            setResult(undefined);
            setAttempt(previous => previous + 1);
          }}>Thử lại</button>
        </div>
      ) : items.length === 0 ? (
        <div className="panel empty">
          <p>{idsParam ? "Sản phẩm đã ngừng bán hoặc không còn hiển thị." : "Chọn từ 2 đến 3 sản phẩm để so sánh giá và thông số."}</p>
          <Link className="primary" to="/products">Chọn sản phẩm</Link>
        </div>
      ) : (
        <div className="panel compare-table-wrap">
          <table className="compare-table">
            <thead>
              <tr>
                <th className="compare-label-col">So sánh sản phẩm</th>
                {items.map(item => (
                  <th key={item.id} className="compare-product-col">
                    <button
                      type="button"
                      className="compare-col-remove"
                      aria-label={`Bỏ ${item.title}`}
                      onClick={() => handleRemove(item.id)}
                    >
                      <X size={14} aria-hidden="true" />
                    </button>
                    <div className="compare-col-thumb">
                      <ProductImage product={item} />
                    </div>
                    <Link className="compare-col-title" to={`/product/${item.id}`}>
                      {item.title}
                    </Link>
                    <div className="compare-col-price">{item.has_variants && "Từ "}{money(item.price, item.currency)}</div>
                    <div className="compare-col-rating">★ {item.rating.toFixed(1)}</div>
                  </th>
                ))}
                {Array.from({ length: emptySlots }).map((_, idx) => (
                  <th key={`empty-${idx}`} className="compare-product-col compare-add-col">
                    <Link to="/products" className="compare-add-box">
                      <span className="compare-slot-plus">
                        <Plus size={18} aria-hidden="true" />
                      </span>
                      <span>Thêm sản phẩm</span>
                    </Link>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                <td className="compare-label-col">Thương hiệu</td>
                {items.map(item => <td key={item.id}>{item.brand}</td>)}
                {Array.from({ length: emptySlots }).map((_, idx) => <td key={`b-${idx}`} />)}
              </tr>
              <tr>
                <td className="compare-label-col">Tình trạng</td>
                {items.map(item => (
                  <td key={item.id}>
                    {item.can_order ? `Còn ${item.stock}` : "Tham khảo / Hết hàng"}
                  </td>
                ))}
                {Array.from({ length: emptySlots }).map((_, idx) => <td key={`s-${idx}`} />)}
              </tr>
              {specNames.map(name => (
                <tr key={name}>
                  <td className="compare-label-col">{name}</td>
                  {items.map(item => {
                    const found = item.specifications?.find(s => s.name === name);
                    return <td key={item.id}>{found?.value ?? "—"}</td>;
                  })}
                  {Array.from({ length: emptySlots }).map((_, idx) => <td key={`sp-${idx}`} />)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
