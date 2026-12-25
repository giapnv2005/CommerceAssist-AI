import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import type { Product } from "../../shared/catalog";
import { CompareContext } from "./compareContext";

const COMPARE_ITEMS_KEY = "tech-compare:items";
const COMPARE_IDS_KEY = "tech-compare:ids";
const MAX_COMPARE = 3;

function readSavedItems(): Product[] {
  try {
    const raw = JSON.parse(localStorage.getItem(COMPARE_ITEMS_KEY) || "[]");
    return Array.isArray(raw) ? raw.slice(0, MAX_COMPARE) : [];
  } catch {
    return [];
  }
}

function persistItems(items: Product[]) {
  localStorage.setItem(COMPARE_ITEMS_KEY, JSON.stringify(items));
  localStorage.setItem(COMPARE_IDS_KEY, JSON.stringify(items.map(item => item.id)));
}

export function CompareProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Product[]>(readSavedItems);

  useEffect(() => {
    if (items.length) persistItems(items);
    else {
      localStorage.removeItem(COMPARE_ITEMS_KEY);
      localStorage.removeItem(COMPARE_IDS_KEY);
    }
  }, [items]);

  function has(id: string) {
    return items.some(item => item.id === id);
  }

  function toggle(product: Product) {
    setItems(prev => {
      const exists = prev.some(item => item.id === product.id);
      return exists
        ? prev.filter(item => item.id !== product.id)
        : [...prev.slice(-(MAX_COMPARE - 1)), product];
    });
  }

  function remove(id: string) {
    setItems(prev => prev.filter(item => item.id !== id));
  }

  function clear() {
    setItems([]);
  }

  return (
    <CompareContext.Provider value={{ items, has, toggle, remove, clear }}>
      {children}
    </CompareContext.Provider>
  );
}
