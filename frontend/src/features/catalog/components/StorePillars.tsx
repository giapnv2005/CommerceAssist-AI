import { MessageSquareText, ShieldCheck, Sparkles, Truck } from "lucide-react";

export function StorePillars() {
  return (
    <section className="store-pillars" aria-label="Tiện ích tại cửa hàng">
      <div className="pillar-item">
        <span className="pillar-icon" aria-hidden="true">
          <ShieldCheck size={20} />
        </span>
        <div>
          <strong>Thông số minh bạch</strong>
          <span>Hiển thị đầy đủ cấu hình và thông tin sản phẩm trước khi chọn mua.</span>
        </div>
      </div>
      <div className="pillar-item">
        <span className="pillar-icon" aria-hidden="true">
          <Truck size={20} />
        </span>
        <div>
          <strong>Thanh toán COD tiện lợi</strong>
          <span>Đặt hàng trực tuyến nhanh chóng và thanh toán khi nhận hàng.</span>
        </div>
      </div>
      <div className="pillar-item">
        <span className="pillar-icon" aria-hidden="true">
          <Sparkles size={20} />
        </span>
        <div>
          <strong>Trợ lý mua sắm</strong>
          <span>Gợi ý thiết bị theo đúng ngân sách và nhu cầu sử dụng thực tế.</span>
        </div>
      </div>
      <div className="pillar-item">
        <span className="pillar-icon" aria-hidden="true">
          <MessageSquareText size={20} />
        </span>
        <div>
          <strong>Hỗ trợ trực tuyến</strong>
          <span>Gửi yêu cầu trực tiếp và theo dõi phản hồi ngay trong tài khoản.</span>
        </div>
      </div>
    </section>
  );
}
