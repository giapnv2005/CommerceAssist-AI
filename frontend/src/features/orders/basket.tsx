import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { useAuth } from "../../shared/auth";
import type { Product } from "../../shared/catalog";
import { BasketContext } from "./basketContext";
import type { BasketLine } from "./basketContext";

const GUEST_KEY = "tech-basket:guest";

function readGuest(): BasketLine[] {
  try {
    return JSON.parse(localStorage.getItem(GUEST_KEY) || "[]");
  } catch {
    return [];
  }
}

export function BasketProvider({ account, children }: { account: string; children: ReactNode }) {
  const { api, user } = useAuth();
  const isCustomer = user?.role === "customer";
  const [lines, setLines] = useState<BasketLine[]>(() => (isCustomer ? [] : readGuest()));

  useEffect(() => {
    if (!isCustomer) return;
    const abort = new AbortController();
    const guestItems = readGuest();
    const sync = guestItems.length
      ? api.post(
          "/api/shop/cart/merge",
          { items: guestItems.map(line => ({ id: line.product.id, quantity: line.quantity })) },
          { signal: abort.signal },
        )
      : api.get("/api/shop/cart", { signal: abort.signal });

    sync
      .then(({ data }) => {
        if (guestItems.length) {
          localStorage.removeItem(GUEST_KEY);
        }
        setLines(data.items ?? []);
      })
      .catch(() => {
        if (!abort.signal.aborted && guestItems.length) {
          setLines(guestItems);
        }
      });
    return () => abort.abort();
  }, [account, api, isCustomer]);

  function saveGuest(next: BasketLine[]) {
    localStorage.setItem(GUEST_KEY, JSON.stringify(next));
    setLines(next);
  }

  function add(product: Product) {
    const row = lines.find(line => line.product.id === product.id);
    const nextQty = (row?.quantity ?? 0) + 1;
    if (nextQty > Math.min(product.stock, 20)) return false;
    const optimistic = row
      ? lines.map(line => (line === row ? { product, quantity: nextQty } : line))
      : [...lines, { product, quantity: 1 }];
    if (!isCustomer) {
      saveGuest(optimistic);
      return true;
    }
    setLines(optimistic);
    api
      .put(`/api/shop/cart/items/${product.id}`, { quantity: nextQty })
      .then(({ data }) => setLines(data.items ?? []))
      .catch(() => void 0);
    return true;
  }

  function change(id: string, quantity: number) {
    const optimistic = lines
      .map(line => (line.product.id === id ? { ...line, quantity } : line))
      .filter(line => line.quantity > 0);
    if (!isCustomer) {
      saveGuest(optimistic);
      return;
    }
    setLines(optimistic);
    const req =
      quantity > 0
        ? api.put(`/api/shop/cart/items/${id}`, { quantity })
        : api.delete(`/api/shop/cart/items/${id}`);
    req.then(({ data }) => setLines(data.items ?? [])).catch(() => void 0);
  }

  function clear() {
    if (!isCustomer) {
      saveGuest([]);
      return;
    }
    setLines([]);
    api.delete("/api/shop/cart").catch(() => void 0);
  }

  return (
    <BasketContext.Provider value={{ lines, add, change, clear }}>
      {children}
    </BasketContext.Provider>
  );
}
