# Seller_Shopee — Shopee Launchpad

Hệ thống web hỗ trợ nhà bán hàng mới trên Shopee (đồ án tốt nghiệp).

## Phân hệ
1. Hồ sơ shop & cấu hình phí sàn (Shop & Fee Engine)
2. Chuẩn hóa & tối ưu niêm yết (Guided Listing & SEO)
3. Định giá an toàn & mô phỏng khuyến mãi (Safe Pricing Simulator)
4. Gợi ý combo & phân tích dữ liệu (Smart Bundling, FP-Growth)

## Công nghệ
- Backend: Python, FastAPI, SQLAlchemy, SQLite (đổi PostgreSQL qua `DATABASE_URL`)
- Frontend: React, Vite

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
