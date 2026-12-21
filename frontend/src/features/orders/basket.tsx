import { useState } from "react";
import type { ReactNode } from "react";
import { BasketContext } from "./basketContext";
import type { BasketLine } from "./basketContext";

export function BasketProvider({ account, children }: { account: string; children: ReactNode }) {
  const key = `tech-basket:${account}`;
  const [lines, setLines] = useState<BasketLine[]>(() => {
    try { return JSON.parse(localStorage.getItem(key) || "[]"); } catch { return []; }
  });
  function save(next: BasketLine[]) {
    localStorage.setItem(key, JSON.stringify(next));
    setLines(next);
  }
  return <BasketContext.Provider value={{
    lines,
    add(product) {
      const row = lines.find(line => line.product.id === product.id);
      if ((row?.quantity ?? 0) >= Math.min(product.stock, 20)) return false;
      save(row ? lines.map(line => line === row ? { product, quantity: line.quantity + 1 } : line)
        : [...lines, { product, quantity: 1 }]);
      return true;
    },
    change(id, quantity) {
      save(lines.map(line => line.product.id === id ? { ...line, quantity } : line).filter(line => line.quantity > 0));
    },
    clear: () => save([]),
  }}>{children}</BasketContext.Provider>;
}
