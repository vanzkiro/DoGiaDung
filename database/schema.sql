
PRAGMA foreign_keys = ON;

-- Bảng người dùng (Tài khoản)
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    username    TEXT    NOT NULL UNIQUE,
    password    TEXT    NOT NULL,          -- SHA-256 hash
    full_name   TEXT    NOT NULL,
    role        TEXT    NOT NULL DEFAULT 'staff', -- 'admin' | 'staff'
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

-- Bảng sản phẩm
CREATE TABLE IF NOT EXISTS products (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    code            TEXT    NOT NULL UNIQUE,
    name            TEXT    NOT NULL,
    category        TEXT,
    unit            TEXT    NOT NULL DEFAULT 'Cái',
    price_import    REAL    NOT NULL DEFAULT 0,   -- Giá nhập (chỉ Admin thấy)
    price_sell      REAL    NOT NULL DEFAULT 0,   -- Giá bán
    stock_qty       INTEGER NOT NULL DEFAULT 0,   -- Tồn kho hiện tại
    description     TEXT,
    warranty_months INTEGER NOT NULL DEFAULT 12,
    is_active       INTEGER NOT NULL DEFAULT 1,   -- Soft delete: 0 = ẩn
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

-- Bảng khách hàng
CREATE TABLE IF NOT EXISTS customers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    phone       TEXT    NOT NULL UNIQUE,           -- Khóa định danh duy nhất
    full_name   TEXT    NOT NULL,
    address     TEXT,
    email       TEXT,
    note        TEXT,
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

-- Bảng nhà cung cấp
CREATE TABLE IF NOT EXISTS suppliers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT    NOT NULL UNIQUE,
    name        TEXT    NOT NULL,
    phone       TEXT,
    address     TEXT,
    email       TEXT,
    note        TEXT,
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

-- Bảng đơn hàng (bán hàng)
CREATE TABLE IF NOT EXISTS orders (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    order_code      TEXT    NOT NULL UNIQUE,
    customer_id     INTEGER REFERENCES customers(id),
    user_id         INTEGER REFERENCES users(id),
    total_amount    REAL    NOT NULL DEFAULT 0,
    discount        REAL    NOT NULL DEFAULT 0,
    final_amount    REAL    NOT NULL DEFAULT 0,
    paid_amount     REAL    NOT NULL DEFAULT 0,
    status          TEXT    NOT NULL DEFAULT 'Pending',  -- Pending | Confirmed | Completed | Cancelled
    note            TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

-- Bảng chi tiết đơn hàng
CREATE TABLE IF NOT EXISTS order_items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id    INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id  INTEGER NOT NULL REFERENCES products(id),
    quantity    INTEGER NOT NULL DEFAULT 1,
    price_sell  REAL    NOT NULL,       -- Giá bán tại thời điểm bán
    price_import REAL   NOT NULL DEFAULT 0,  -- Giá nhập tại thời điểm bán
    subtotal    REAL    NOT NULL
);

-- Bảng phiếu nhập kho (từ nhà cung cấp)
CREATE TABLE IF NOT EXISTS import_receipts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    receipt_code    TEXT    NOT NULL UNIQUE,
    supplier_id     INTEGER REFERENCES suppliers(id),
    user_id         INTEGER REFERENCES users(id),
    total_amount    REAL    NOT NULL DEFAULT 0,
    note            TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

-- Bảng chi tiết phiếu nhập
CREATE TABLE IF NOT EXISTS import_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    receipt_id      INTEGER NOT NULL REFERENCES import_receipts(id) ON DELETE CASCADE,
    product_id      INTEGER NOT NULL REFERENCES products(id),
    quantity        INTEGER NOT NULL DEFAULT 1,
    price_import    REAL    NOT NULL,
    subtotal        REAL    NOT NULL
);

-- Bảng hóa đơn
CREATE TABLE IF NOT EXISTS invoices (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_code    TEXT    NOT NULL UNIQUE,
    order_id        INTEGER NOT NULL REFERENCES orders(id),
    customer_id     INTEGER REFERENCES customers(id),
    user_id         INTEGER REFERENCES users(id),
    total_amount    REAL    NOT NULL DEFAULT 0,
    discount        REAL    NOT NULL DEFAULT 0,
    discount_pct    REAL    NOT NULL DEFAULT 0,    -- ← % giảm giá để in hóa đơn
    final_amount    REAL    NOT NULL DEFAULT 0,
    paid_amount     REAL    NOT NULL DEFAULT 0,
    payment_method  TEXT    NOT NULL DEFAULT 'Tiền mặt',
    note            TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

-- Bảng lịch sử kho (Stock Log)
CREATE TABLE IF NOT EXISTS stock_logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id  INTEGER NOT NULL REFERENCES products(id),
    change_type TEXT    NOT NULL,   -- 'import' | 'export' | 'adjust'
    qty_change  INTEGER NOT NULL,   -- Dương: tăng, Âm: giảm
    qty_before  INTEGER NOT NULL,
    qty_after   INTEGER NOT NULL,
    ref_id      INTEGER,            -- ID phiếu nhập hoặc đơn hàng
    ref_type    TEXT,               -- 'import_receipt' | 'order'
    note        TEXT,
    user_id     INTEGER REFERENCES users(id),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ============================================================
-- DỮ LIỆU MẪU KHỞI TẠO
-- Tài khoản admin mặc định (mật khẩu: admin123)
INSERT OR IGNORE INTO users (username, password, full_name, role)
VALUES ('admin', '240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9', 'Quản trị viên', 'admin');

-- Tài khoản nhân viên mẫu (mật khẩu: staff123)
INSERT OR IGNORE INTO users (username, password, full_name, role)
VALUES ('nhanvien1', '10176e7b7b24d317acfcf8d2064cfd2f24e154f7b5a96603077d5ef813d6a6b6', 'Nguyễn Văn An', 'staff');

-- Danh mục sản phẩm mẫu
INSERT OR IGNORE INTO products (code, name, category, unit, price_import, price_sell, stock_qty, warranty_months)
VALUES
    ('SP001', 'Nồi Cơm Điện Toshiba 1.8L', 'Nhà bếp', 'Cái', 850000, 1200000, 25, 12),
    ('SP002', 'Máy Xay Sinh Tố Philips HR2056', 'Nhà bếp', 'Cái', 650000, 950000, 18, 24),
    ('SP003', 'Quạt Điện Panasonic F-409KH', 'Điện gia dụng', 'Cái', 480000, 720000, 30, 12),
    ('SP004', 'Bàn Là Hơi Nước Philips GC1905', 'Điện gia dụng', 'Cái', 380000, 580000, 15, 12),
    ('SP005', 'Ấm Đun Siêu Tốc Supor SWF17E01', 'Nhà bếp', 'Cái', 220000, 380000, 8, 12),
    ('SP006', 'Máy Lọc Không Khí Sharp FP-J30E', 'Điện gia dụng', 'Cái', 2800000, 3900000, 5, 24),
    ('SP007', 'Lò Vi Sóng Electrolux EMM2308X', 'Nhà bếp', 'Cái', 1200000, 1750000, 12, 12),
    ('SP008', 'Máy Hút Bụi Hitachi CV-BG16', 'Vệ sinh', 'Cái', 1500000, 2200000, 7, 12);

-- Nhà cung cấp mẫu
INSERT OR IGNORE INTO suppliers (code, name, phone, address)
VALUES
    ('NCC001', 'Công Ty TNHH Điện Tử Minh Long', '0901234567', '123 Nguyễn Văn Cừ, Q.5, TP.HCM'),
    ('NCC002', 'Đại Lý Thiết Bị Gia Dụng Phúc An', '0912345678', '45 Lê Lợi, Q.1, TP.HCM'),
    ('NCC003', 'Công Ty CP Thương Mại Hoàng Gia', '0923456789', '78 Trần Hưng Đạo, Q.1, TP.HCM');

-- Khách hàng mẫu
INSERT OR IGNORE INTO customers (phone, full_name, address)
VALUES
    ('0901111222', 'Trần Thị Bích', '10 Hoàng Hoa Thám, Q. Bình Thạnh, TP.HCM'),
    ('0902222333', 'Lê Văn Dũng', '25 Cách Mạng Tháng 8, Q.10, TP.HCM'),
    ('0903333444', 'Phạm Thị Lan', '5 Nguyễn Đình Chiểu, Q.3, TP.HCM');

-- Thêm 50 sản phẩm đồ gia dụng mới
INSERT OR IGNORE INTO products (code, name, category, unit, price_import, price_sell, stock_qty, warranty_months)
VALUES
    ('SP009', 'Tủ Lạnh Toshiba 180L Inverter', 'Tủ lạnh', 'Cái', 3850000, 5290000, 12, 24),
    ('SP010', 'Máy Giặt Toshiba 8.5kg Inverter', 'Máy giặt', 'Cái', 4250000, 5890000, 9, 24),
    ('SP011', 'Điều Hòa Daikin 1.5HP Inverter', 'Điều hòa', 'Cái', 7850000, 10500000, 6, 36),
    ('SP012', 'Máy Xay Sinh Tố Sunhouse SHD5320', 'Nhà bếp', 'Cái', 320000, 499000, 35, 12),
    ('SP013', 'Nồi Chiên Không Dầu Philips HD9200', 'Nhà bếp', 'Cái', 1250000, 1790000, 22, 24),
    ('SP014', 'Bếp Điện Từ Đơn Sunhouse SHD6801', 'Nhà bếp', 'Cái', 280000, 450000, 28, 12),
    ('SP015', 'Quạt Tháp Không Cánh Xiaomi', 'Quạt', 'Cái', 890000, 1290000, 15, 12),
    ('SP016', 'Máy Lọc Nước RO Karofi', 'Máy lọc nước', 'Cái', 1850000, 2590000, 11, 24),
    ('SP017', 'Máy Hút Bụi Cầm Tay Xiaomi G9', 'Vệ sinh', 'Cái', 950000, 1390000, 18, 12),
    ('SP018', 'Bàn Ủi Hơi Nước Tefal Access', 'Điện gia dụng', 'Cái', 420000, 690000, 25, 12),
    ('SP019', 'Máy Ép Chậm Hurom H100', 'Nhà bếp', 'Cái', 2450000, 3290000, 7, 24),
    ('SP020', 'Nồi Cơm Điện Cao Tần Cuckoo 1.8L', 'Nhà bếp', 'Cái', 1650000, 2290000, 14, 24),
    ('SP021', 'Quạt Phun Sương Midea', 'Quạt', 'Cái', 650000, 890000, 20, 12),
    ('SP022', 'Máy Sấy Tóc Dyson Supersonic', 'Chăm sóc cá nhân', 'Cái', 8950000, 11900000, 5, 24),
    ('SP023', 'Bếp Gas Rinnai RV-2B', 'Nhà bếp', 'Cái', 780000, 1150000, 16, 24),
    ('SP024', 'Tủ Đá Mini 50L Haier', 'Tủ lạnh', 'Cái', 1850000, 2490000, 13, 12),
    ('SP025', 'Máy Giặt Sấy LG Inverter 9kg', 'Máy giặt', 'Cái', 8950000, 12490000, 8, 36),
    ('SP026', 'Máy Lọc Không Khí Coway AP-1009', 'Điện gia dụng', 'Cái', 2450000, 3290000, 10, 24),
    ('SP027', 'Nồi Nướng Điện Lock&Lock', 'Nhà bếp', 'Cái', 680000, 990000, 30, 12),
    ('SP028', 'Ấm Siêu Tốc Lock&Lock 1.8L', 'Nhà bếp', 'Cái', 180000, 299000, 45, 12),
    ('SP029', 'Quạt Trần Đèn 5 Cánh Panasonic', 'Quạt', 'Cái', 1250000, 1750000, 12, 24),
    ('SP030', 'Máy Ép Cam Philips HR1832', 'Nhà bếp', 'Cái', 850000, 1290000, 19, 12),
    ('SP031', 'Bếp Từ Đôi Electrolux', 'Nhà bếp', 'Cái', 2450000, 3290000, 9, 24),
    ('SP032', 'Máy Hút Mùi Bosch DWK065G', 'Nhà bếp', 'Cái', 3850000, 5290000, 6, 36),
    ('SP033', 'Tivi Samsung 43 Inch Smart 4K', 'Giải trí', 'Cái', 6850000, 8990000, 8, 24),
    ('SP034', 'Loa Bluetooth JBL Charge 5', 'Giải trí', 'Cái', 1850000, 2590000, 22, 12),
    ('SP035', 'Máy Cạo Râu Philips Series 3000', 'Chăm sóc cá nhân', 'Cái', 650000, 890000, 25, 12),
    ('SP036', 'Máy Làm Sữa Hạt Multix', 'Nhà bếp', 'Cái', 1250000, 1790000, 14, 12),
    ('SP037', 'Tủ Lạnh Side By Side Hitachi', 'Tủ lạnh', 'Cái', 12400000, 15900000, 4, 36),
    ('SP038', 'Máy Giặt Electrolux 8kg Inverter', 'Máy giặt', 'Cái', 6850000, 8990000, 7, 24),
    ('SP039', 'Điều Hòa Panasonic 1HP Inverter', 'Điều hòa', 'Cái', 6850000, 8990000, 11, 36),
    ('SP040', 'Máy Xay Sinh Tố Công Suất Lớn', 'Nhà bếp', 'Cái', 450000, 690000, 32, 12),
    ('SP041', 'Nồi Chiên Không Dầu Lock&Lock', 'Nhà bếp', 'Cái', 890000, 1290000, 26, 24),
    ('SP042', 'Quạt Lửng Mitsubishi', 'Quạt', 'Cái', 950000, 1350000, 15, 24),
    ('SP043', 'Máy Sấy Quần Áo Electrolux', 'Điện gia dụng', 'Cái', 4250000, 5790000, 6, 24),
    ('SP044', 'Bếp Gas Ngầm Rinnai', 'Nhà bếp', 'Cái', 1850000, 2490000, 10, 24),
    ('SP045', 'Máy Lọc Nước Kangaroo', 'Máy lọc nước', 'Cái', 1450000, 1990000, 17, 12),
    ('SP046', 'Máy Hút Bụi Công Nghiệp Karcher', 'Vệ sinh', 'Cái', 3250000, 4490000, 8, 12),
    ('SP047', 'Đèn Ngủ Cảm Ứng Xiaomi', 'Đèn', 'Cái', 180000, 290000, 40, 12),
    ('SP048', 'Máy Cạo Lông Nách Philips', 'Chăm sóc cá nhân', 'Cái', 420000, 650000, 28, 12),
    ('SP049', 'Nồi Đa Năng 5L Sunhouse', 'Nhà bếp', 'Cái', 680000, 990000, 21, 12),
    ('SP050', 'Tivi LG 50 Inch UHD Smart', 'Giải trí', 'Cái', 8950000, 11990000, 5, 24),
    ('SP051', 'Máy Massage Cổ Vai Gáy', 'Chăm sóc cá nhân', 'Cái', 650000, 990000, 23, 12),
    ('SP052', 'Quạt Để Bàn Senko', 'Quạt', 'Cái', 280000, 450000, 35, 12),
    ('SP053', 'Máy Lọc Không Khí Dyson TP07', 'Điện gia dụng', 'Cái', 8950000, 11900000, 4, 24),
    ('SP054', 'Bếp Từ Sunhouse', 'Nhà bếp', 'Cái', 890000, 1290000, 18, 12),
    ('SP055', 'Tủ Đựng Quần Áo Thông Minh', 'Nội thất', 'Cái', 2450000, 3290000, 7, 12),
    ('SP056', 'Máy Đánh Trứng Đa Năng', 'Nhà bếp', 'Cái', 180000, 320000, 38, 12),
    ('SP057', 'Điều Khiển Từ Xa Universal', 'Phụ kiện', 'Cái', 85000, 150000, 50, 6),
    ('SP058', 'Pin Sạc Dự Phòng Anker 20000mAh', 'Phụ kiện', 'Cái', 420000, 650000, 30, 12);
-- Thêm 42 sản phẩm đồ gia dụng mới (SP059 - SP100)
INSERT OR IGNORE INTO products (code, name, category, unit, price_import, price_sell, stock_qty, warranty_months)
VALUES
    ('SP059', 'Tivi Sony 55 Inch 4K Smart Google', 'Giải trí', 'Cái', 12400000, 15990000, 6, 36),
    ('SP060', 'Máy Giặt LG Inverter 10kg', 'Máy giặt', 'Cái', 7850000, 10590000, 8, 24),
    ('SP061', 'Điều Hòa Mitsubishi 2HP Inverter', 'Điều hòa', 'Cái', 12400000, 15900000, 5, 36),
    ('SP062', 'Nồi Chiên Không Dầu Tefal Easy Fry', 'Nhà bếp', 'Cái', 1450000, 1990000, 24, 24),
    ('SP063', 'Máy Xay Đa Năng Braun', 'Nhà bếp', 'Cái', 750000, 1150000, 19, 12),
    ('SP064', 'Quạt Đứng Mitsubishi', 'Quạt', 'Cái', 1250000, 1690000, 12, 24),
    ('SP065', 'Máy Lọc Nước AO Smith', 'Máy lọc nước', 'Cái', 3250000, 4290000, 9, 24),
    ('SP066', 'Máy Hút Bụi Robot Xiaomi Roborock S8', 'Vệ sinh', 'Cái', 8950000, 11990000, 7, 24),
    ('SP067', 'Bếp Từ Bosch', 'Nhà bếp', 'Cái', 3850000, 5290000, 8, 36),
    ('SP068', 'Máy Ép Chậm Omega', 'Nhà bếp', 'Cái', 3250000, 4290000, 6, 24),
    ('SP069', 'Tủ Lạnh Electrolux 320L Inverter', 'Tủ lạnh', 'Cái', 8950000, 11990000, 7, 36),
    ('SP070', 'Máy Sấy Tóc Panasonic Nanoe', 'Chăm sóc cá nhân', 'Cái', 650000, 990000, 28, 12),
    ('SP071', 'Loa Karaoke JBL PartyBox 310', 'Giải trí', 'Cái', 7850000, 10590000, 5, 12),
    ('SP072', 'Máy Cạo Râu Philips S7880', 'Chăm sóc cá nhân', 'Cái', 2450000, 3290000, 15, 24),
    ('SP073', 'Nồi Cơm Điện Tử Zojirushi 1.8L', 'Nhà bếp', 'Cái', 3250000, 4290000, 8, 24),
    ('SP074', 'Máy Lọc Không Khí Blueair', 'Điện gia dụng', 'Cái', 4250000, 5790000, 9, 24),
    ('SP075', 'Bếp Gas Sunhouse', 'Nhà bếp', 'Cái', 450000, 690000, 22, 12),
    ('SP076', 'Máy Đánh Trứng Philips', 'Nhà bếp', 'Cái', 420000, 650000, 35, 12),
    ('SP077', 'Tivi TCL 50 Inch 4K Google TV', 'Giải trí', 'Cái', 6850000, 8990000, 11, 24),
    ('SP078', 'Máy Giặt Mini 3kg', 'Máy giặt', 'Cái', 1850000, 2490000, 14, 12),
    ('SP079', 'Quạt Trần Panasonic 5 Cánh', 'Quạt', 'Cái', 1450000, 1990000, 13, 24),
    ('SP080', 'Máy Hút Mùi Sunhouse', 'Nhà bếp', 'Cái', 1250000, 1790000, 16, 12),
    ('SP081', 'Ấm Siêu Tốc Philips', 'Nhà bếp', 'Cái', 320000, 490000, 38, 12),
    ('SP082', 'Máy Massage Chân Xiaomi', 'Chăm sóc cá nhân', 'Cái', 1250000, 1790000, 18, 12),
    ('SP083', 'Tủ Lạnh Mini 90L', 'Tủ lạnh', 'Cái', 1250000, 1790000, 20, 12),
    ('SP084', 'Máy Xay Sinh Tố Tefal', 'Nhà bếp', 'Cái', 680000, 990000, 25, 12),
    ('SP085', 'Điều Hòa 1.5HP Daikin', 'Điều hòa', 'Cái', 8950000, 11990000, 6, 36),
    ('SP086', 'Máy Hút Bụi Cầm Tay Dyson V8', 'Vệ sinh', 'Cái', 6850000, 8990000, 5, 24),
    ('SP087', 'Nồi Đa Năng Điện 6L', 'Nhà bếp', 'Cái', 890000, 1290000, 21, 12),
    ('SP088', 'Bàn Ủi Hơi Nước Bosch', 'Điện gia dụng', 'Cái', 1250000, 1690000, 17, 24),
    ('SP089', 'Loa Bluetooth Marshall', 'Giải trí', 'Cái', 2450000, 3290000, 12, 12),
    ('SP090', 'Máy Làm Kem Tự Động', 'Nhà bếp', 'Cái', 1850000, 2590000, 10, 12),
    ('SP091', 'Quạt Phun Sương Daikin', 'Quạt', 'Cái', 1250000, 1790000, 14, 12),
    ('SP092', 'Máy Cắt Tóc Wahl', 'Chăm sóc cá nhân', 'Cái', 650000, 990000, 26, 12),
    ('SP093', 'Tivi Samsung 55 Inch Crystal UHD', 'Giải trí', 'Cái', 8950000, 11990000, 7, 24),
    ('SP094', 'Máy Rửa Bát Mini', 'Nhà bếp', 'Cái', 4250000, 5790000, 6, 24),
    ('SP095', 'Pin Dự Phòng Xiaomi 10000mAh', 'Phụ kiện', 'Cái', 180000, 290000, 45, 6),
    ('SP096', 'Đèn LED Thông Minh Philips Hue', 'Đèn', 'Cái', 850000, 1290000, 20, 12),
    ('SP097', 'Máy Pha Cà Phê Delonghi', 'Nhà bếp', 'Cái', 3250000, 4290000, 8, 24),
    ('SP098', 'Nồi Chiên Không Dầu 7L', 'Nhà bếp', 'Cái', 890000, 1290000, 23, 12),
    ('SP099', 'Máy Sấy Quần Áo Bosch', 'Điện gia dụng', 'Cái', 6850000, 8990000, 5, 36),
    ('SP100', 'Bộ Dao Kéo Nhà Bếp Cao Cấp', 'Phụ kiện', 'Bộ', 280000, 450000, 40, 12);

-- ============================================================
-- Migration: Thêm bảng hoàn hàng (return_orders, return_items)
-- Chạy 1 lần hoặc tích hợp vào schema.sql
-- ============================================================

-- Bảng phiếu hoàn hàng
CREATE TABLE IF NOT EXISTS return_orders (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    return_code     TEXT    NOT NULL UNIQUE,
    order_id        INTEGER NOT NULL REFERENCES orders(id),
    user_id         INTEGER REFERENCES users(id),
    total_refund    REAL    NOT NULL DEFAULT 0,   -- Tổng tiền hoàn lại khách
    reason          TEXT,                          -- Lý do hoàn hàng
    status          TEXT    NOT NULL DEFAULT 'completed',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

-- Bảng chi tiết phiếu hoàn
CREATE TABLE IF NOT EXISTS return_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    return_id       INTEGER NOT NULL REFERENCES return_orders(id) ON DELETE CASCADE,
    order_item_id   INTEGER NOT NULL REFERENCES order_items(id),
    product_id      INTEGER NOT NULL REFERENCES products(id),
    quantity        INTEGER NOT NULL DEFAULT 1,
    price_sell      REAL    NOT NULL,   -- Giá bán tại thời điểm hoàn
    subtotal        REAL    NOT NULL    -- quantity * price_sell
);
