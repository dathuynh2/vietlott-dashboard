# DỰ ĐOÁN KẾT QUẢ VIETLOTT

Thống kê 90 ngày Lotto 5/35, Mega 6/45, Power 6/55. Design by Danny.

- `build.py` lấy dữ liệu từ vietvudanh/vietlott-data, tính thống kê và gợi ý, ghi `out/index.html`.
- GitHub Actions chạy mỗi ngày lúc 07:40 (giờ VN) và commit bản mới; Netlify tự deploy thư mục `out`.
- Chạy tay: `python3 build.py`.
