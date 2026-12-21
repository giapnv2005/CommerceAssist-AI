export const money = (value: number, currency: "VND" | "USD" = "VND") =>
  new Intl.NumberFormat("vi-VN", { style: "currency", currency }).format(value);
