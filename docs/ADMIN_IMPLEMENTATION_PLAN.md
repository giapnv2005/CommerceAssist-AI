# Kế hoạch triển khai Phân hệ Quản lý (Backoffice & Admin) — CommerceAssist AI

> Tài liệu này định nghĩa kiến trúc, ma trận phân quyền RBAC và lộ trình triển khai hoàn thiện phân hệ **Nhân viên (Staff)** và **Quản lý (Admin)** theo mô hình **Modular Monolith** (Frontend Strict Feature-Based, Backend Feature-Based + Layered).

---

## 1. Ma trận phân quyền RBAC

| Nhóm chức năng | Khách hàng (`customer`) | Nhân viên (`staff`) | Quản lý (`admin`) |
| :--- | :---: | :---: | :---: |
| Mua sắm, giỏ hàng, đặt hàng, theo dõi đơn cá nhân, đánh giá, hồ sơ | ✅ | ❌ | ❌ |
| **Vận hành đơn hàng**: xem, xác nhận, cập nhật trạng thái & mã vận đơn | ❌ | ✅ | ✅ |
| **Quản lý tồn kho**: xem tồn kho, điều chỉnh số lượng `stock` (sản phẩm & biến thể) | ❌ | ✅ | ✅ |
| **Trả lời đánh giá**: xem danh sách đánh giá khách hàng & gửi phản hồi chính thức | ❌ | ✅ | ✅ |
| **Ticket hỗ trợ**: xem, phản hồi & cập nhật trạng thái yêu cầu hỗ trợ | ❌ | ✅ | ✅ |
| **Quản lý sản phẩm & giá**: tạo/sửa/ẩn sản phẩm, cập nhật giá bán, biến thể, ảnh | ❌ | ❌ | ✅ |
| **Quản lý danh mục**: CRUD danh mục sản phẩm động | ❌ | ❌ | ✅ |
| **Quản lý khuyến mãi (Voucher)**: tạo/sửa/bật-tắt mã giảm giá | ❌ | ❌ | ✅ |
| **Quản lý tài khoản & nhân viên**: tạo nhân viên, đổi role, khóa/mở khóa, xem KH | ❌ | ❌ | ✅ |
| **Báo cáo doanh thu & Audit Logs**: biểu đồ doanh thu theo ngày/tháng, nhật ký kiểm toán | ❌ | ❌ *(chỉ xem tổng quan đơn & tồn kho)* | ✅ |

---

## 2. Hiện trạng & Khoảng trống cần bổ sung

### Đã có sẵn trong codebase
- **Backend RBAC**: `require_customer`, `require_staff`, `require_admin` tại `backend/app/features/accounts/access.py` & `routers/auth.py`.
- **API đã có**: xử lý đơn hàng (`/operations/orders`), ticket hỗ trợ (`/operations/support`), tồn kho/sản phẩm (`/manage/inventory` — hiện đang gộp chung quyền `admin`), tài khoản (`/manage/accounts`), dashboard cơ bản (`/operations/dashboard`), audit logs (`/operations/audit-logs`).

### Còn thiếu so với yêu cầu phân quyền
1. **Admin Layout riêng**: Hiện các trang quản lý đang dùng chung Header/Footer của cửa hàng, chưa có Sidebar riêng phân nhóm theo vai trò.
2. **Tách quyền Tồn kho (Staff) vs Sản phẩm & Giá (Admin)**:
   - Hiện endpoint cập nhật sản phẩm/tồn kho đang yêu cầu `require_admin`, nên `staff` chưa điều chỉnh tồn kho được.
   - Cần tách riêng API `PATCH /api/shop/operations/inventory/{product_id}/stock` cho `require_staff` (chỉ cho phép sửa `stock` của sản phẩm/biến thể, ghi `audit_log`), còn sửa thông tin/giá/tạo mới giữ ở `require_admin`.
3. **Trả lời đánh giá sản phẩm (Staff & Admin)**:
   - Chưa có cột phản hồi trên bảng `product_reviews` (`reply_content`, `replied_by`, `replied_at`).
   - Chưa có API và màn hình `/operations/reviews` để nhân viên lọc đánh giá chưa trả lời và phản hồi.
4. **Quản lý Danh mục động (Admin)**:
   - Hiện danh mục đang hardcode ở Frontend (`categories.ts`), chưa có bảng `categories` & CRUD API.
5. **Quản lý Khuyến mãi / Voucher (Admin)**:
   - Bảng `vouchers` đã có ở Backend nhưng chưa có API CRUD & giao diện quản lý cho Admin.
6. **Báo cáo doanh thu (Admin)**:
   - Dashboard hiện trả chung cho `require_staff` cả doanh thu; cần ẩn số liệu doanh thu với `staff` và bổ sung báo cáo doanh thu theo khoảng thời gian (7 ngày / 30 ngày / tùy chọn) cho `admin`.

---

## 3. Lộ trình triển khai (4 Giai đoạn)

### Giai đoạn 1 — Khung giao diện Admin Layout & Phân quyền Dashboard
- **Frontend**:
  - Tạo `AdminLayout` trong `frontend/src/features/backoffice/AdminLayout.tsx` gồm Sidebar trái + Topbar (tên người dùng, vai trò, nút về cửa hàng/đăng xuất).
  - Menu Sidebar tự động lọc theo role:
    - **Nhóm Vận hành (`staff` + `admin`)**: Tổng quan, Đơn hàng (`/operations/orders`), Tồn kho (`/operations/inventory`), Đánh giá (`/operations/reviews`), Ticket hỗ trợ (`/operations/support`).
    - **Nhóm Quản trị (`admin`)**: Sản phẩm & Giá (`/manage/products`), Danh mục (`/manage/categories`), Khuyến mãi (`/manage/vouchers`), Tài khoản & Nhân viên (`/manage/accounts`), Báo cáo doanh thu (`/manage/reports`).
- **Backend**:
  - Cập nhật `GET /api/shop/operations/dashboard`: trả số liệu đơn hàng & cảnh báo tồn kho cho `staff`; tách riêng `GET /api/shop/manage/revenue-report` (`require_admin`) có lọc `from_date`, `to_date`, nhóm theo ngày/tháng.

### Giai đoạn 2 — Hoàn thiện nghiệp vụ Nhân viên (`staff` + `admin`)
- **Tồn kho (`/operations/inventory`)**:
  - Backend: thêm `PATCH /api/shop/operations/inventory/{product_id}/stock` (`require_staff`) cho phép cập nhật tồn kho sản phẩm & biến thể, ghi `audit_logs`.
  - Frontend: màn hình quản lý tồn kho có tìm kiếm, lọc sắp hết hàng (≤ 5), cập nhật nhanh số lượng.
- **Trả lời đánh giá (`/operations/reviews`)**:
  - Database: tạo Alembic migration thêm `reply_content`, `replied_by`, `replied_at` vào `product_reviews`.
  - Backend:
    - `GET /api/shop/operations/reviews` (`require_staff`): lọc theo trạng thái (`unreplied` / `replied`), số sao, sản phẩm.
    - `POST /api/shop/operations/reviews/{review_id}/reply` (`require_staff`): lưu phản hồi và ghi `audit_logs`.
    - Cập nhật `GET /api/shop/catalog/{product_id}/reviews` để hiển thị phản hồi của cửa hàng ngay trên trang Chi tiết sản phẩm.
  - Frontend: màn hình quản lý & trả lời đánh giá + hiển thị khung "Phản hồi từ TechNova" trên `ProductDetailPage`.
- **Đơn hàng & Ticket hỗ trợ**:
  - Đưa `/operations/orders` và `/operations/support` vào trong `AdminLayout`, giữ nguyên và tinh chỉnh UX lọc/tìm kiếm.

### Giai đoạn 3 — Hoàn thiện nghiệp vụ Quản lý (`admin`)
- **Quản lý Sản phẩm & Giá (`/manage/products`)**:
  - Tách rõ màn hình tạo/sửa sản phẩm, cập nhật giá bán (`sale_price`), bật/tắt kinh doanh (`is_active`), quản lý biến thể SKU và thư viện ảnh (`require_admin`).
- **Quản lý Danh mục (`/manage/categories`)**:
  - Database: Alembic migration tạo bảng `categories` (`id`, `name`, `slug`, `description`, `is_active`, `sort_order`) và seed từ danh mục hiện tại.
  - Backend + Frontend: CRUD danh mục cho `admin`; storefront đọc danh mục từ API.
- **Quản lý Khuyến mãi / Voucher (`/manage/vouchers`)**:
  - Backend: CRUD `/api/shop/manage/vouchers` (`require_admin`) — mã, loại giảm (% / cố định), giá trị đơn tối thiểu, giới hạn lượt dùng, ngày hết hạn, trạng thái bật/tắt.
  - Frontend: bảng quản lý + form tạo/sửa voucher.
- **Quản lý Tài khoản & Nhân viên (`/manage/accounts`)**:
  - Nâng cấp màn hình hiện có: tách tab **Nhân viên & Quản lý** vs **Khách hàng**, hỗ trợ tạo nhanh tài khoản nhân viên, đổi role, khóa/mở khóa.
- **Báo cáo doanh thu (`/manage/reports`)**:
  - Hiển thị doanh thu hoàn tất, doanh thu đang xử lý, số đơn theo khoảng thời gian, top sản phẩm bán chạy, và bảng Nhật ký kiểm toán (`audit_logs`).

### Giai đoạn 4 — Kiểm thử phân quyền (Shift-Left Verification)
- Viết bộ test RBAC bằng `pytest` xác minh:
  - `customer` gọi bất kỳ API `/operations/*` hoặc `/manage/*` → `403 Forbidden`.
  - `staff` gọi API đơn hàng, tồn kho, trả lời đánh giá, ticket → `200/201`; gọi API sửa giá, tạo sản phẩm, voucher, tài khoản, báo cáo doanh thu → `403 Forbidden`.
  - `admin` truy cập đầy đủ tất cả API quản trị → `200/201`.
- Kiểm tra `npm run build` (`tsc -b && vite build`) không lỗi.

---

## 4. Điểm cần xác nhận trước khi triển khai
1. **Báo cáo doanh thu**: Nhân viên (`staff`) có được xem tổng doanh thu trên Dashboard không, hay ẩn hoàn toàn số liệu tiền/doanh thu với `staff` và chỉ cho `admin` xem?
2. **Tạo tài khoản nhân viên**: Admin tạo tài khoản nhân viên trực tiếp bằng username + mật khẩu tạm (sau đó nhân viên tự đổi mật khẩu), hay cần quy trình khác?
3. **Thứ tự thực hiện**: Bạn muốn triển khai tuần tự từ Giai đoạn 1 → 4 luôn không?
