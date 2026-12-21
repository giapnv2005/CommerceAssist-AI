import type { LucideIcon } from "lucide-react";
import {
  Cpu,
  Headphones,
  Keyboard,
  Laptop,
  Monitor,
  Smartphone,
  Tablet,
  Watch,
} from "lucide-react";

export type CategoryItem = {
  readonly name: string;
  readonly slug: string;
  readonly icon: LucideIcon;
};

export const categoryItems: readonly CategoryItem[] = [
  { name: "Điện thoại", slug: "smartphone", icon: Smartphone },
  { name: "Laptop", slug: "laptop", icon: Laptop },
  { name: "Máy tính bảng", slug: "tablet", icon: Tablet },
  { name: "Linh kiện PC", slug: "cpu", icon: Cpu },
  { name: "Màn hình", slug: "monitor", icon: Monitor },
  { name: "Phụ kiện", slug: "keyboard", icon: Keyboard },
  { name: "Âm thanh", slug: "headphones", icon: Headphones },
  { name: "Đồng hồ", slug: "watch", icon: Watch },
];

export const categories = categoryItems.map(
  item => [item.name, item.slug] as const,
);
