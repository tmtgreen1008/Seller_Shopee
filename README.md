# Seller_Shopee — Shopee Launchpad

Hệ thống web hỗ trợ nhà bán hàng mới trên Shopee (đồ án tốt nghiệp).

## Phân hệ
1. Hồ sơ shop & cấu hình phí sàn (Shop & Fee Engine)
2. Chuẩn hóa & tối ưu niêm yết (Guided Listing & SEO)
3. Định giá an toàn & mô phỏng khuyến mãi (Safe Pricing Simulator)
4. Gợi ý combo & phân tích dữ liệu (Smart Bundling, FP-Growth)
5. Hỗ trợ nhà bán FBS: danh mục sản phẩm, so sánh FBS với tự giao, định giá có phí FBS, kế hoạch gửi hàng vào kho

## Công nghệ
- Backend: Python, FastAPI, SQLAlchemy, SQLite (đổi PostgreSQL qua `DATABASE_URL`)
- Frontend: React, Vite, React Router, lucide-react, font Be Vietnam Pro (đóng gói sẵn, chạy offline)

## Chạy backend
```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python seed.py            # tạo Admin + bảng phí mẫu (chạy lại an toàn)
uvicorn app.main:app --reload
```
Tài khoản Admin mặc định xem trong `backend/seed.py` (đổi bằng `ADMIN_EMAIL`/`ADMIN_PASSWORD`). Tỷ lệ phí trong seed chỉ là số liệu mẫu, cần đối chiếu chính sách Shopee.
API docs: http://127.0.0.1:8000/docs

## Bảo mật và triển khai
Khi phát triển, hệ thống chạy được ngay với khóa bí mật và mật khẩu Admin mặc định. Trước khi đưa lên máy chủ thật:

1. Sao chép `backend/.env.example` thành `backend/.env` (file này không đưa lên Git) và đặt:
   - `APP_ENV=production`
   - `SECRET_KEY`: ít nhất 32 ký tự, tạo bằng `python -c "import secrets; print(secrets.token_urlsafe(48))"`
   - `ADMIN_PASSWORD`: ít nhất 12 ký tự, đặt trước khi chạy `python seed.py`
   - `CORS_ORIGINS`: địa chỉ thật của giao diện
2. Khi build frontend, đặt `VITE_API_URL` trỏ về địa chỉ API thật.

Ở `APP_ENV=production`, backend và `seed.py` từ chối chạy nếu còn khóa bí mật mặc định, mật khẩu Admin mặc định hoặc CORS trỏ về localhost; trang `/docs` cũng bị tắt.

Các lớp bảo vệ khác: mật khẩu tối thiểu 8 ký tự (quản trị viên 12), đổi mật khẩu ở mục Tài khoản làm mọi phiên đăng nhập cũ hết hiệu lực, sai mật khẩu 5 lần trong 10 phút thì tạm khóa đăng nhập với email đó. Bộ đếm lần sai lưu trong bộ nhớ nên chỉ phù hợp khi chạy một tiến trình; cần HTTPS do máy chủ hoặc proxy phía trước đảm nhiệm.

## Chạy frontend
```powershell
cd frontend
npm install
npm run dev
```

## Kiểm thử
```powershell
cd backend
pytest
```

## Dữ liệu giả lập để đánh giá thuật toán
```powershell
cd backend
python scripts/gen_orders.py 20000 80 don_hang_gia_lap.csv
```
Sau đó upload file ở tab **Combo** và bấm "Chạy so sánh". Dữ liệu này là giả lập, cần ghi rõ trong báo cáo.

File đơn hàng nhận `.csv` (dấu phẩy hoặc chấm phẩy, UTF-8 hoặc UTF-16) và `.xlsx`, tối đa 10 MB và 200.000 dòng. Kế hoạch gửi kho ưu tiên cột SKU (ví dụ "SKU sản phẩm") để khớp với danh mục Sản phẩm; nếu file không có cột SKU thì khớp theo tên sản phẩm.

## Luồng sử dụng
1. Đăng ký, khảo sát mức độ am hiểu và thiết lập shop (ngành hàng, Freeship/Voucher Xtra).
2. Tổng quan: theo dõi hành trình 4 bước và các mục đã lưu.
3. Niêm yết sản phẩm, Định giá an toàn, Combo từ đơn hàng; kết quả có thể lưu lại và mở lại.
4. Sản phẩm và Gửi kho FBS: khai báo SKU, khối lượng, kích thước, tồn kho FBS; so sánh FBS với tự giao; lập kế hoạch gửi kho từ file đơn hàng có cột ngày đặt hàng.
5. Tài khoản Admin (tạo bởi `seed.py`) có thêm mục Quản trị gồm 6 tab: Tổng quan (số liệu hệ thống), Bảng phí sàn (đánh dấu dòng đang áp dụng / sắp áp dụng / lịch sử), Phí FBS, Từ khóa vi phạm (tìm, sửa, nhập hàng loạt), Người dùng (khóa / mở khóa, cấp quyền quản trị) và Nhật ký (ghi lại mọi thay đổi của quản trị viên).

Lưu ý: dự án chưa dùng migration. Khi cập nhật mã có thay đổi bảng dữ liệu, hãy xóa `backend/launchpad.db` rồi chạy lại `python seed.py`.

Biểu phí FBS trong `seed.py` là số liệu mẫu, cần đối chiếu biểu phí FBS hiện hành.
