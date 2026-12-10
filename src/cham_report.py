"""Chấm report QC trên lô luyện hoặc lô chấm, theo đúng loại lỗi và vị trí."""

import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

BAT_BUOC = "bat_buoc"
DIEM_CONG = "diem_cong"

# Tên loại lỗi trong đáp án được giữ riêng với mã quy tắc in trong report.
QUY_TAC = {
    "hoso": {
        "danh_tinh": {"ten_that", "gps", "gps_bay"},
        "danh_tinh_ten": {"ten_that"},
        "danh_tinh_gps": {"gps", "gps_bay"},
        "danh_tinh_ten_nang_cao": {"ten_that"},
        "danh_tinh_gps_nang_cao": {"gps", "gps_bay"},
        "danh_tinh_bien_so": {"bien_so"},
        "thieu_phieu": {"thieu_phieu", "synth_khong_phieu"},
        "phieu_khong_ton_tai": {"phieu_khong_ton_tai"},
        "phieu_sai_nguoi": {"phieu_sai_nguoi"},
        "phieu_khong_hop_le": {"phieu_da_rut", "phieu_thieu_muc", "tick_san"},
        "synth_trong_test": {"synth_trong_test"},
        "ro_ri_nguoi": {"ro_ri_nguoi"},
        "o_thieu": {"o_thieu"},
    },
    "dms": {
        "end_nho_hon_start": {"end_nho_hon_start"},
        "su_kien_qua_ngan": {"su_kien_qua_ngan"},
        "chong_lan": {"chong_lan"},
        "gia_tri_khong_hop_le": {"thieu_gia_tri"},
        "su_kien_vs_frame": {"ngap_lech", "nhan_mat_sai"},
        "frame_thieu_su_kien": {"nham_khong_su_kien", "ngap_lech"},
        "ear_vs_nhan": {"diem_mat_sai_loa", "nhan_mat_sai", "ear_thap_do_kinh"},
        "trung_point_id": {"trung_point_id"},
        "thieu_skeleton": {"thieu_skeleton"},
        "occ_va_out": {"occ_va_out", "khau_trang_outside"},
        "dao_trai_phai": {"dao_trai_phai"},
        "mar_vs_nhan": {"ngap_bo_sot", "noi_khong_phai_ngap"},
        "lech_kich_ban": {"lech_kich_ban"},
        "diem_ngoai_hop": {"diem_ngoai_hop"},
        "nhay_diem": {"nhay_diem"},
        "thu_tu_doc": {"mat_thap_hon_mui_hop_le"},
    },
    "oms": {
        "trung_ghe": {"trung_ghe", "be_tre_hop_le", "ghe_tre_co_tre_hop_le"},
        "tre_ghe_lai": {"tre_ghe_lai"},
        "thieu_thuoc_tinh": {"thieu_thuoc_tinh"},
        "thieu_mat_na": {"that_day_khong_mask"},
        "mat_na_phu_tay": {"mask_phu_tay", "tay_tren_day_hop_le"},
        "mat_na_trung": {"mask_trung"},
        "thieu_pose": {"thieu_pose"},
        "pose_occ_out": {"pose_occ_out"},
        "pose_thieu_scope": {"pose_thieu_scope", "scope_dung"},
        "pose_dao_lr": {"pose_dao_lr", "co_tay_bat_cheo_hop_le"},
        "belt_khong_can_cu": {"belt_doan", "che_nhung_thay_day_hop_le"},
        "ghe_tre_lech": {"ghe_tre_lech"},
        "ghe_tre_khong_tre": {"thieu_tre", "ghe_tre_trong_hop_le", "ghe_tre_co_tre_hop_le"},
        "seat_theo_hong": {"seat_theo_dau"},
    },
}

NHOM_DIEM_CONG = {
    "Danh tính nâng cao": {"bien_so"},
    "MAR và kịch bản": {"ngap_bo_sot", "noi_khong_phai_ngap", "lech_kich_ban"},
    "OMS nâng cao": {"belt_doan", "ghe_tre_lech", "seat_theo_dau", "thieu_tre",
                     "che_nhung_thay_day_hop_le", "ghe_tre_trong_hop_le"},
    "Vị trí Bài 3": {"diem_ngoai_hop", "nhay_diem", "mat_thap_hon_mui_hop_le"},
}
LOAI_DIEM_CONG = set().union(*NHOM_DIEM_CONG.values())
QUY_TAC_DIEM_CONG = {
    "danh_tinh_ten_nang_cao", "danh_tinh_gps_nang_cao", "danh_tinh_bien_so",
    "mar_vs_nhan", "lech_kich_ban", "belt_khong_can_cu", "ghe_tre_lech",
    "ghe_tre_khong_tre", "seat_theo_hong", "diem_ngoai_hop", "nhay_diem", "thu_tu_doc",
}
COT_REPORT = {"phan", "doi_tuong", "vi_tri", "quy_tac"}
COT_DOI_CHIEU = COT_REPORT | {"muc", "bai", "chi_tiet"}
COT_DAP_AN = {"ma", "phan", "doi_tuong", "vi_tri", "loai", "la_loi", "mo_ta"}
KHOANG = re.compile(r"(\d+)(?:\s*-\s*(\d+))?")
ANN = re.compile(r"ann=\d+(?:\s*;\s*\d+)*")


def pham_vi(dap_an):
    return dap_an.get("pham_vi") or (DIEM_CONG if dap_an["loai"] in LOAI_DIEM_CONG else BAT_BUOC)


def doc_bang(path, columns):
    """Đọc CSV thường hoặc UTF-8 BOM và báo lỗi theo đường dẫn/dòng."""
    path = Path(path)
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        fields = reader.fieldnames or ()
        missing = columns - set(fields)
        if missing:
            raise ValueError(f"{path}: thiếu cột {', '.join(sorted(missing))}")
        if len(set(fields)) != len(fields):
            raise ValueError(f"{path}: có tên cột trùng")
        rows = []
        for row in reader:
            location = f"{path}:{reader.line_num}"
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{location}: số cột không khớp header")
            row = {key: value.strip() for key, value in row.items()}
            if row["phan"] not in QUY_TAC or not row["doi_tuong"]:
                raise ValueError(f"{location}: cần phan hợp lệ và doi_tuong")
            if row["phan"] == "dms" and row["vi_tri"] and not KHOANG.fullmatch(row["vi_tri"]):
                raise ValueError(f"{location}: DMS cần frame hoặc khoảng a-b")
            if row["phan"] == "oms" and not ANN.fullmatch(row["vi_tri"]):
                raise ValueError(f"{location}: OMS cần ann=<id> hoặc ann=<id>;<id>")
            if "la_loi" in columns and (row["la_loi"] not in {"0", "1"}
                                        or pham_vi(row) not in {BAT_BUOC, DIEM_CONG}):
                raise ValueError(f"{location}: la_loi hoặc pham_vi không hợp lệ")
            if "quy_tac" in columns and not row["quy_tac"]:
                raise ValueError(f"{location}: thiếu quy_tac")
            rows.append(row)
    return rows


def khoang(value):
    if not value:
        return None
    match = KHOANG.fullmatch(value)
    start = int(match[1])
    end = int(match[2] or start)
    return min(start, end), max(start, end)


def ma_nhan(value):
    return {item.strip() for item in value[4:].split(";")}


def khop(co, dap_an):
    phan = co["phan"]
    if phan != dap_an["phan"] or dap_an["loai"] not in QUY_TAC[phan].get(co["quy_tac"], ()):
        return False
    if phan == "hoso":
        if dap_an["doi_tuong"] == "ma_tran":
            return co["doi_tuong"] == "ma_tran" and co["vi_tri"] == dap_an["vi_tri"]
        columns = co["vi_tri"].replace("+", " ").split()
        return (co["doi_tuong"] in dap_an["doi_tuong"].split(";")
                and dap_an["vi_tri"] in columns)
    if co["doi_tuong"] != dap_an["doi_tuong"]:
        return False
    if phan == "oms":
        return bool(ma_nhan(co["vi_tri"]) & ma_nhan(dap_an["vi_tri"]))
    a, b = khoang(co["vi_tri"]), khoang(dap_an["vi_tri"])
    if a is None or b is None:
        return a is None and b is None
    return a[0] <= b[1] + 3 and b[0] <= a[1] + 3


def ghep_mot_mot(candidates):
    """Tìm số cặp tối đa. Mỗi cờ và mỗi lỗi chỉ góp tối đa một điểm trúng."""
    assigned = {}

    def pair(flag, visited):
        for truth in candidates[flag]:
            if truth in visited:
                continue
            visited.add(truth)
            if truth not in assigned or pair(assigned[truth], visited):
                assigned[truth] = flag
                return True
        return False

    for index in sorted(range(len(candidates)), key=lambda i: len(candidates[i])):
        pair(index, set())
    return {flag: truth for truth, flag in assigned.items()}


def ti_le(tu, mau):
    return tu / mau if mau else 0.0


def diem_script(recall, precision):
    recall_points = next((points for threshold, points in ((0.85, 25), (0.70, 18), (0.50, 10))
                          if recall >= threshold), 0)
    precision_points = next((points for threshold, points in ((0.75, 15), (0.60, 10), (0.40, 5))
                             if precision >= threshold), 0)
    return recall_points + precision_points


def cham(co, dap_an):
    loi = sorted((row for row in dap_an if row["la_loi"] == "1"), key=lambda row: pham_vi(row) == DIEM_CONG)
    bay = [row for row in dap_an if row["la_loi"] == "0"]
    candidates = [[i for i, row in enumerate(loi) if khop(flag, row)] for flag in co]
    pairs = ghep_mot_mot(candidates)
    bat = set(pairs.values())
    tong_loi = Counter(pham_vi(row) for row in loi)
    dung = Counter(pham_vi(loi[index]) for index in bat)
    nham = Counter()
    nham_bay = defaultdict(int)
    nham_khac = Counter()
    trung = 0
    for i, flag in enumerate(co):
        if i in pairs:
            continue
        if candidates[i]:
            # Nhiều clip có thể trỏ tới cùng một phiếu. Chỉ một cờ nhận điểm cho phiếu đó.
            trung += 1
            continue
        traps = [row for row in bay if khop(flag, row)]
        is_bonus = flag["quy_tac"] in QUY_TAC_DIEM_CONG and flag["quy_tac"] in QUY_TAC[flag["phan"]]
        scope = DIEM_CONG if is_bonus else BAT_BUOC
        nham[scope] += 1
        if traps:
            for row in traps:
                nham_bay[row["ma"]] += 1
        else:
            nham_khac[flag["phan"], flag["quy_tac"]] += 1
    return loi, bay, bat, tong_loi, dung, nham, nham_bay, nham_khac, trung


def in_ket_qua(co, dap_an):
    loi, bay, bat, tong_loi, dung, nham, nham_bay, nham_khac, trung = cham(co, dap_an)
    total = len(bat)
    print(f"Cờ: {len(co)} | trúng riêng biệt: {total} | trùng: {trung} | cờ nhầm: {sum(nham.values())}")
    for scope, title in ((BAT_BUOC, "Bắt buộc"), (DIEM_CONG, "Điểm cộng")):
        precision = ti_le(dung[scope], dung[scope] + nham[scope])
        recall = ti_le(dung[scope], tong_loi[scope])
        print(f"{title}: precision {precision:.1%}, recall {recall:.1%} ({dung[scope]}/{tong_loi[scope]})")
        if scope == BAT_BUOC:
            print(f"Điểm script bắt buộc: {diem_script(recall, precision)}/40")
    by_kind = defaultdict(lambda: [0, 0])
    for index, row in enumerate(loi):
        count = by_kind[pham_vi(row), row["phan"], row["loai"]]
        count[0] += index in bat
        count[1] += 1
    print("\nRecall theo loại lỗi:")
    for (scope, part, kind), (matched, actual) in sorted(by_kind.items()):
        print(f"  {scope} {part} {kind}: {matched}/{actual}")
    print("\nLỗi bỏ lọt:")
    for index, row in enumerate(loi):
        if index not in bat:
            print(f"  {row['ma']} {row['phan']} {row['doi_tuong'][:40]} {row['vi_tri']}  {row['mo_ta']}")
    print("\nCa hợp lệ bị cờ nhầm:")
    for row in bay:
        if row["ma"] in nham_bay:
            print(f"  {row['ma']}: {row['mo_ta']} ({nham_bay[row['ma']]} cờ)")
    print(f"Cờ không khớp đáp án nào: {sum(nham_khac.values())}")
    for (part, rule), count in nham_khac.most_common(12):
        print(f"  {part} {rule}: {count}")


def doi_chieu_report(tai_tao, da_nop):
    """So nội dung các cột report chính thức, kể cả số lần lặp của mỗi dòng."""
    columns = sorted(COT_DOI_CHIEU)
    generated = Counter(tuple(row[column] for column in columns) for row in tai_tao)
    submitted = Counter(tuple(row[column] for column in columns) for row in da_nop)
    return sum((generated - submitted).values()), sum((submitted - generated).values())


def main():
    # The checker prints Vietnamese labels; use UTF-8 instead of the Windows legacy code page.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report")
    parser.add_argument("dap_an")
    parser.add_argument("--submitted", help="Report nộp để đối chiếu. Điểm luôn lấy từ report ở đối số đầu.")
    args = parser.parse_args()
    try:
        columns = COT_DOI_CHIEU if args.submitted else COT_REPORT
        if args.submitted and Path(args.report).resolve() == Path(args.submitted).resolve():
            raise ValueError("cần hai tệp riêng cho report tái tạo và report nộp")
        co = doc_bang(args.report, columns)
        dap_an = doc_bang(args.dap_an, COT_DAP_AN)
        if len({row["ma"] for row in dap_an}) != len(dap_an):
            raise ValueError("đáp án có mã lỗi trùng")
        if args.submitted:
            print("Nguồn tính điểm: report tái tạo ở đối số đầu.")
            try:
                nop = doc_bang(args.submitted, COT_DOI_CHIEU)
            except (OSError, ValueError, csv.Error) as error:
                print(f"Cảnh báo: không đọc được report nộp để đối chiếu ({error}).")
            else:
                thieu, them = doi_chieu_report(co, nop)
                if thieu or them:
                    print(f"Cảnh báo: report nộp khác report tái tạo ({thieu} dòng thiếu, {them} dòng thêm hoặc đổi).")
                else:
                    print("Đối chiếu: report nộp khớp report tái tạo.")
        in_ket_qua(co, dap_an)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"Lỗi: {error}\n")


if __name__ == "__main__":
    main()
