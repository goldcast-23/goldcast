"""GoldCast — تطبيق Flask يربط الواجهات بقاعدة البيانات gold.db (أسعار يومية).

التشغيل:
    pip install -r requirements.txt
    python db.py      # مرة واحدة لإنشاء قاعدة البيانات
    python app.py     # ثم افتح http://127.0.0.1:5000 (أو من الجوال على نفس الشبكة: http://<IP الجهاز>:5000)

السعر المباشر: ضع مفتاح GoldAPI.io في متغير البيئة GOLDAPI_KEY (اختياري، يوجد مصدر احتياطي مجاني).
"""
import csv
import datetime as dt
import io
import os
import sqlite3
from functools import wraps

from flask import (Flask, Response, flash, g, jsonify, redirect, render_template,
                   request, send_from_directory, session, url_for)
from markupsafe import Markup
from werkzeug.security import check_password_hash, generate_password_hash

import live
from i18n import LANGS, MONTHS, _, current_lang, tr_source
from db import DB_PATH, DEMO_USERS, retrain, sar_gram
from models import MAX_HORIZON, MODEL_INFO, GoldForecaster, add_trading_days

app = Flask(__name__)
app.secret_key = os.environ.get("GOLDCAST_SECRET", os.urandom(24))

DISCLAIMER = "لأغراض تعليمية وليست نصيحة استثمارية"

# فريق العمل: حساباتهم تُنشأ تلقائياً عند تشغيل الخادم
# قائد الفريق بصلاحية مدير، وبقية الأعضاء بصلاحية مستخدم
# كلمة المرور من متغير البيئة TEAM_PASSWORD حتى لا تُكتب داخل الكود
TEAM_NAME = "البقاء للأقوى"
# مدراء النظام: قائد الفريق والدكتور المشرف فقط (كلمة المرور من ADMIN_PASSWORD)
DOCTOR_ACCOUNTS = [
    ("عبدالعزيز فهد أحمد", "abdulaziz@goldcast.sa"),
    ("د. عبدالله معيض الغامدي", "doctor@goldcast.sa"),
]
TEAM = [
    ("عبدالعزيز فهد أحمد", "abdulaziz@goldcast.sa", "قائد الفريق", "admin"),
    ("رفا ناصر الحارثي", "rafa@goldcast.sa", "", "user"),
    ("ولاء حسن المالكي", "walaa@goldcast.sa", "", "user"),
    ("فجر فهد أحمد", "fajr@goldcast.sa", "", "user"),
    ("ليلى سعيد المالكي", "layla@goldcast.sa", "", "user"),
]
MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
             "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


# ---------- قاعدة البيانات ----------
def get_db():
    if "db" not in g:
        con = sqlite3.connect(DB_PATH)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        g.db = con
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    con = g.pop("db", None)
    if con is not None:
        con.close()


def price_series(con):
    rows = con.execute("SELECT price_date, price_usd_oz FROM gold_prices ORDER BY price_date").fetchall()
    return [r["price_date"] for r in rows], [r["price_usd_oz"] for r in rows]


def models_by_accuracy(con):
    return con.execute("SELECT * FROM models ORDER BY mape").fetchall()


# النماذج المدرَّبة تُحفظ في الذاكرة ولا يُعاد تدريبها إلا إذا تغيرت البيانات
_fitted = {}


def fitted_model(name, dates, prices):
    key = (name, len(prices), dates[-1], prices[-1])
    if key not in _fitted:
        if len(_fitted) > 20:
            _fitted.clear()
        _fitted[key] = GoldForecaster(name).fit(prices)
    return _fitted[key]


def price_on_or_before(dates, prices, day):
    """آخر سعر في يوم التداول day أو قبله."""
    for d, p in zip(reversed(dates), reversed(prices)):
        if d <= day:
            return p
    return prices[0]


# ---------- الصلاحيات ----------
def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*a, **kw)
    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*a, **kw):
        if session.get("role") != "admin":
            flash(_("هذه الصفحة للمدير فقط."), "error")
            return redirect(url_for("dashboard"))
        return view(*a, **kw)
    return wrapped


@app.context_processor
def inject_globals():
    lang = current_lang()
    return {"disclaimer": _(DISCLAIMER), "me_name": session.get("full_name"), "me_role": session.get("role"),
            "team": TEAM, "team_name": TEAM_NAME, "registration_open": registration_open(),
            "lang": lang, "dir": "rtl" if lang == "ar" else "ltr", "_": _, "tr_source": tr_source}


# ---------- اختيار اللغة (زر صغير في زاوية الصفحة) ----------
@app.route("/lang/<code>")
def set_lang(code):
    if code in LANGS:
        session["lang"] = code
    nxt = request.referrer or url_for("dashboard")
    # الرجوع لنفس الصفحة فقط إن كانت من موقعنا
    if not nxt.startswith(request.host_url):
        nxt = url_for("dashboard")
    return redirect(nxt)


# ---------- رسم بياني SVG (بدون مكتبات خارجية) ----------
def svg_chart(labels, actual, forecast=None, width=900, height=380, fill=False):
    """actual: قائمة أسعار لكل label (أو None)، forecast: قائمة مثلها للمتوقع."""
    forecast = forecast or [None] * len(labels)
    vals = [v for v in actual + forecast if v is not None]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.08 or 1
    lo, hi = lo - pad, hi + pad
    L, R, T, B = 70, 20, 15, 40
    n = len(labels)

    def x(i):
        return L + (width - L - R) * i / max(n - 1, 1)

    def y(v):
        return T + (height - T - B) * (1 - (v - lo) / (hi - lo))

    parts = [f'<svg viewBox="0 0 {width} {height}" class="chart" direction="ltr" xmlns="http://www.w3.org/2000/svg">']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        parts.append(f'<line x1="{L}" x2="{width - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="grid"/>')
        parts.append(f'<text x="{L - 8}" y="{y(v) + 4:.1f}" class="axis" text-anchor="end">${v:,.0f}</text>')
    step = max(1, n // 7)
    for i in range(0, n, step):
        parts.append(f'<text x="{x(i):.1f}" y="{height - 12}" class="axis" text-anchor="middle">{labels[i]}</text>')

    def path(series):
        pts = [(x(i), y(v)) for i, v in enumerate(series) if v is not None]
        return pts, " ".join(("M" if j == 0 else "L") + f"{px:.1f},{py:.1f}" for j, (px, py) in enumerate(pts))

    pts, d = path(actual)
    if fill and pts:
        parts.append(f'<path d="{d} L{pts[-1][0]:.1f},{height - B} L{pts[0][0]:.1f},{height - B} Z" class="area"/>')
    parts.append(f'<path d="{d}" class="line-actual"/>')
    fpts, fd = path(forecast)
    if fpts:
        parts.append(f'<path d="{fd}" class="line-forecast"/>')
        for px, py in fpts[1:]:
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.5" class="dot-forecast"/>')
    parts.append("</svg>")
    return Markup("".join(parts))


# ---------- تسجيل الدخول والحساب ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        u = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if u and check_password_hash(u["password_hash"], pw):
            lang = session.get("lang")
            session.clear()
            if lang:
                session["lang"] = lang
            session.update(user_id=u["user_id"], full_name=u["full_name"], role=u["role"])
            con = get_db()
            con.execute("UPDATE users SET last_login=datetime('now', '+3 hours') WHERE user_id=?", (u["user_id"],))
            con.commit()
            return redirect(url_for("dashboard"))
        flash(_("البريد الإلكتروني أو كلمة المرور غير صحيحة."), "error")
    return render_template("login.html")


def registration_open():
    """التسجيل مفتوح للجميع افتراضياً. لإقفاله: متغير البيئة REGISTRATION=closed في Render."""
    return os.environ.get("REGISTRATION", "open").lower() != "closed"


@app.route("/register", methods=["GET", "POST"])
def register():
    if not registration_open():
        flash(_("التسجيل مغلق حالياً."), "error")
        return redirect(url_for("login"))
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        if not name or "@" not in email:
            flash(_("أدخل الاسم وبريداً إلكترونياً صحيحاً."), "error")
        elif len(pw) < 6:
            flash(_("كلمة المرور يجب أن تكون 6 أحرف على الأقل."), "error")
        else:
            con = get_db()
            try:
                con.execute("INSERT INTO users (full_name, email, password_hash, role) VALUES (?,?,?, 'user')",
                            (name, email, generate_password_hash(pw)))
                con.commit()
                flash(_("تم إنشاء الحساب بنجاح، سجّل دخولك الآن."), "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash(_("هذا البريد مسجّل مسبقاً."), "error")
    return render_template("register.html")


@app.route("/logout")
def logout():
    lang = session.get("lang")
    session.clear()
    if lang:
        session["lang"] = lang
    return redirect(url_for("login"))


# ---------- لوحة التحكم ----------
@app.route("/")
@login_required
def dashboard():
    con = get_db()
    dates, prices = price_series(con)
    last, prev = prices[-1], prices[-2]
    last_d = dt.date.fromisoformat(dates[-1])
    month_ago = price_on_or_before(dates, prices, (last_d - dt.timedelta(days=30)).isoformat())
    year_ago = price_on_or_before(dates, prices, (last_d - dt.timedelta(days=365)).isoformat())
    ranked = models_by_accuracy(con)
    best_ml = next(m for m in ranked if not m["is_baseline"])
    naive = next(m for m in ranked if m["is_baseline"])
    best_fc = fitted_model(best_ml["model_name"], dates, prices).forecast(prices, 1)[0]
    recent = con.execute(
        "SELECT p.created_at, p.target_date, p.predicted_usd, m.display_name FROM predictions p "
        "JOIN models m ON m.model_id=p.model_id WHERE p.user_id=? ORDER BY p.created_at DESC, p.target_date LIMIT 5",
        (session["user_id"],)).fetchall()
    n = 180  # آخر 180 يوم تداول ≈ 9 أشهر
    return render_template(
        "dashboard.html", last_date=dates[-1], last=last, last_sar=sar_gram(last),
        dchange=(last / prev - 1) * 100, mchange=(last / month_ago - 1) * 100,
        ychange=(last / year_ago - 1) * 100,
        chart=svg_chart(dates[-n:], prices[-n:], fill=True), chart_days=n,
        next_day=add_trading_days(dates[-1], 1), best_ml=best_ml, best_fc=best_fc,
        naive=naive, naive_fc=last, recent=recent)


# ---------- التنبؤ ----------
@app.route("/forecast", methods=["GET", "POST"])
@login_required
def forecast():
    con = get_db()
    ranked = models_by_accuracy(con)
    naive = next(m for m in ranked if m["is_baseline"])
    result = None
    if request.method == "POST":
        try:
            model_id = int(request.form["model_id"])
            horizon = int(request.form["horizon"])
            if not 1 <= horizon <= MAX_HORIZON:
                raise ValueError
            m = con.execute("SELECT * FROM models WHERE model_id=?", (model_id,)).fetchone()
            if m is None:
                raise ValueError
        except (KeyError, ValueError):
            flash(_("اختر نموذجاً صحيحاً وعدد أيام تداول بين 1 و{n}.", n=MAX_HORIZON), "error")
        else:
            dates, prices = price_series(con)
            fc = fitted_model(m["model_name"], dates, prices).forecast(prices, horizon)
            targets = [add_trading_days(dates[-1], k) for k in range(1, horizon + 1)]
            for t, v in zip(targets, fc):
                con.execute("INSERT INTO predictions (user_id, model_id, base_date, target_date, predicted_usd)"
                            " VALUES (?,?,?,?,?)", (session["user_id"], model_id, dates[-1], t, v))
            con.commit()
            hist_n = 60
            labels = dates[-hist_n:] + targets
            actual = prices[-hist_n:] + [None] * horizon
            fcl = [None] * (hist_n - 1) + [prices[-1]] + fc
            result = {"model": m, "base_date": dates[-1],
                      "rows": [(t, v, sar_gram(v)) for t, v in zip(targets, fc)],
                      "chart": svg_chart(labels, actual, fcl), "naive_value": prices[-1],
                      "beats_naive": m["is_baseline"] == 0 and m["mape"] < naive["mape"]}
            flash(_("تم حفظ التنبؤ في سجلك."), "success")
    return render_template("forecast.html", models=ranked, naive=naive, result=result, max_h=MAX_HORIZON,
                           selected=request.form.get("model_id", type=int), horizon=request.form.get("horizon", 5))


# ---------- بيانات الأسعار ----------
@app.route("/data")
@login_required
def data():
    con = get_db()
    years = [r[0] for r in con.execute("SELECT DISTINCT substr(price_date,1,4) FROM gold_prices ORDER BY 1 DESC")]
    year = request.args.get("year", years[0])
    if year not in years:
        year = years[0]
    months = [r[0] for r in con.execute(
        "SELECT DISTINCT substr(price_date,6,2) FROM gold_prices WHERE substr(price_date,1,4)=? ORDER BY 1", (year,))]
    month = request.args.get("month")
    if month is None and "year" not in request.args:
        month = months[-1]          # الافتراضي: أحدث شهر
    if month not in months:
        month = ""                  # "" = السنة كاملة
    prefix = f"{year}-{month}" if month else year
    rows = con.execute(
        "SELECT g.*, u.full_name AS added_by_name FROM gold_prices g LEFT JOIN users u ON u.user_id=g.added_by "
        "WHERE g.price_date LIKE ? ORDER BY g.price_date DESC", (prefix + "%",)).fetchall()
    vals = [r["price_usd_oz"] for r in rows]
    stats = {"min": min(vals), "max": max(vals), "avg": sum(vals) / len(vals), "n": len(vals)} if vals else None
    months_names = MONTHS[current_lang()]
    period = f"{months_names[int(month) - 1]} {year}" if month else year
    return render_template("data.html", years=years, year=year, months=months, month=month,
                           months_ar=months_names, rows=rows, stats=stats, period=period)


@app.route("/data/export.csv")
@login_required
def export_csv():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["date", "price_usd_oz", "price_sar_gram", "source"])
    for r in get_db().execute("SELECT price_date, price_usd_oz, price_sar_gram, source "
                              "FROM gold_prices ORDER BY price_date"):
        w.writerow(list(r))
    return Response("﻿" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=gold_prices_daily.csv"})


# ---------- سجل التنبؤات ----------
@app.route("/history")
@login_required
def history():
    con = get_db()
    last = con.execute("SELECT MAX(price_date) FROM gold_prices").fetchone()[0]
    rows = con.execute(
        "SELECT p.*, m.display_name, m.is_baseline, g.price_usd_oz AS actual FROM predictions p "
        "JOIN models m ON m.model_id = p.model_id "
        "LEFT JOIN gold_prices g ON g.price_date = p.target_date "
        "WHERE p.user_id = ? ORDER BY p.created_at DESC, p.target_date", (session["user_id"],)).fetchall()
    return render_template("history.html", rows=rows, last_date=last)


# ---------- السعر المباشر (API) ----------
_backfilled = {"done": False}


def setup_accounts(con):
    """حسابات الدكتور وفريق العمل.

    - المدراء (قائد الفريق والدكتور): كلمة المرور من ADMIN_PASSWORD.
    - بقية فريق العمل: كلمة المرور من TEAM_PASSWORD (صلاحية مستخدم).
    - الحسابات الوهمية التجريبية تُحذف مع تنبؤاتها.
    - الحسابات التي يسجّلها الناس بأنفسهم لا تتأثر.
    - تُطبَّق عند كل تشغيل، لأن ملفات الخادم تعود لنسختها الأصلية بعد كل نشر.
    """
    def upsert(name, email, pw, role):
        h = generate_password_hash(pw)
        con.execute("INSERT OR IGNORE INTO users (full_name, email, password_hash, role) VALUES (?,?,?,?)",
                    (name, email, h, role))
        con.execute("UPDATE users SET full_name=?, password_hash=?, role=? WHERE email=?", (name, h, role, email))

    keep = set()
    admin_pw = os.environ.get("ADMIN_PASSWORD")
    if admin_pw:
        for name, email in DOCTOR_ACCOUNTS:
            upsert(name, email, admin_pw, "admin")
            keep.add(email)
    team_pw = os.environ.get("TEAM_PASSWORD")
    if team_pw:
        for name, email, _, role in TEAM:
            if role == "user":          # قائد الفريق حسابه مع المدراء (ADMIN_PASSWORD)
                upsert(name, email, team_pw, role)
                keep.add(email)
    # الحسابات الوهمية التجريبية (سارة، خالد، ...) تُحذف مع تنبؤاتها، فلا يظهر للمدير إلا الأشخاص الحقيقيون
    for _, email, *_ in DEMO_USERS:
        if email in keep:
            continue
        row = con.execute("SELECT user_id FROM users WHERE email=?", (email,)).fetchone()
        if row is None:
            continue
        con.execute("UPDATE gold_prices SET added_by=NULL WHERE added_by=?", (row[0],))
        con.execute("DELETE FROM predictions WHERE user_id=?", (row[0],))
        con.execute("DELETE FROM users WHERE user_id=?", (row[0],))
    con.commit()


@app.before_request
def backfill_once():
    """عند أول طلب بعد تشغيل الخادم: طبّق كلمة مرور المدير من الإعدادات، واملأ الأيام الناقصة."""
    if not _backfilled["done"]:
        _backfilled["done"] = True
        # أسماء النماذج المعروضة (عربي + إنجليزي) من models.py
        con = get_db()
        for name, info in MODEL_INFO.items():
            con.execute("INSERT OR IGNORE INTO models (model_name, display_name, algorithm, is_baseline) "
                        "VALUES (?,?,?,?)", (name, info["display"], info["algorithm"], info["baseline"]))
            con.execute("UPDATE models SET display_name=?, algorithm=? WHERE model_name=?",
                        (info["display"], info["algorithm"], name))
        con.commit()
        # نموذج جديد بلا تقييم بعد (مثل النموذج المدموج) → احسب دقته على آخر 60 يوم تداول
        if con.execute("SELECT COUNT(*) FROM models WHERE mape IS NULL").fetchone()[0]:
            retrain(con)
        # عمود «آخر دخول» (يُضاف لقاعدة البيانات القديمة إن لم يكن موجوداً)
        cols = [r[1] for r in con.execute("PRAGMA table_info(users)")]
        if "last_login" not in cols:
            con.execute("ALTER TABLE users ADD COLUMN last_login TEXT")
            con.commit()
        setup_accounts(con)
        try:
            if live.backfill(get_db(), sar_gram):
                _fitted.clear()
        except Exception:
            pass


@app.route("/api/live")
def api_live():
    """السعر اللحظي بصيغة JSON — تستخدمه لوحة التحكم، ويصلح لاحقاً لتطبيق جوال."""
    d = live.fetch_live()
    if d is None:
        return jsonify({"ok": False, "error": "تعذّر الوصول لمصدر السعر المباشر"}), 503
    con = get_db()
    live.save_today(con, d, sar_gram)
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    prev = con.execute("SELECT price_date, price_usd_oz FROM gold_prices WHERE price_date < ? "
                       "ORDER BY price_date DESC LIMIT 1", (today,)).fetchone()
    change = (d["price"] / prev["price_usd_oz"] - 1) * 100 if prev else None
    return jsonify({"ok": True, "price_usd_oz": d["price"], "price_sar_gram": sar_gram(d["price"]),
                    "change_pct": round(change, 3) if change is not None else None,
                    "prev_date": prev["price_date"] if prev else None,
                    "source": d["source"], "fetched_at": d["fetched_at"]})


@app.route("/api/history")
def api_history():
    """الأسعار اليومية التاريخية: /api/history?days=365 (الحد الأقصى كل البيانات)."""
    days = request.args.get("days", 365, type=int)
    rows = get_db().execute("SELECT price_date, price_usd_oz FROM gold_prices ORDER BY price_date DESC LIMIT ?",
                            (max(1, days),)).fetchall()
    return jsonify([{"date": r["price_date"], "price_usd_oz": r["price_usd_oz"]} for r in reversed(rows)])


# ---------- تطبيق ويب قابل للتثبيت على الجوال (PWA) ----------
@app.route("/manifest.webmanifest")
def manifest():
    return send_from_directory(app.static_folder, "manifest.webmanifest", mimetype="application/manifest+json")


@app.route("/sw.js")
def service_worker():
    resp = send_from_directory(app.static_folder, "sw.js", mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


# ---------- لوحة الإدارة ----------
def parse_date(s):
    return dt.date.fromisoformat(s.strip()[:10])


@app.route("/admin", methods=["GET", "POST"])
@admin_required
def admin():
    con = get_db()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "price":
            try:
                day = parse_date(request.form["date"])
                usd = float(request.form["price_usd"])
                if usd <= 0:
                    raise ValueError
                if day.weekday() >= 5:
                    raise TypeError
                con.execute("INSERT INTO gold_prices (price_date, price_usd_oz, price_sar_gram, source, added_by) "
                            "VALUES (?,?,?,?,?) ON CONFLICT(price_date) DO UPDATE SET "
                            "price_usd_oz=excluded.price_usd_oz, price_sar_gram=excluded.price_sar_gram, "
                            "source=excluded.source, added_by=excluded.added_by",
                            (day.isoformat(), usd, sar_gram(usd), "إدخال يدوي", session["user_id"]))
                con.commit()
                flash(_("تم حفظ سعر {d}. اضغط «إعادة التدريب» لتحديث دقة النماذج.", d=day.isoformat()), "success")
            except TypeError:
                flash(_("السبت والأحد ليسا أيام تداول، أدخل سعر يوم عمل."), "error")
            except (KeyError, ValueError):
                flash(_("أدخل تاريخاً وسعراً موجباً صحيحاً."), "error")
        elif action == "import":
            f = request.files.get("csv_file")
            try:
                text = f.read().decode("utf-8-sig")
                n = skipped = 0
                reader = csv.DictReader(io.StringIO(text))
                cols = set(reader.fieldnames or [])
                if not ({"date", "price_date"} & cols) or not ({"price_usd_oz", "close_usd_per_troy_oz", "price_usd"} & cols):
                    raise ValueError("missing columns")
                for row in reader:
                    raw = row.get("price_usd_oz") or row.get("close_usd_per_troy_oz") or row.get("price_usd")
                    if not raw or not raw.strip():
                        skipped += 1          # يوم بلا سعر (عطلة)
                        continue
                    try:
                        day = parse_date(row.get("date") or row.get("price_date"))
                        usd = float(raw)
                    except (TypeError, ValueError):
                        skipped += 1          # سطر غير صالح (تاريخ أو رقم خاطئ) يُتجاوز بدل إيقاف الاستيراد
                        continue
                    if day.weekday() >= 5 or usd <= 0:
                        skipped += 1          # عطلة نهاية أسبوع أو قيمة غير صالحة
                        continue
                    con.execute("INSERT INTO gold_prices (price_date, price_usd_oz, price_sar_gram, source, added_by) "
                                "VALUES (?,?,?,?,?) ON CONFLICT(price_date) DO UPDATE SET "
                                "price_usd_oz=excluded.price_usd_oz, price_sar_gram=excluded.price_sar_gram",
                                (day.isoformat(), round(usd, 2), sar_gram(usd), "استيراد CSV", session["user_id"]))
                    n += 1
                con.commit()
                flash(_("تم استيراد {n} سجلاً يومياً", n=n) + (_("، وتُخطّي {n} صفاً (عطل أو قيم فارغة).", n=skipped) if skipped else "."),
                      "success")
            except Exception:
                con.rollback()
                flash(_("تعذّر قراءة الملف. يجب أن يحتوي عمودي date و price_usd_oz."), "error")
        elif action == "retrain":
            retrain(con)
            _fitted.clear()
            flash(_("تمت إعادة التدريب وتحديث دقة النماذج."), "success")
        return redirect(url_for("admin"))

    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("users", "gold_prices", "models", "predictions")}
    users = con.execute("SELECT u.*, COUNT(p.prediction_id) AS n FROM users u "
                        "LEFT JOIN predictions p ON p.user_id=u.user_id GROUP BY u.user_id "
                        "ORDER BY u.last_login IS NULL, u.last_login DESC, u.user_id").fetchall()
    return render_template("admin.html", counts=counts, models=models_by_accuracy(con), users=users)


if __name__ == "__main__":
    if not os.path.exists(DB_PATH):
        print("قاعدة البيانات غير موجودة، شغّل أولاً: python db.py")
    else:
        # 0.0.0.0 يسمح بفتح التطبيق من الجوال على نفس شبكة الواي فاي
        app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
