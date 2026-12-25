import os, json, secrets, time
from datetime import date, datetime, timedelta, timezone
from flask import Flask, render_template as view, request, redirect, session, abort, flash
import sqlite3

app = Flask(__name__)
url = os.getenv("DATABASE_URL", "sqlite:///tiv.db").replace("postgres://", "postgresql://", 1)
app.config.update(SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=bool(os.getenv("RENDER")),
    PERMANENT_SESSION_LIFETIME=timedelta(hours=2))
PG = url.startswith("postgresql")

def q(sql, args=()):
    if PG:
        import psycopg2
        con = psycopg2.connect(url)
        sql = sql.replace("?", "%s")
    else:
        con = sqlite3.connect(url.replace("sqlite:///", "", 1))
    try:
        cur = con.cursor()
        cur.execute(sql, args)
        res = cur.fetchone() if cur.description else None
        con.commit()
        return res
    finally:
        con.close()

def init_db():
    q("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)")

init_db()

def get(k, d):
    r = q("SELECT v FROM kv WHERE k=?", (k,))
    return json.loads(r[0]) if r else d

def put(k, v):
    q("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, json.dumps(v, ensure_ascii=False)))
def init_db():
    q("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)")

VN = timezone(timedelta(hours=7))
LABELS = dict(giamTruBanThan="Giảm trừ bản thân", giamTruPhuThuoc="Giảm trừ người phụ thuộc", mucThamChieu="Mức tham chiếu BHXH",
    vung2026="Lương tối thiểu 2026 (vùng I–IV)", vung2027="Lương tối thiểu 2027 (vùng I–IV)", bacThue="Mốc bậc thuế",
    thueSuat="Thuế suất % (5 bậc)", bacDien="Mốc bậc điện (kWh)", giaDien="Giá điện 5 bậc", vatDien="VAT điện %",
    truocBaHN="Trước bạ Hà Nội %", truocBaKhac="Trước bạ nơi khác %", bienSoLon="Biển số HN, TP.HCM", bienSoKhac="Biển số tỉnh khác",
    dangKiem="Đăng kiểm", duongBo="Phí đường bộ 1 năm", baoHiem="Bảo hiểm TNDS 1 năm")

def defaults():
    return dict(giamTruBanThan=15500000, giamTruPhuThuoc=6200000, mucThamChieu=2530000,
        vung2026=[5310000,4730000,4140000,3700000], vung2027=[5700000,5080000,4450000,4040000],
        bacThue=[10000000,30000000,60000000,100000000], thueSuat=[5,10,20,30,35], bacDien=[100,200,400,700],
        giaDien=[1901,2289,2894,3456,3844], vatDien=10 if datetime.now(VN).year >= 2027 else 8,
        truocBaHN=12, truocBaKhac=10, bienSoLon=14000000, bienSoKhac=140000, dangKiem=340000, duongBo=1560000, baoHiem=480700)

HOL = [["2027-01-01","Tết Dương lịch","Nghỉ 1/1"],["2027-02-06","Tết Đinh Mùi","Nghỉ 4–10/2"],["2027-04-16","Giỗ Tổ Hùng Vương","10/3 âm lịch"],
 ["2027-04-30","Ngày Giải phóng miền Nam","30/4"],["2027-05-01","Quốc tế Lao động","1/5"],["2027-07-27","Ngày Thương binh, Liệt sĩ","27/7"],
 ["2027-09-02","Quốc khánh","Nghỉ 2–5/9"],["2027-11-24","Ngày Văn hóa Việt Nam","24/11"]]

def log(msg):
    put("log", ([datetime.now(VN).strftime("%d/%m/%Y %H:%M") + " · " + msg] + get("log", []))[:30])

@app.route("/")
def home():4
    init_db()
    put("views", get("views", 0) + 1)
    return view("index.html", cfg={**defaults(), **get("config", {})}, hol=get("holidays", HOL), note=get("notice", ""))

fails = {}
@app.before_request
def csrf():
    session.setdefault("t", secrets.token_hex(16))
    if request.method == "POST" and request.form.get("t") != session["t"]:
        abort(400)

@app.route("/admin", methods=["GET", "POST"])
def admin():
    ip = request.remote_addr
    if not session.get("ok"):
        if request.method == "POST":
            n, at = fails.get(ip, (0, 0))
            if n >= 5 and time.time() - at < 600:
                flash("Sai quá nhiều lần, thử lại sau 10 phút.")
            else:
                pw = os.getenv("ADMIN_PASSWORD", "")
                if pw and secrets.compare_digest(request.form.get("pw", "").encode(), pw.encode()):
                    session.permanent = True; session["ok"] = True; fails.pop(ip, None)
                    return redirect("/admin")
                fails[ip] = (n + 1, time.time()); flash("Mật khẩu không đúng.")
        return view("admin.html", ok=False)
    if request.method == "POST":
        f, a = request.form, request.form.get("a")
        d, hol = defaults(), get("holidays", HOL)
        try:
            if a == "rates":
                out = {}
                for k, base in d.items():
                    s = f.get(k, "").strip()
                    if not s: continue
                    xs = [float(x) for x in s.split(",")]
                    if len(xs) != (len(base) if isinstance(base, list) else 1) or not all(0 <= x < 1e12 for x in xs): raise ValueError(LABELS[k])
                    if k.startswith("bac") and xs != sorted(xs): raise ValueError(LABELS[k])
                    out[k] = xs if isinstance(base, list) else xs[0]
                put("config", out); log("Sửa mức tính")
            elif a == "add":
                date.fromisoformat(f["d"])
                if not f["n"].strip(): raise ValueError("tên ngày lễ")
                put("holidays", sorted(hol + [[f["d"], f["n"].strip(), f.get("m", "").strip()]])); log("Thêm ngày lễ " + f["n"])
            elif a == "del":
                x = hol.pop(int(f["i"])); put("holidays", hol); log("Xóa ngày lễ " + x[1])
            elif a == "notice":
                put("notice", f.get("notice", "").strip()[:300]); log("Đổi thông báo")
            elif a == "out":
                session.clear(); return redirect("/admin")
            flash("Đã lưu.")
        except (ValueError, KeyError, IndexError) as e:
            flash(f"Chưa lưu, dữ liệu không hợp lệ: {e}")
        return redirect("/admin")
    return view("admin.html", ok=True, labels=LABELS, d=defaults(), c=get("config", {}), hol=get("holidays", HOL),
        note=get("notice", ""), views=get("views", 0), logs=get("log", []))

q("CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT NOT NULL)")
if __name__ == "__main__":
    app.run()
