"""kiem_cabin.py — script QC lô cabin, Day 23 · GĐ2 (bản học viên).

Chạy:   python src/kiem_cabin.py lo/CAB-B01 --out report.csv
Chấm thử trên lô luyện:  python src/kiem_cabin.py luyen/CAB-L01 --out r.csv
                         python src/cham_report.py r.csv luyen/dap_an_CAB-L01.csv

Mỗi dòng report là MỘT CÂU HỎI cho người kiểm, chưa phải kết luận (Day 21).
Cột report: phan, doi_tuong, vi_tri, quy_tac, muc, bai, chi_tiet
  phan      : hoso | dms | oms
  doi_tuong : hoso -> tên file / consent_id / person_id / "ma_tran"
              dms  -> mã clip        oms -> image_id
  vi_tri    : dms  -> "start-end" (frame, tính cả hai đầu), để trống nếu cấp clip
              oms  -> "ann=<id>[;<id>...]"
              hoso -> tên cột liên quan: file | ghi_chu | consent_id | split; ô ma trận: "<phu_kien>|<light>"
  muc       : cao | tb | thap

Đã có sẵn (lấy từ script trong video Day 21, 22, 23):
  hoso_danh_tinh_co_ban, hoso_thieu_phieu_co_ban, dms_bang_su_kien, oms_bai1_co_ban
Phần TODO-1 … TODO-7 là phần bắt buộc của Lab. Phần TUỲ CHỌN (+) có điểm cộng.
Được nhờ trợ lý AI viết code, nhưng: quy tắc lấy từ guideline, không để AI đoán;
chạy thử trên dòng sai cố ý và dòng đúng trước khi tin; không dán ảnh mặt vào AI.
"""
import argparse, csv, json, math, os, re, statistics
from collections import Counter, defaultdict

from cabin_chuan import (GIA_TRI, SU_KIEN, SO_FRAME_TOI_THIEU, SKELETON, EAR_DIEM, GHE,
                         THUOC_TINH_PERSON, CAP_POSE, MOC_DAU, NGUONG_POSE_VISIBLE,
                         doc_csv, ear_mat, runs, doc_coco)

FLAGS = []
def flag(phan, doi_tuong, vi_tri, quy_tac, muc, bai, chi_tiet):
    FLAGS.append(dict(phan=phan, doi_tuong=str(doi_tuong), vi_tri=vi_tri, quy_tac=quy_tac,
                      muc=muc, bai=bai, chi_tiet=chi_tiet))

def gop_frame(frames, gap=1):
    """[3,4,5,9,10] -> [[3,5],[9,10]]: gộp frame liền nhau để báo theo đoạn."""
    out = []
    for f in sorted(set(frames)):
        if out and f - out[-1][1] <= gap: out[-1][1] = f
        else: out.append([f, f])
    return out

def doan_ear_lech_nhan(nhan_eye, ear_theo_mat, ty_le=0.45, so_frame_toi_thieu=5):
    """Trả các đoạn eye=open có EAR dưới tỷ lệ riêng từng mắt của clip."""
    nguong = {}
    for mat, values in ear_theo_mat.items():
        mo = [values[f] for f, nhan in nhan_eye.items() if nhan == "open" and values.get(f) is not None]
        nguong[mat] = statistics.median(mo) * ty_le if mo else None
    nghi_van = [f for f, nhan in nhan_eye.items() if nhan == "open"
                and any(nguong[mat] is not None and ear_theo_mat[mat].get(f) is not None
                        and ear_theo_mat[mat][f] < nguong[mat] for mat in ear_theo_mat)]
    return [(a, b) for a, b in gop_frame(nghi_van) if b - a + 1 >= so_frame_toi_thieu]

# =====================================================================
# Nạp lô — đã viết sẵn, không cần sửa
# =====================================================================
def nap_lo(lo):
    L = {}
    hd, dd, od = (os.path.join(lo, x) for x in ("hoso", "dms", "oms"))
    L["manifest"] = doc_csv(os.path.join(hd, "manifest.csv"))
    L["nguoi"] = {r["person_id"]: r for r in doc_csv(os.path.join(hd, "nguoi_tham_gia.csv"))}
    L["phieu"] = {r["consent_id"]: r for r in doc_csv(os.path.join(hd, "phieu_dong_y.csv"))}
    L["chia_tap"] = {r["file"]: r["split"] for r in doc_csv(os.path.join(hd, "chia_tap.csv"))}
    L["kich_ban"] = {r["scenario"]: r for r in doc_csv(os.path.join(hd, "kich_ban.csv"))}
    L["muc_tieu"] = json.load(open(os.path.join(hd, "muc_tieu.json"), encoding="utf-8"))
    # DMS
    L["frames"] = defaultdict(list)                    # clip -> list dòng frames.csv (đã sắp theo frame)
    for r in doc_csv(os.path.join(dd, "frames.csv")):
        L["frames"][r["clip"]].append(r)
    for c in L["frames"]:
        L["frames"][c].sort(key=lambda r: int(r["frame"]))
    L["events"] = defaultdict(list)                    # clip -> list dòng events.csv
    for r in doc_csv(os.path.join(dd, "events.csv")):
        L["events"][r["clip"]].append(r)
    L["diem"] = defaultdict(list)                      # (clip, frame) -> list dòng face_points.csv
    with open(os.path.join(dd, "face_points.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            L["diem"][(r["clip"], int(r["frame"]))].append(r)
    # OMS
    L["coco"], L["ten_lop"] = doc_coco(os.path.join(od, "instances_default.json"))
    L["anh"] = defaultdict(list)                       # image_id -> list annotation
    for a in L["coco"]["annotations"]:
        L["anh"][a["image_id"]].append(a)
    L["pose"] = defaultdict(dict)                      # person_ann_id -> {point: dòng pose_points.csv}
    for r in doc_csv(os.path.join(od, "pose_points.csv")):
        L["pose"][int(r["person_ann_id"])][int(r["point"])] = r
    L["vung_ghe"] = json.load(open(os.path.join(od, "so_do_ghe.json"), encoding="utf-8"))["vung"]
    return L

def diem_dung_duoc(L, clip, frame):
    """dict point_id -> (x, y) cho các điểm có toạ độ và không Outside."""
    return {int(p["point_id"]): (float(p["x"]), float(p["y"]))
            for p in L["diem"][(clip, frame)] if p["x"] != "" and p["outside"] == "0"}

# =====================================================================
# ĐÃ CÓ SẴN — bản cơ bản theo video
# =====================================================================
def hoso_danh_tinh_co_ban(L):
    """Cờ tên dạng Ho_Ten và tọa độ có gắn nhãn GPS; không cờ chữ GPS đơn lẻ."""
    ten = re.compile(r"(?<![A-Za-z])[A-Z][a-z]+(?:_[A-Z][a-z]+)+")
    gps_toa_do = re.compile(r"\bGPS\s*[:=]?\s*-?\d{1,2}\.\d+\s*,\s*-?\d{1,3}\.\d+", re.I)
    for r in L["manifest"]:
        if ten.search(r["file"]):
            flag("hoso", r["file"], "file", "danh_tinh", "cao", "Ô 2", "Tên có thể định danh")
        if gps_toa_do.search(r["ghi_chu"]):
            flag("hoso", r["file"], "ghi_chu", "danh_tinh", "cao", "Ô 2", "Ghi chú chứa tọa độ GPS")

def hoso_thieu_phieu_co_ban(L):
    """Video: ai chưa có mã phiếu thì in THIEU PHIEU. (Bản này còn ngây thơ — xem TODO-1.)"""
    for r in L["manifest"]:
        if not r["consent_id"]:
            flag("hoso", r["file"], "consent_id", "thieu_phieu", "cao", "Ô 2", "THIEU PHIEU")

def dms_bang_su_kien(L):
    """Video Day 21 · chặng 5: check_events.py (đã sửa: nhắm mắt <= 15 frame là quá ngắn)."""
    for clip, evs in L["events"].items():
        for e in evs:
            s, t, ten = int(e["start"]), int(e["end"]), e["event"]
            if t < s:
                flag("dms", clip, f"{t}-{s}", "end_nho_hon_start", "cao", "DMS", f"dòng {e['row']}: end < start")
                continue
            if t - s + 1 < SO_FRAME_TOI_THIEU.get(ten, 1):
                flag("dms", clip, f"{s}-{t}", "su_kien_qua_ngan", "cao", "DMS", f"dòng {e['row']}: {ten} {t-s+1} frame")

def oms_bai1_co_ban(L):
    """Video Day 22 (kiem_oms.py) + Day 23 (check_oms.py đã sửa: chỉ đếm person, trừ 1 người lớn + 1 trẻ)."""
    ten = L["ten_lop"]
    for img, anns in L["anh"].items():
        ghe = defaultdict(list)
        for a in anns:
            if ten[a["category_id"]] != "person":
                continue
            at = a.get("attributes", {})
            thieu = [k for k in ("seat", "age", "belt") if not at.get(k)]
            if thieu:
                flag("oms", img, f"ann={a['id']}", "thieu_thuoc_tinh", "cao", "Bài 1", "THIEU " + ",".join(thieu))
            if at.get("age") == "child" and at.get("seat") == "S1":
                flag("oms", img, f"ann={a['id']}", "tre_ghe_lai", "cao", "Bài 1", "TRE O GHE LAI")
            if at.get("seat"):
                ghe[at["seat"]].append(a)
        for s, ps in ghe.items():
            tuoi = [p.get("attributes", {}).get("age") or "chua_gan" for p in ps]
            if len(ps) > 1 and not (len(ps) == 2 and {"adult", "child"} == set(tuoi)):
                flag("oms", img, "ann=" + ";".join(str(p["id"]) for p in ps), "trung_ghe", "cao", "Bài 1", f"ghế {s}: {tuoi}")

# =====================================================================
# TODO — BẮT BUỘC
# =====================================================================
def todo1_hoso_phieu(L):
    """TODO-1 (Ô 2). Thay hoso_thieu_phieu_co_ban bằng kiểm phiếu thật sự:
    - chỉ clip source=real mới cần phiếu (synthetic không có người thật);
    - consent_id phải có trong phieu_dong_y.csv và đúng person_id của clip;
    - phiếu hợp lệ: đủ 6 ô tick (muc_dich, du_lieu, thoi_han, rut_lai, lien_he, don_vi),
      nguoi_tick = nguoi_tham_gia (tự nguyện), trang_thai khác da_rut.
    Gợi ý: báo theo từng file của manifest, doi_tuong = tên file.
    """
    cot_tick = ("muc_dich", "du_lieu", "thoi_han", "rut_lai", "lien_he", "don_vi")
    dung = {"1", "true", "yes", "co", "checked", "x"}
    for r in L["manifest"]:
        if r.get("source", "").strip().lower() != "real":
            continue
        ma = r.get("consent_id", "").strip()
        if not ma:
            flag("hoso", r["file"], "consent_id", "thieu_phieu", "cao", "Ô 2", "Clip thật chưa có mã phiếu")
            continue
        phieu = L["phieu"].get(ma)
        if phieu is None:
            flag("hoso", r["file"], "consent_id", "phieu_khong_ton_tai", "cao", "Ô 2", f"Không tìm thấy phiếu {ma}")
            continue
        if phieu.get("person_id", "").strip() != r.get("person_id", "").strip():
            flag("hoso", r["file"], "consent_id", "phieu_sai_nguoi", "cao", "Ô 2", f"Phiếu {ma} không khớp person_id")
        loi = []
        if phieu.get("trang_thai", "").strip().lower() == "da_rut":
            loi.append("đã rút")
        thieu = [c for c in cot_tick if phieu.get(c, "").strip().lower() not in dung]
        if thieu:
            loi.append("thiếu tick " + ",".join(thieu))
        if phieu.get("nguoi_tick", "").strip() != "nguoi_tham_gia":
            loi.append("nguoi_tick không phải nguoi_tham_gia")
        if loi:
            flag("hoso", r["file"], "consent_id", "phieu_khong_hop_le", "cao", "Ô 2", f"Phiếu {ma}: " + "; ".join(loi))

def todo2_hoso_chia_tap_ma_tran(L):
    """TODO-2 (Ô 1, Ô 3).
    a) chia_tap.csv: synthetic không được nằm ở test; một person_id không được có clip ở cả train và test
       (báo doi_tuong = person_id).
    b) Ma trận phủ: đếm clip THẬT theo (phu_kien của người, light). Phụ kiện lấy từ nguoi_tham_gia.csv
       qua person_id. Ô nào < muc_tieu.json["muc_tieu_moi_o"] -> flag("hoso", "ma_tran", "kinh|ham", "o_thieu", ...).
    """
    tap_theo_nguoi = defaultdict(lambda: defaultdict(list))
    for r in L["manifest"]:
        split = L["chia_tap"].get(r["file"], "").strip().lower()
        if r.get("source", "").strip().lower() == "synth" and split == "test":
            flag("hoso", r["file"], "split", "synth_trong_test", "cao", "Ô 3", "Synthetic nằm trong tập test")
        if r.get("source", "").strip().lower() == "real" and split in {"train", "test"}:
            tap_theo_nguoi[r.get("person_id", "")][split].append(r["file"])
    for person, tap in tap_theo_nguoi.items():
        if tap.get("train") and tap.get("test"):
            flag("hoso", person, "split", "ro_ri_nguoi", "cao", "Ô 3",
                 "Người có clip ở cả train và test: " + ", ".join(tap["train"] + tap["test"]))

    dem = Counter()
    for r in L["manifest"]:
        if r.get("source", "").strip().lower() != "real":
            continue
        nguoi = L["nguoi"].get(r.get("person_id", ""), {})
        phu_kien, light = nguoi.get("phu_kien", ""), r.get("light", "")
        if phu_kien and light:
            dem[phu_kien, light] += 1
    muc_tieu = int(L["muc_tieu"].get("muc_tieu_moi_o", 0))
    for phu_kien in L["muc_tieu"].get("hang", []):
        for light in L["muc_tieu"].get("cot", []):
            so_clip = dem[phu_kien, light]
            if so_clip < muc_tieu:
                flag("hoso", "ma_tran", f"{phu_kien}|{light}", "o_thieu", "tb", "Ô 1",
                     f"Ô {phu_kien} × {light}: {so_clip} clip thật < mục tiêu {muc_tieu}")

def todo3_dms_su_kien_vs_frame(L):
    """TODO-3 (DMS). Đối chiếu hai chiều giữa events.csv và nhãn từng frame:
    a) trong một sự kiện eyes_closed không được có frame eye=open; sự kiện yawn/phone phải có
       ít nhất một nửa số frame mouth=yawn / gaze=phone;
    b) đoạn eye=closed liên tục >= 16 frame, mouth=yawn >= 30, gaze=phone >= 30 mà không có
       sự kiện cùng loại phủ ít nhất một nửa -> thiếu sự kiện.
    Hàm runs() trong cabin_chuan trả về các đoạn liên tiếp.
    Sau giờ thực hành, bổ sung nhãn frame ngoài GIA_TRI và hai sự kiện cùng loại chồng nhau.
    Dùng các mã quy tắc trong bảng mã QC để report được chấm đúng loại lỗi.
    """
    ten_nhan = {"eyes_closed": ("eye", "closed"), "yawn": ("mouth", "yawn"), "phone": ("gaze", "phone")}
    nguong = {"eyes_closed": 16, "yawn": 30, "phone": 30}
    events_theo_khoang = defaultdict(list)
    for clip, rows in L["frames"].items():
        for r in rows:
            f = int(r["frame"])
            for cot, gia_tri in GIA_TRI.items():
                if r.get(cot, "") not in gia_tri:
                    flag("dms", clip, str(f), "gia_tri_khong_hop_le", "cao", "DMS", f"Frame {f}: {cot}={r.get(cot, '')!r}")
    for clip, evs in L["events"].items():
        rows = L["frames"].get(clip, [])
        for e in evs:
            s, t, ten = int(e["start"]), int(e["end"]), e["event"]
            if ten in ten_nhan:
                events_theo_khoang[clip, ten].append(tuple(sorted((s, t))))
            if t < s or ten not in ten_nhan:
                continue
            if t - s + 1 < SO_FRAME_TOI_THIEU.get(ten, 1):
                # Sự kiện quá ngắn đã có cờ riêng; tránh thêm cờ lệch nhãn cho cùng ca.
                continue
            cot, nhan = ten_nhan[ten]
            trong = [r for r in rows if s <= int(r["frame"]) <= t]
            if not trong:
                continue
            match = sum(r.get(cot) == nhan for r in trong)
            sai = (ten == "eyes_closed" and any(r.get("eye") == "open" for r in trong)) or (match / len(trong) < 0.5)
            if sai:
                flag("dms", clip, f"{s}-{t}", "su_kien_vs_frame", "tb", "DMS",
                     f"Dòng {e.get('row', '?')}: {ten} chỉ khớp {match}/{len(trong)} frame nhãn {nhan}")

    for clip, evs in L["events"].items():
        hop_le = [(int(e["start"]), int(e["end"]), e["event"]) for e in evs
                  if int(e["end"]) >= int(e["start"]) and e["event"] in ten_nhan]
        for i, (s1, t1, k1) in enumerate(hop_le):
            for s2, t2, k2 in hop_le[i + 1:]:
                if k1 == k2 and max(s1, s2) <= min(t1, t2):
                    flag("dms", clip, f"{max(s1, s2)}-{min(t1, t2)}", "chong_lan", "tb", "DMS", f"Hai sự kiện {k1} chồng lấn")

    for clip, rows in L["frames"].items():
        by_frame = {int(r["frame"]): r for r in rows}
        if not by_frame:
            continue
        first, last = min(by_frame), max(by_frame)
        for ten, (cot, nhan) in ten_nhan.items():
            active = [by_frame.get(f, {}).get(cot) == nhan for f in range(first, last + 1)]
            for a, b in runs(active):
                start, end = first + a, first + b
                if end - start + 1 < nguong[ten]:
                    continue
                length = end - start + 1
                covered = any(max(start, s) <= min(end, t) and min(end, t) - max(start, s) + 1 >= length / 2
                              for s, t in events_theo_khoang[clip, ten])
                if not covered:
                    flag("dms", clip, f"{start}-{end}", "frame_thieu_su_kien", "tb", "DMS",
                         f"{nhan} liên tục {length} frame nhưng thiếu sự kiện {ten}")

def todo4_dms_ear(L):
    """TODO-4 (DMS × Bài 3). EAR đối chiếu nhãn eye — NGƯỠNG THEO TỪNG CLIP.
    - EAR mỗi mắt: ear_mat(diem, "mattrai") / ear_mat(diem, "matphai") (6 trên 8 điểm, xem cabin_chuan).
    - Mức "mắt mở" của clip = trung vị EAR ở các frame eye=open của chính clip đó.
    - Cờ đoạn >= 5 frame: eye=open mà EAR < 45% mức mở (mỗi mắt xét riêng).
    Đừng dùng một ngưỡng chung 0,2 cho mọi người: thử rồi xem clip đeo kính trong lô luyện.
    Mỗi cờ là câu hỏi: nhãn sai (mắt nhắm thật) hay điểm Bài 3 sai (lóa kính)? -> mở video.
    """
    for clip, rows in L["frames"].items():
        row_by_frame = {int(r["frame"]): r for r in rows}
        ear_by_eye = {"mattrai": {}, "matphai": {}}
        for f, row in row_by_frame.items():
            pts = {int(p["point_id"]): (float(p["x"]), float(p["y"]))
                   for p in L["diem"].get((clip, f), [])
                   if p["x"] != "" and p["outside"] == "0" and p["occluded"] == "0"}
            for eye in ear_by_eye:
                value = ear_mat(pts, eye)
                ear_by_eye[eye][f] = value
        nhan_eye = {f: r.get("eye", "") for f, r in row_by_frame.items()}
        for a, b in doan_ear_lech_nhan(nhan_eye, ear_by_eye):
            flag("dms", clip, f"{a}-{b}", "ear_vs_nhan", "tb", "DMS × Bài 3",
                 "eye=open nhưng EAR một mắt dưới 45% trung vị lúc mở của clip")

def todo5_bai3_cau_truc(L):
    """TODO-5 (Bài 3, Facial Landmark 50). Với mỗi (clip, frame):
    - Point ID lặp trong group; skeleton thiếu hẳn (mọi điểm của skeleton không có dòng nào);
    - điểm vừa occluded=1 vừa outside=1;
    - trái/phải THEO ẢNH: trung bình x của mattrai (14–21) phải nhỏ hơn matphai (22–29);
      longmaytrai (0–4) nhỏ hơn longmayphai (5–9).
    Gộp các frame liền nhau bằng gop_frame() để báo theo đoạn.
    """
    by_clip_rule = defaultdict(lambda: defaultdict(list))
    frame_keys = {(clip, int(r["frame"])) for clip, frames in L["frames"].items() for r in frames}
    frame_keys.update(L["diem"].keys())
    for clip, frame in sorted(frame_keys):
        rows = L["diem"].get((clip, frame), [])
        seen = Counter(int(r["point_id"]) for r in rows)
        dup = sorted(p for p, n in seen.items() if n > 1)
        if dup:
            by_clip_rule[clip]["trung_point_id"].append(frame)
        missing = [sk for sk, ps in SKELETON.items() if not any(p in seen for p in ps)]
        for sk in missing:
            by_clip_rule[clip]["thieu_skeleton:" + sk].append(frame)
        for r in rows:
            if r["occluded"] == "1" and r["outside"] == "1":
                by_clip_rule[clip]["occ_va_out"].append(frame)
        for left, right in ((range(14, 22), range(22, 30)), (range(0, 5), range(5, 10))):
            x_left = [float(r["x"]) for r in rows if int(r["point_id"]) in left and r["x"] != "" and r["outside"] == "0" and r["occluded"] == "0"]
            x_right = [float(r["x"]) for r in rows if int(r["point_id"]) in right and r["x"] != "" and r["outside"] == "0" and r["occluded"] == "0"]
            if x_left and x_right and statistics.mean(x_left) >= statistics.mean(x_right):
                by_clip_rule[clip]["dao_trai_phai"].append(frame)
    for clip, rules in by_clip_rule.items():
        for rule in ("trung_point_id", "occ_va_out", "dao_trai_phai"):
            for a, b in gop_frame(rules.get(rule, [])):
                flag("dms", clip, f"{a}-{b}", rule, "cao", "Bài 3", "Cấu trúc/định hướng landmark cần kiểm tra")
        for rule, frames in rules.items():
            if rule.startswith("thieu_skeleton:"):
                for a, b in gop_frame(frames):
                    flag("dms", clip, f"{a}-{b}", "thieu_skeleton", "cao", "Bài 3", f"Thiếu toàn bộ skeleton {rule.split(':', 1)[1]}")

def todo6_bai2_mat_na(L):
    """TODO-6 (Bài 2, mặt nạ dây an toàn; category 'seatbelt', attributes part/seat).
    - person belt=fastened mà ghế đó không có mặt nạ part=diagonal;
    - cổ tay (pose 10, 11) Visible nằm trong mặt nạ dây chéo -> mặt nạ phủ tay (chỉ tô pixel nhìn thấy);
    - hai mặt nạ trùng nhau > 30% diện tích mặt nạ nhỏ hơn.
    Gợi ý: vẽ polygon ra ảnh nhị phân bằng PIL.ImageDraw.polygon rồi so pixel (numpy).
    """
    import numpy as np
    from PIL import Image, ImageDraw

    ten = L["ten_lop"]
    thong_tin_anh = {x["id"]: x for x in L["coco"].get("images", [])}
    for img, anns in L["anh"].items():
        people = [a for a in anns if ten[a["category_id"]] == "person"]
        belts = [a for a in anns if ten[a["category_id"]] == "seatbelt"]
        diagonal = [a for a in belts if a.get("attributes", {}).get("part") == "diagonal"]
        for p in people:
            at = p.get("attributes", {})
            seat = at.get("seat")
            pts = L["pose"].get(p["id"], {})
            shoulders_visible = any(pts.get(i) and pts[i]["x"] != "" and pts[i]["y"] != "" and pts[i]["outside"] == "0" and pts[i]["occluded"] == "0" for i in (6, 7))
            hip = [pts.get(i) for i in (12, 13)]
            assigned_by_hip = None
            if all(r and r["x"] != "" and r["y"] != "" and r["outside"] == "0" and r["occluded"] == "0" for r in hip):
                hx = sum(float(r["x"]) for r in hip) / 2
                hy = sum(float(r["y"]) for r in hip) / 2
                for hip_seat, rect in L["vung_ghe"].items():
                    x1, y1, x2, y2 = map(float, rect)
                    if x1 <= hx <= x2 and y1 <= hy <= y2:
                        assigned_by_hip = hip_seat
                        break
            if (at.get("belt") == "fastened" and seat and shoulders_visible
                    and assigned_by_hip in (None, seat)
                    and not any(b.get("attributes", {}).get("seat") == seat for b in diagonal)):
                flag("oms", img, f"ann={p['id']}", "thieu_mat_na", "cao", "Bài 2", f"{seat} belt=fastened nhưng thiếu mặt nạ diagonal")

        meta = thong_tin_anh.get(img, {})
        w, h = int(meta.get("width", 1280)), int(meta.get("height", 800))
        masks = {}
        for b in belts:
            mask = Image.new("1", (w, h), 0)
            draw = ImageDraw.Draw(mask)
            for poly in b.get("segmentation", []):
                if len(poly) >= 6:
                    draw.polygon([(float(poly[i]), float(poly[i + 1])) for i in range(0, len(poly), 2)], fill=1)
            masks[b["id"]] = np.asarray(mask, dtype=bool)
        for b in diagonal:
            mask = masks.get(b["id"])
            if mask is None or not mask.any():
                continue
            seat = b.get("attributes", {}).get("seat")
            for p in people:
                if p.get("attributes", {}).get("seat") != seat:
                    continue
                pts = L["pose"].get(p["id"], {})
                wrists = []
                for point_id in (10, 11):
                    r = pts.get(point_id)
                    if r and r["x"] != "" and r["outside"] == "0" and r["occluded"] == "0":
                        wrists.append((int(round(float(r["x"]))), int(round(float(r["y"])))))
                if any(0 <= x < w and 0 <= y < h and mask[y, x] for x, y in wrists):
                    flag("oms", img, f"ann={b['id']};{p['id']}", "mat_na_phu_tay", "cao", "Bài 2",
                         f"Mặt nạ diagonal {b['id']} phủ pixel cổ tay visible của ann {p['id']}")
        for i, a1 in enumerate(belts):
            m1 = masks.get(a1["id"])
            if m1 is None or not m1.any():
                continue
            for a2 in belts[i + 1:]:
                m2 = masks.get(a2["id"])
                if m2 is None or not m2.any():
                    continue
                area = min(int(m1.sum()), int(m2.sum()))
                overlap = int(np.logical_and(m1, m2).sum())
                if area and overlap / area > 0.30:
                    flag("oms", img, f"ann={a1['id']};{a2['id']}", "mat_na_trung", "tb", "Bài 2",
                         f"Hai mặt nạ chồng {overlap / area:.1%} diện tích mặt nạ nhỏ hơn")

def todo7_bai4_pose(L):
    """TODO-7 (Bài 4, pose 17 điểm, L = trái ảnh = số lẻ).
    - person không có skeleton nào;
    - điểm vừa occluded=1 vừa outside=1;
    - dưới 6 điểm Visible mà scope khác UNCERTAIN_SCOPE (khi còn mốc đầu 1–5);
    - L/R theo ảnh: x(7) < x(6) và x(13) < x(12). KHÔNG kiểm cổ tay: khoanh tay là hợp lệ.
    """
    for img, anns in L["anh"].items():
        for ann in anns:
            if L["ten_lop"][ann["category_id"]] != "person":
                continue
            pts = L["pose"].get(ann["id"], {})
            if not pts:
                flag("oms", img, f"ann={ann['id']}", "thieu_pose", "cao", "Bài 4", "Person chưa có skeleton pose")
                continue
            visible = {}
            for p, r in pts.items():
                if r["occluded"] == "1" and r["outside"] == "1":
                    flag("oms", img, f"ann={ann['id']}", "pose_occ_out", "cao", "Bài 4", f"Điểm {p} vừa Occluded vừa Outside")
                if r["x"] != "" and r["y"] != "" and r["occluded"] == "0" and r["outside"] == "0":
                    visible[p] = (float(r["x"]), float(r["y"]))
            scope = next((r.get("scope", "") for r in pts.values() if r.get("scope", "")), "")
            moc_visible = any(p in visible for p in MOC_DAU)
            if len(visible) < NGUONG_POSE_VISIBLE and moc_visible and scope != "UNCERTAIN_SCOPE":
                flag("oms", img, f"ann={ann['id']}", "pose_thieu_scope", "tb", "Bài 4",
                     f"Chỉ {len(visible)}/17 điểm visible; scope={scope or '(trống)'}")
            if 6 in visible and 7 in visible and 12 in visible and 13 in visible:
                if visible[7][0] >= visible[6][0] or visible[13][0] >= visible[12][0]:
                    flag("oms", img, f"ann={ann['id']}", "pose_dao_lr", "cao", "Bài 4",
                         "L phải là số lẻ và nằm bên trái ảnh: x(7)<x(6), x(13)<x(12)")

# =====================================================================
# TUỲ CHỌN (+)
# =====================================================================
def tuychon_danh_tinh_nang_cao(L):
    """(+) Bắt cả 'tran.thi.binh_...' (họ phổ biến, chữ thường), toạ độ không có chữ GPS,
    biển số kiểu 30A-512.34. Và đừng cờ 'GPS tắt' — không có toạ độ thì không lộ vị trí."""
    ten_cham = re.compile(r"\b[a-z]{2,}(?:\.[a-z]{2,}){2,}_[A-Za-z0-9_-]+\b")
    gps = re.compile(r"(?<![\w.])-?\d{1,2}\.\d{3,}\s*,\s*-?\d{1,3}\.\d{3,}(?![\w.])")
    bien_so = re.compile(r"\b\d{2}[A-Z]-\d{3}\.\d{2}\b", re.I)
    for r in L["manifest"]:
        if ten_cham.search(r["file"] + " " + r.get("ghi_chu", "")):
            flag("hoso", r["file"], "file+ghi_chu", "danh_tinh_ten_nang_cao", "tb", "Ô 2", "Tên dạng chữ thường có dấu chấm")
        # Tọa độ đã có chữ GPS được checker cơ bản bắt; nhánh này mở rộng cho tọa độ trần.
        if gps.search(r.get("ghi_chu", "")) and not re.search(r"\bGPS\b", r.get("ghi_chu", ""), re.I):
            flag("hoso", r["file"], "ghi_chu", "danh_tinh_gps_nang_cao", "tb", "Ô 2", "Ghi chú chứa cặp tọa độ")
        if bien_so.search(r["file"] + " " + r.get("ghi_chu", "")):
            flag("hoso", r["file"], "file+ghi_chu", "danh_tinh_bien_so", "tb", "Ô 2", "Chuỗi có dạng biển số xe")

def tuychon_dms_mar_kich_ban(L):
    """(+) MAR (môi trong 42/46, 44/48) cao >= 10 frame mà mouth không phải yawn; số sự kiện
    theo kich_ban.csv (cột su_kien_ky_vong) khác số sự kiện đã gán -> cờ cấp clip (vi_tri trống)."""
    # Repo chỉ quy định MAR cao liên tục >=10 frame; chưa cung cấp ngưỡng số cho "cao".
    # Không tự đặt ngưỡng; bổ sung MAR sau khi có giá trị từ guideline/Coach.

    for m in L["manifest"]:
        if m.get("source", "").strip().lower() != "real" or not m.get("scenario", "").startswith("DMS"):
            continue
        kich_ban = L["kich_ban"].get(m["scenario"], {})
        mong_doi = Counter()
        for item in kich_ban.get("su_kien_ky_vong", "-").split(";"):
            if "=" in item:
                name, value = item.split("=", 1)
                mong_doi[name.strip()] = int(value.strip())
        clip = os.path.splitext(m["file"])[0]
        if clip not in L["frames"]:
            continue
        thuc_te = Counter(e["event"] for e in L["events"].get(clip, []))
        for name, so in mong_doi.items():
            if thuc_te[name] != so:
                flag("dms", clip, "", "lech_kich_ban", "thap", "DMS", f"{name}: kịch bản {so}, gán nhãn {thuc_te[name]}")

def tuychon_oms_nang_cao(L):
    """(+) seat theo hông (trung điểm pose 12–13 nằm trong vùng ghế nào, so_do_ghe.json);
    belt=fastened mà hai vai không Visible; person nằm trong box child_seat nhưng khác seat;
    child_seat không có trẻ -> ứng viên 'ghế trống hay thiếu nhãn trẻ' (mức thấp, phải mở ảnh)."""
    ten = L["ten_lop"]

    def seat_at(x, y):
        for seat, rect in L["vung_ghe"].items():
            x1, y1, x2, y2 = map(float, rect)
            if x1 <= x <= x2 and y1 <= y <= y2:
                return seat
        return None

    for img, anns in L["anh"].items():
        people = [a for a in anns if ten[a["category_id"]] == "person"]
        seats = [a for a in anns if ten[a["category_id"]] == "child_seat"]
        children_by_seat = {p.get("attributes", {}).get("seat") for p in people
                            if p.get("attributes", {}).get("age") == "child"}
        for p in people:
            at = p.get("attributes", {})
            pts = L["pose"].get(p["id"], {})
            hip = [pts.get(i) for i in (12, 13)]
            if at.get("seat") and all(r and r["x"] != "" and r["y"] != "" and r["outside"] == "0" and r["occluded"] == "0" for r in hip):
                hx = sum(float(r["x"]) for r in hip) / 2
                hy = sum(float(r["y"]) for r in hip) / 2
                actual = seat_at(hx, hy)
                if actual and actual != at["seat"]:
                    flag("oms", img, f"ann={p['id']}", "seat_theo_hong", "tb", "Bài 1 × Bài 4",
                         f"seat={at['seat']} nhưng trung điểm hông thuộc vùng {actual}")
            vai_visible = any(pts.get(i) and pts[i]["x"] != "" and pts[i]["y"] != "" and pts[i]["outside"] == "0" and pts[i]["occluded"] == "0" for i in (6, 7))
            if at.get("belt") == "fastened" and not vai_visible:
                flag("oms", img, f"ann={p['id']}", "belt_khong_can_cu", "thap", "Bài 2", "belt=fastened nhưng không có vai visible làm căn cứ")

            x, y, w, h = map(float, p["bbox"])
            center = (x + w / 2, y + h / 2)
            for child_seat in seats:
                bx, by, bw, bh = map(float, child_seat["bbox"])
                if bx <= center[0] <= bx + bw and by <= center[1] <= by + bh:
                    seat_cs = child_seat.get("attributes", {}).get("seat")
                    if seat_cs and at.get("seat") and seat_cs != at["seat"]:
                        flag("oms", img, f"ann={child_seat['id']};{p['id']}", "ghe_tre_lech", "tb", "Bài 1",
                             f"Person nằm trong box child_seat seat={seat_cs} nhưng được gán {at['seat']}")
        for cs in seats:
            seat_cs = cs.get("attributes", {}).get("seat")
            if seat_cs not in children_by_seat:
                flag("oms", img, f"ann={cs['id']}", "ghe_tre_khong_tre", "thap", "Bài 1",
                     f"Child_seat ở {seat_cs} chưa có person age=child cùng ghế; cần xem ảnh")

def tuychon_bai3_vi_tri(L):
    """(+) điểm ngoài hộp mặt; skeleton nhảy > 10% bề rộng mặt giữa hai frame;
    thứ tự dọc mắt < mũi < miệng (mức thấp: mặt ngửa với camera táp-lô là hợp lệ)."""
    for clip, rows in L["frames"].items():
        row_by_frame = {int(r["frame"]): r for r in rows}
        frames = sorted(row_by_frame)
        width = {f: float(row_by_frame[f]["face_x2"]) - float(row_by_frame[f]["face_x1"]) for f in frames}
        ngoai, nhay, thu_tu = [], [], []
        toa_do = defaultdict(dict)
        for f in frames:
            row = row_by_frame[f]
            x1, y1, x2, y2 = (float(row[k]) for k in ("face_x1", "face_y1", "face_x2", "face_y2"))
            pts = L["diem"].get((clip, f), [])
            for p in pts:
                if p["x"] == "" or p["y"] == "" or p["outside"] == "1":
                    continue
                pid, x, y = int(p["point_id"]), float(p["x"]), float(p["y"])
                if not (x1 <= x <= x2 and y1 <= y <= y2):
                    ngoai.append(f)
                if p["occluded"] == "0":
                    toa_do[pid][f] = (x, y)
            eye_y = [float(p["y"]) for p in pts if 14 <= int(p["point_id"]) <= 29 and p["y"] != "" and p["outside"] == "0" and p["occluded"] == "0"]
            nose_y = [float(p["y"]) for p in pts if 10 <= int(p["point_id"]) <= 13 and p["y"] != "" and p["outside"] == "0" and p["occluded"] == "0"]
            mouth_y = [float(p["y"]) for p in pts if 30 <= int(p["point_id"]) <= 49 and p["y"] != "" and p["outside"] == "0" and p["occluded"] == "0"]
            if eye_y and nose_y and mouth_y:
                if not (statistics.mean(eye_y) < statistics.mean(nose_y) < statistics.mean(mouth_y)):
                    thu_tu.append(f)
        for points in toa_do.values():
            for f1, f2 in zip(frames, frames[1:]):
                if f2 == f1 + 1 and f1 in points and f2 in points and math.hypot(points[f2][0] - points[f1][0], points[f2][1] - points[f1][1]) > 0.10 * min(width[f1], width[f2]):
                    nhay.append(f2)
        for rule, frame_list, desc in (("diem_ngoai_hop", ngoai, "landmark nằm ngoài box mặt"),
                                       ("nhay_diem", nhay, "landmark nhảy >10% bề rộng mặt giữa frame liền kề"),
                                       ("thu_tu_doc", thu_tu, "thứ tự y trung bình mắt–mũi–miệng cần xem lại")):
            for a, b in gop_frame(frame_list):
                flag("dms", clip, f"{a}-{b}", rule, "thap", "Bài 3", desc)

# =====================================================================
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lo"); ap.add_argument("--out", default="report.csv")
    a = ap.parse_args()
    L = nap_lo(a.lo)
    for fn in (hoso_danh_tinh_co_ban, dms_bang_su_kien, oms_bai1_co_ban,
               todo1_hoso_phieu, todo2_hoso_chia_tap_ma_tran, todo3_dms_su_kien_vs_frame, todo4_dms_ear,
               todo5_bai3_cau_truc, todo6_bai2_mat_na, todo7_bai4_pose,
               tuychon_danh_tinh_nang_cao, tuychon_dms_mar_kich_ban, tuychon_oms_nang_cao, tuychon_bai3_vi_tri):
        fn(L)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["phan", "doi_tuong", "vi_tri", "quy_tac", "muc", "bai", "chi_tiet"])
        w.writeheader(); w.writerows(FLAGS)
    c = Counter((x["phan"], x["quy_tac"]) for x in FLAGS)
    # Keep the console summary ASCII-safe on Windows terminals using legacy code pages.
    print(f"{len(FLAGS)} flags -> {a.out}")
    for (p, q), n in sorted(c.items()):
        print(f"  {p:5s} {q:22s} {n}")

if __name__ == "__main__":
    main()
