# Lộ trình hoàn thiện CommerceAssist AI theo chuẩn TMĐT quốc tế

## Giai đoạn 1 (P0) — Bảo mật & Toàn vẹn kỹ thuật
- Gỡ bỏ cụm Legacy API (`/users`, `/products`, `/carts`, `/payment`, `/admin`, `/uploads`), chỉ giữ `/auth/*` và `/api/shop/*`.
- Bổ sung Security Headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`) và bỏ rate-limit trên `/health`.
- Xác thực magic bytes ảnh upload (PNG/JPEG/WebP) và chuẩn hóa S3 object key bằng UUID.
- Nâng độ chính xác tiền tệ VND từ `Numeric(10, 2)` lên `Numeric(14, 2)` cho sản phẩm, giỏ hàng và đơn hàng.
- Bổ sung tính năng khóa/mở khóa tài khoản (`is_active`) kèm thu hồi toàn bộ refresh token.
- Sửa lỗi không reset `request_id` ở Checkout khi thay đổi giỏ hàng.

## Giai đoạn 2 (P1) — Chuẩn hóa mua hàng, Thanh toán Sandbox, Chatbot & Backoffice
- Giỏ hàng cho Guest + đồng bộ bảng `carts` trên PostgreSQL + tự động hợp nhất khi đăng nhập và cập nhật giá/tồn kho mới nhất.
- Vòng đời đơn hàng đầy đủ (`pending → confirmed → shipping → fulfilled / cancelled`), phí vận chuyển, mã giảm giá (`vouchers`), và cổng thanh toán online giả lập chuẩn Sandbox (VNPay/QR ký HMAC) song song COD.
- Hồ sơ tài khoản khách hàng: email, đổi mật khẩu và sổ địa chỉ giao hàng (`user_addresses`).
- Mở rộng AI Chatbot cho Guest và Customer, lưu lịch sử hội thoại (`chat_messages`), hỗ trợ ngữ cảnh multi-turn, lọc khoảng giá linh hoạt và nút thêm giỏ ngay trong chat.
- Phân trang, tìm kiếm và lọc trạng thái cho đơn hàng, tồn kho, tài khoản và yêu cầu hỗ trợ.

## Giai đoạn 3 (P2) — Chuẩn TMĐT chuyên nghiệp
- Biến thể sản phẩm (`product_variants` / SKU) và thư viện nhiều ảnh (`product_images`).
- Đánh giá sản phẩm đã mua (`product_reviews`), danh sách yêu thích (`wishlists`) và so sánh thông số kỹ thuật (`/compare`).
- Hỗ trợ khách hàng dạng hội thoại nhiều lượt (`ticket_messages`) kèm trạng thái và liên kết đơn hàng.
- Chỉ mục tìm kiếm `pg_trgm`, Dashboard thống kê vận hành và nhật ký kiểm toán (`audit_logs`).
- Meta tags/JSON-LD SEO, ESLint Strict Feature-Based và GitHub Actions CI.
