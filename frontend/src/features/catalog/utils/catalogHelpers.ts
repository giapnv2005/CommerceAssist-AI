const featuredBrandPriority = [
  "Apple",
  "Samsung",
  "Xiaomi",
  "OPPO",
  "HONOR",
  "ASUS",
  "Lenovo",
  "Dell",
  "HP",
  "Acer",
  "MSI",
  "Sony",
  "LG",
  "Logitech",
];

const preferredSpecPatterns = [
  /kích thước màn hình|màn hình/i,
  /ram|bộ nhớ trong|ổ cứng|dung lượng/i,
  /chip|cpu|vi xử lý/i,
  /tần số quét|độ phân giải/i,
];

export function selectQuickBrands(brands: string[] = []): string[] {
  const byLower = new Map(brands.map(brand => [brand.toLowerCase(), brand]));
  const picked: string[] = [];
  for (const name of featuredBrandPriority) {
    const found = byLower.get(name.toLowerCase());
    if (found && !picked.includes(found)) picked.push(found);
    if (picked.length >= 6) return picked;
  }
  for (const brand of brands) {
    if (!picked.includes(brand)) picked.push(brand);
    if (picked.length >= 6) break;
  }
  return picked;
}

export function extractSpecChips(specs?: { name: string; value: string }[]): string[] {
  if (!specs?.length) return [];
  const chosen: string[] = [];
  for (const pattern of preferredSpecPatterns) {
    if (chosen.length >= 2) break;
    const match = specs.find(
      item => pattern.test(item.name) && item.value && !chosen.includes(item.value),
    );
    if (match) {
      const cleaned = match.value.split(/[\n,;]/)[0].trim();
      if (cleaned && cleaned.length <= 28) {
        chosen.push(cleaned);
      }
    }
  }
  return chosen;
}
