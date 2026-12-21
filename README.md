# TechNova

TechNova là cửa hàng điện tử chạy local bằng React, TypeScript, FastAPI, PostgreSQL và lưu trữ ảnh tương thích S3.

## Khởi động

Trên Windows, nhấp đúp `run.bat`. Script khởi động Docker Compose, áp dụng migration rồi mở [cửa hàng](http://localhost:5173/). Danh mục và ảnh được đọc từ PostgreSQL và kho ảnh local. Xem [OpenAPI](http://localhost:8000/docs) để thử API.

Với cơ sở dữ liệu mới, chạy lệnh sau từ thư mục gốc trong PowerShell để nạp danh mục trong `catalog-collection/products.json` sau khi các dịch vụ đã khởi động.

```powershell
docker compose run --rm --no-deps -v "$($PWD.Path)/catalog-collection:/catalog-collection:ro" backend /app/.venv/bin/python import_collection.py /catalog-collection/products.json --bootstrap
```

Bộ dữ liệu khởi tạo hiện dùng giá VND. Ảnh được đưa vào kho ảnh local khi nhập danh mục. Admin có thể chỉnh giá bán và tồn kho trong trang quản trị.

Thông tin về bộ dữ liệu, công cụ thu thập hiện tại và cách kiểm tra ảnh có trong [catalog-collection/README.md](catalog-collection/README.md).

Tạo quản trị viên đầu tiên từ terminal tin cậy. Lệnh yêu cầu nhập mật khẩu tương tác.

```powershell
docker exec -it backend /app/.venv/bin/python -m app.features.accounts.provision ten_quan_tri --role admin
```

## Kiến trúc

- **Modular Monolith**. FastAPI chạy trong một backend và dùng chung PostgreSQL. Frontend React tổ chức theo feature tại `frontend/src/features`. Backend chia feature tại `backend/app/features`, với lớp routes, xử lý nghiệp vụ và truy cập dữ liệu ở nơi mỗi lớp cần thiết.
- **REST và SSE**. API cửa hàng nằm dưới `/api/shop`. Endpoint `POST /api/shop/assistant/stream` phát sự kiện `text`, `products` và `done`.
- **RBAC và quyền sở hữu**. Guest xem và tìm kiếm sản phẩm mà không có bản ghi tài khoản. Customer đặt và xem đơn của mình, gửi yêu cầu hỗ trợ và dùng chatbot. Staff xử lý đơn và trả lời yêu cầu. Admin quản lý thêm sản phẩm, tồn kho, vai trò và chế độ trả lời của chatbot.
- **Dữ liệu quan hệ và tìm kiếm vector**. PostgreSQL lưu danh mục, tài khoản, đơn hàng và yêu cầu hỗ trợ. Chatbot biểu diễn truy vấn và văn bản sản phẩm bằng vector tần suất từ thưa rồi xếp hạng theo cosine similarity. Bản hiện tại so khớp chính xác trong tiến trình backend.
- **Thanh toán**. Cửa hàng điện tử nhận đơn COD bằng VND. Giá và tồn kho được xác nhận tại thời điểm đặt đơn. Hủy đơn đang chờ xử lý sẽ hoàn tồn.

## Trợ lý mua sắm

Chế độ mặc định dùng sản phẩm đang bán, còn tồn kho để trả danh sách gợi ý. Nếu đã có mô hình Ollama, đặt `SHOP_OLLAMA_URL` và `SHOP_OLLAMA_MODEL` trong `backend/.env`, chạy lại `run.bat`, rồi bật mô hình tại **Quản lý → Cấu hình trợ lý**. Mô hình nhận câu hỏi và dữ liệu của các sản phẩm được truy xuất để tạo câu trả lời. Xem [Ollama Chat API](https://docs.ollama.com/api/chat).

## Kiểm thử

Chạy unit test và AI evaluation. Khi chạy integration, đặt `SHOP_INTEGRATION_TEST=1` và trỏ `POSTGRES_DB` tới cơ sở dữ liệu PostgreSQL riêng đã chạy migration. Test dùng transaction rollback để cô lập dữ liệu.

```powershell
docker exec backend /app/.venv/bin/python -m unittest discover -s tests -v
docker exec frontend npm run build
```

E2E cần Chrome, Node.js có WebSocket tích hợp và một tài khoản khách hàng local. Đặt `SHOP_TEST_USER` và `SHOP_TEST_PASSWORD` trong terminal rồi chạy lệnh sau. Luồng E2E tạo và hủy một đơn thử nghiệm, sau đó xác nhận chatbot hiển thị gợi ý.

```powershell
node frontend/e2e/shop.mjs
```
