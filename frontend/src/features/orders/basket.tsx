import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { useAuth } from "../../shared/auth";
import type { Product } from "../../shared/catalog";
import { BasketContext, basketItem } from "./basketContext";
import type { BasketLine } from "./basketContext";

const GUEST_KEY = "tech-basket:guest";

function readGuest(): BasketLine[] {
  try {
    const items = JSON.parse(localStorage.getItem(GUEST_KEY) || "[]");
    return Array.isArray(items) ? items.filter(line => line?.product?.id && line.quantity > 0) : [];
  } catch {
    return [];
  }
}

export function BasketProvider({ account, children }: { account: string; children: ReactNode }) {
  const { api, user } = useAuth();
  const isCustomer = user?.role === "customer";
  const [lines, setLines] = useState<BasketLine[]>(() => (isCustomer ? [] : readGuest()));

  const [syncing, setSyncing] = useState(isCustomer);
  const [syncError, setSyncError] = useState("");

  useEffect(() => {
    if (!isCustomer) return;
    const abort = new AbortController();
    const guestItems = readGuest();
    async function sync() {
      await Promise.resolve();
      if (abort.signal.aborted) return;
      const { data } = guestItems.length
        ? await api.post("/api/shop/cart/merge", { items: guestItems.map(basketItem) }, { signal: abort.signal })
        : await api.get("/api/shop/cart", { signal: abort.signal });
      if (abort.signal.aborted) return;
      if (guestItems.length) localStorage.removeItem(GUEST_KEY);
      setLines(data.items);
    }

    sync()
      .catch(() => {
        if (!abort.signal.aborted) setSyncError("Không đồng bộ được giỏ hàng. Vui lòng tải lại trang.");
      })
      .finally(() => {
        if (!abort.signal.aborted) setSyncing(false);
      });
    return () => abort.abort();
  }, [account, api, isCustomer]);

  function saveGuest(next: BasketLine[]) {
    localStorage.setItem(GUEST_KEY, JSON.stringify(next));
    setLines(next);
  }

  function add(product: Product) {
    if (syncing || !product.can_order || (product.has_variants && !product.variant_id)) return false;
    const row = lines.find(line => line.product.id === product.id && line.product.variant_id === product.variant_id);
    const quantity = (row?.quantity ?? 0) + 1;
    if (quantity > Math.min(product.stock, 20) || (!row && lines.length >= 50)) return false;
    change(product, quantity);
    return true;
  }

  function change(product: Product, quantity: number) {
    if (syncing) return;
    const row = lines.find(line => line.product.id === product.id && line.product.variant_id === product.variant_id);
    const next = row
      ? lines.map(line => line === row ? { product, quantity } : line).filter(line => line.quantity > 0)
      : [...lines, { product, quantity }];
    if (!isCustomer) {
      saveGuest(next);
      return;
    }
    setSyncError("");
    setSyncing(true);
    setLines(next);
    api.put(`/api/shop/cart/items/${product.id}`, { quantity, variant_id: product.variant_id })
      .then(({ data }: { data: { items: BasketLine[] } }) => {
        setLines(data.items);
        const updated = data.items.find(line =>
          line.product.id === product.id && line.product.variant_id === product.variant_id
        );
        if (quantity > 0 && updated?.quantity !== quantity) {
          setSyncError("Tồn kho vừa thay đổi. Kiểm tra lại số lượng trong giỏ hàng.");
        }
      })
      .catch(() => {
        setLines(lines);
        setSyncError("Không lưu được thay đổi. Kiểm tra tồn kho rồi thử lại.");
      })
      .finally(() => setSyncing(false));
  }

  function clear() {
    setLines([]);
  }

  return (
    <BasketContext.Provider value={{ lines, add, change, clear, syncing, syncError }}>
      {children}
    </BasketContext.Provider>
  );
}
