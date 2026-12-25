export type ProductVariant = {
  id: string;
  sku: string;
  name: string;
  attributes: Record<string, string>;
  price: number;
  stock: number;
  active: boolean;
};

export type ProductGalleryItem = {
  id: string | null;
  url: string;
  alt_text: string;
};

export type Product = {
  id: string;
  has_variants?: boolean;
  variant_price?: number;
  variant_stock?: number;
  variant_id?: string;
  variant_name?: string;
  variant_sku?: string;
  title: string;
  category: string;
  brand: string;
  description: string;
  price: number;
  stock: number;
  rating: number;
  image: string | null;
  active: boolean;
  currency: "VND" | "USD";
  sale_price: number | null;
  can_order: boolean;
  model?: string | null;
  source_name?: string | null;
  source_url?: string | null;
  source_synced_at?: string | null;
  specifications?: { name: string; value: string }[];
  variants?: ProductVariant[];
  gallery?: ProductGalleryItem[];
};
