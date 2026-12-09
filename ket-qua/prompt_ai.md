# Quy tắc EAR đối chiếu nhãn mắt · Day 23

## Prompt gửi trợ lý AI

Hãy viết một hàm Python kiểm tra nhãn eye theo EAR cho từng clip. Dữ liệu lấy từ `dms/frames.csv` (cột `clip`, `frame`, `eye`) và `dms/face_points.csv` (cột `clip`, `frame`, `point_id`, `x`, `y`, `occluded`, `outside`). Frame chạy ở 30 fps.

Quy tắc guideline: EAR mắt trái dùng 6 điểm trong nhóm `mattrai` 14–21; mắt phải dùng 6 điểm trong nhóm `matphai` 22–29. Chỉ dùng điểm có tọa độ, `occluded=0`, `outside=0`. Với từng clip và từng mắt, lấy trung vị EAR ở các frame `eye=open` làm mức mở. Cờ đoạn liên tục ít nhất 5 frame nếu `eye=open` nhưng EAR của một mắt thấp hơn 45% mức mở của chính mắt đó trong clip. Không dùng ngưỡng EAR chung giữa các clip.

Kết quả thêm vào report với các cột `phan, doi_tuong, vi_tri, quy_tac, muc, bai, chi_tiet`; đặt `phan=dms`, `quy_tac=ear_vs_nhan`, `doi_tuong=clip`, `vi_tri=start-end` tính cả hai đầu.

Ràng buộc: chỉ dùng Python standard library (`math`, `statistics`, `csv`); không mở ảnh hoặc video và không gửi ảnh/video cho AI. Trả về đoạn code ngắn, nêu cách xử lý khi thiếu điểm và đưa ví dụ kiểm thử.

## 5 ca sai cố ý

Các số dưới đây là dữ liệu tổng hợp chỉ để kiểm thử hàm; EAR được biểu diễn trực tiếp, không lấy từ người thật.

| Ca | EAR nền mở | Mắt | Nhãn và EAR sai | Kỳ vọng |
|---|---:|---|---|---|
| S1 | 0.30 | trái | frame 10–14: `open`, 0.10 | Cờ 10–14 |
| S2 | 0.28 | phải | frame 15–19: `open`, 0.12 | Cờ 15–19 |
| S3 | 0.26 | trái | frame 20–24: `open`, 0.11 | Cờ 20–24 |
| S4 | 0.32 | trái | frame 25–29: `open`, 0.13 | Cờ 25–29 |
| S5 | 0.22 | phải | frame 30–34: `open`, 0.09 | Cờ 30–34 |

## 5 ca đúng đối chứng

| Ca | Dữ liệu | Kỳ vọng |
|---|---|---|
| Đ1 | Hai mắt mở ổn định quanh EAR 0.30 | Không cờ |
| Đ2 | Clip đeo kính: nền mở 0.20, EAR mở 0.12 (trên 45% nền) | Không cờ |
| Đ3 | EAR 0.05 trong 5 frame nhưng nhãn là `closed` | Không cờ |
| Đ4 | Nhãn `occluded`, không có EAR dùng được | Không cờ |
| Đ5 | EAR thấp 4 frame rồi trở lại nền mở | Không cờ vì chưa đủ 5 frame |

## Kết quả chạy và chỉnh sửa

Đã chạy 10 ca tổng hợp qua hàm `doan_ear_lech_nhan` trong `src/kiem_cabin.py`: **5/5 ca sai có cờ**, đúng các khoảng S1–S5; **0/5 ca đúng có cờ**.

Điểm cần giữ khi tích hợp code: tính median riêng theo clip và từng mắt; loại điểm `occluded`/`outside` hoặc thiếu tọa độ; chỉ gộp frame liền nhau; áp ngưỡng tối thiểu 5 frame. Kết quả kiểm thử tổng hợp này không phải số liệu của CAB-B01.
