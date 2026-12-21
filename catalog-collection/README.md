# Danh mục điện tử

Snapshot hiện tại có 370 sản phẩm từ CellphoneS, Hoàng Hà Mobile, MemoryZone, Phong Vũ, GEARVN và Thế Giới Di Động. Giá nguồn dùng VND.

- `products.json` và `images/` là đầu vào của lệnh nhập danh mục.
- `products.csv`, `index.html` và `verified-summary.json` dùng để duyệt và kiểm tra dữ liệu.
- `collect_vn.py` là công cụ thu thập riêng. Nó có thể dùng `backend/data/tgdd-products.json` để bổ sung bản ghi Thế Giới Di Động.

Để kiểm tra lại snapshot và ảnh, chạy từ thư mục gốc với Python đã cài Pillow:

```powershell
python -B catalog-collection/verify.py
```

Lệnh khởi động web và lệnh nhập danh mục riêng nằm trong [README dự án](../README.md).
