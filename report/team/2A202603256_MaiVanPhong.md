# Báo cáo cá nhân · Day 23

- MSSV: 2A202603256
- Họ và tên: Mai Văn Phong
- Tên nhóm: PhongNui

## Phần việc và bằng chứng

Phần được phân công: hồ sơ và DMS (TODO-1–4), tích hợp checker và chạy lô luyện. Bằng chứng hiện có trong repo: `src/kiem_cabin.py`, `ket-qua/report_CAB-B01.csv`, `ket-qua/issue_list.csv`.

Một ca cụ thể trong phần DMS được phân công là **I-021**: event `yawn` ở dòng 3 của clip `cab_1001` chỉ khớp 3/63 frame trong đoạn 286–348, trong khi nhãn `mouth=yawn` liên tục ở đoạn 226–288 chưa có event tương ứng. Danh sách issue ghi đây là lỗi thật và tách hai việc cần xác nhận: kiểm tra/dời event lệch, rồi xem lại đoạn ngáp bị bỏ sót trước khi thêm event. Bằng chứng nhóm lưu: [biểu đồ EAR](../../ket-qua/issue/dms_cab_1001_ear.png), [frame 240](../../ket-qua/issue/dms_cab_1001_f240.png).

## Điều rút ra

Một giới hạn cần nhớ là EAR chỉ là cờ gợi ý: điểm landmark có thể sai, nên phải xem frame/video quanh cả đoạn trước khi sửa nhãn sự kiện.
