import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";

export function HeroBanner() {
  return (
    <section className="tech-hero">
      <div className="hero-copy">
        <span className="hero-eyebrow">TechNova Store</span>
        <h1>
          Công nghệ tinh gọn,
          <br />
          chọn nhanh đúng nhu cầu<span>.</span>
        </h1>
        <p>
          Điện thoại, laptop, máy tính bảng và linh kiện chính hãng với thông số rõ ràng cho học
          tập, công việc và giải trí.
        </p>
        <div className="hero-actions">
          <a href="#san-pham" className="primary">
            Khám phá sản phẩm <ArrowRight size={17} aria-hidden="true" />
          </a>
          <Link className="hero-ghost" to={`/?category=${encodeURIComponent("Điện thoại")}`}>
            Điện thoại
          </Link>
          <Link className="hero-ghost" to={`/?category=${encodeURIComponent("Laptop")}`}>
            Laptop
          </Link>
        </div>
      </div>
    </section>
  );
}
