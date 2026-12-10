# Hồ sơ gói dữ liệu cabin GĐ2 — Ô 4: QC tự động (lô CAB-B01)

Người lập: Nhóm PhongNui · Ngày: 2026-12-10 · Guideline: Day21-DMS Gán nhãn và kiểm tra · Day22-OMS và kiểm tra

## 1. Máy quét gì

Report được tái tạo bằng `python src/kiem_cabin.py lo/CAB-B01 --out ket-qua/report_CAB-B01.csv` từ phiên bản checker trong fork.

Kiểm tra ngày 10/12/2026: trên lô luyện CAB-L01, checker sinh 48 cờ. Grader khớp 26/26 lỗi bắt buộc (precision 100%, recall 100%); phần nâng cao có precision 41,7%, recall 100% (5/5). Trên CAB-B01, report chạy lại khớp từng dòng với CSV đã lưu. CAB-B01 không có đáp án để tính recall.

| Phần | Số mục quét | Số cờ | Cờ mức cao |
|---|---|---:|---:|
| Hồ sơ | 354 manifest + 110 người + 56 phiếu + 354 dòng chia tập + 11 kịch bản + 15 ô ma trận | 29 | 23 |
| DMS | 8 clip, 2.880 frame, 11 event, 143.695 dòng face points | 27 | 11 |
| OMS | 40 ảnh, 264 annotation (97 person, 150 seatbelt, 10 child_seat, 7 item), 1.632 dòng pose | 22 | 8 |
| **Tổng** |  | **78** | **42** |

Các cờ DMS/OMS là câu hỏi kiểm tra, không kết luận tự động. Report đầy đủ nằm ở `ket-qua/report_CAB-B01.csv`.

## 2. Người xem gì

- Đã đối chiếu 37 cờ và ghi bằng chứng trong `ket-qua/issue_list.csv`: toàn bộ 8 cờ OMS mức cao, 12 cờ hồ sơ, 14 cờ DMS và 3 cờ OMS mức trung/thấp. Mở ảnh cho cả 8 cờ OMS mức cao và các cờ OMS nâng cao; xem biểu đồ/frame cho các cờ DMS được chọn; kiểm trực tiếp dòng tương ứng trong các bảng hồ sơ.
- Trong mẫu cờ đã đối chiếu: 36 lỗi thật, 1 trường hợp hợp lệ (ghế trẻ em trống ở ảnh 10). Precision của mẫu này là **36/37 = 97,3%**; đây là mẫu có chọn lọc, không phải precision toàn lô.
- Mẫu ngoài cờ: mở 5 ảnh OMS không bị cờ (image_id 1, 2, 4, 5, 6); chưa thấy lỗi thêm (**0/5**). Mẫu nhỏ này không chứng minh toàn bộ phần không bị cờ đã sạch.

## 3. Rủi ro đã biết

- Script không thể xác minh tính xác thực hoặc phạm vi pháp lý của phiếu đồng ý; nó chỉ kiểm tra liên kết và các trường có trong CSV. Các lỗi tinh tế về độ khít box, nội dung bị che trong ảnh, và ngữ cảnh hợp lệ của hành vi vẫn cần người xem.
- Quy tắc child_seat trống tạo ứng viên cần mở ảnh; ảnh 10 là trường hợp hợp lệ nên giữ nguyên. EAR, sự kiện và trái/phải cũng có thể cần xem thêm frame quanh ranh giới.
- Quy tắc MAR chưa bật vì repo không nêu ngưỡng số cho “MAR cao”; cần xác nhận ngưỡng từ Coach/guideline trước khi thêm cờ MAR. Quy tắc kịch bản vẫn đang đối chiếu số event theo `kich_ban.csv`.
- Mẫu ngoài cờ mới gồm 5 ảnh OMS; chưa lấy mẫu độc lập trên toàn bộ clip DMS và hồ sơ. Còn rủi ro lỗi chưa bị script phát hiện.

## 4. Quyết định lô: Release / Hold / Rework

- **Quyết định: Hold.**
- Lý do: còn cờ cần xử lý về nhận dạng cá nhân/tọa độ và đồng ý sử dụng (I-010–I-015), chia tập/độ phủ dữ liệu (I-016–I-018), cùng các lỗi nhãn DMS và OMS đã xác nhận (I-001–I-008, I-019–I-030). Cờ I-009 đã được xem là hợp lệ và cần giữ nguyên.
- Trước khi gửi khách: xử lý các clip thiếu/không hợp lệ về consent, gỡ thông tin định danh và GPS, sửa các nhãn theo issue list, chạy lại checker trên dữ liệu đã sửa, rồi kiểm chéo các cờ còn lại và cập nhật report.
