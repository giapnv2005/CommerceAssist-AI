import { createContext, useContext } from "react";
import type { Product } from "../../shared/catalog";

export type BasketLine = { product: Product; quantity: number };

export function basketItem({ product, quantity }: BasketLine) {
  return { id: product.id, variant_id: product.variant_id, quantity };
}

export type Basket = {
  lines: BasketLine[];
  add: (product: Product) => boolean;
  change: (product: Product, quantity: number) => void;
  syncing: boolean;
  syncError: string;
  clear: () => void;
};

export const BasketContext = createContext<Basket | null>(null);

export function useBasket() {
  const basket = useContext(BasketContext);
  if (!basket) throw new Error("BasketProvider is required");
  return basket;
}
