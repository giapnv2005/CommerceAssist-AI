import { useState } from "react";
import { ImageOff } from "lucide-react";
import { categoryItems } from "./categories";
import type { Product } from "./types";

export function ProductImage({
  product,
  showFallbackLabel = false,
}: {
  product: Product;
  showFallbackLabel?: boolean;
}) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  const index = Math.max(0, categoryItems.findIndex(item => item.name === product.category));

  if (product.image && failedUrl !== product.image) {
    return (
      <img
        className="device-photo"
        src={product.image}
        alt={product.title}
        loading="lazy"
        onError={e => setFailedUrl(e.currentTarget.getAttribute("src"))}
      />
    );
  }

  if (product.source_url) {
    return (
      <div className="product-image-unavailable">
        <ImageOff size={24} aria-hidden="true" />
        <span>Chưa tải được ảnh sản phẩm</span>
      </div>
    );
  }

  return (
    <>
      <div className="device-sprite" role="img" aria-label={`Ảnh minh họa ${product.category}`}>
        <span style={{ backgroundPosition: `${((index % 4) * 100) / 3}% ${index < 4 ? 0 : 100}%` }} />
      </div>
      {showFallbackLabel && <figcaption>Ảnh minh họa danh mục</figcaption>}
    </>
  );
}
