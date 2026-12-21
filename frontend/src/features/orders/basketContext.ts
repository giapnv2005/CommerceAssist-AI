import { createContext, useContext } from "react";
import type { Product } from "../../shared/catalog";

export type BasketLine = { product: Product; quantity: number };

export type Basket = {
  lines: BasketLine[];
  add: (product: Product) => boolean;
  change: (id: string, quantity: number) => void;
  clear: () => void;
};

export const BasketContext = createContext<Basket | null>(null);

export function useBasket() {
  const basket = useContext(BasketContext);
  if (!basket) throw new Error("BasketProvider is required");
  return basket;
}
