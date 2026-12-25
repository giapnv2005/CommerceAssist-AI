import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";

export function HeroBanner() {
  return (
    <section className="tech-hero">
      <div className="hero-copy">
        <h1>Chọn thiết bị theo nhu cầu</h1>
        <p>Tìm theo giá và so sánh tối đa 3 thiết bị.</p>
        <div className="hero-actions">
          <Link to="/products" className="primary">
            Khám phá sản phẩm <ArrowRight size={17} aria-hidden="true" />
          </Link>
          <Link className="hero-ghost" to="/assistant">
            Tư vấn chọn máy
          </Link>
        </div>
      </div>
    </section>
  );
}
