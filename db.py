"""ينشئ قاعدة البيانات gold.db من schema.sql ويعبئها.

- أسعار الذهب: يومية حقيقية من data/gold_prices_daily.csv (أيام التداول فقط، 1968–2026).
- النماذج: دقتها محسوبة فعلياً على آخر 60 يوم تداول.
- المستخدمون والتنبؤات: بيانات تجريبية (غير حقيقية) لعرض عمل النظام.
  قيم التنبؤات التجريبية ناتجة من تشغيل النماذج فعلياً على البيانات المتاحة حتى يوم الأساس.

التشغيل:  python db.py
"""
import csv
import os
import sqlite3

from werkzeug.security import generate_password_hash

from models import MODEL_INFO, GoldForecaster, add_trading_days, evaluate

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, "gold.db")
CSV_PATH = os.path.join(BASE, "data", "gold_prices_daily.csv")
SOURCE = "GoldPrice.com — https://www.goldprice.com/gold-price-history"
SAR_PER_USD = 3.75
GRAMS_PER_OZ = 31.1035


def sar_gram(usd_oz):
    return round(usd_oz * SAR_PER_USD / GRAMS_PER_OZ, 2)


def load_prices(con):
    return [r[0] for r in con.execute("SELECT price_usd_oz FROM gold_prices ORDER BY price_date")]


def retrain(con):
    """يعيد حساب دقة كل النماذج على آخر 60 يوم تداول ويحدّث جدول models."""
    prices = load_prices(con)
    last = con.execute("SELECT MAX(price_date) FROM gold_prices").fetchone()[0]
    for name in MODEL_INFO:
        mae, mape = evaluate(name, prices)
        con.execute("UPDATE models SET mae=?, mape=?, train_until=? WHERE model_name=?",
                    (mae, mape, last, name))
    con.commit()


DEMO_USERS = [
    ("مدير النظام", "admin@goldcast.sa", "admin123", "admin", "2025-01-22 09:00:00"),
    ("سارة العتيبي", "sara@example.com", "user123", "user", "2025-02-20 10:15:00"),
    ("خالد الزهراني", "khaled@example.com", "user123", "user", "2025-04-20 18:40:00"),
    ("نورة القحطاني", "noura@example.com", "user123", "user", "2025-08-21 12:05:00"),
    ("فيصل الشهري", "faisal@example.com", "user123", "user", "2025-04-23 20:30:00"),
]

# (البريد، النموذج، يوم الأساس، وقت الطلب) — كل طلب يتنبأ بخمسة أيام تداول
# يوم الأساس = آخر يوم تداول قبل وقت الطلب
DEMO_REQUESTS = [
    ("sara@example.com", "moving_average", "2025-05-20", "2025-05-21 11:02:00"),
    ("sara@example.com", "linear_regression", "2026-01-26", "2026-01-26 19:30:00"),
    ("sara@example.com", "naive", "2026-11-19", "2026-11-20 08:45:00"),
    ("khaled@example.com", "random_forest", "2025-06-13", "2025-06-14 17:10:00"),
    ("khaled@example.com", "linear_regression", "2025-10-09", "2025-10-09 21:00:00"),
    ("khaled@example.com", "random_forest", "2026-05-18", "2026-05-18 13:20:00"),
    ("noura@example.com", "moving_average", "2025-09-12", "2025-09-12 09:40:00"),
    ("noura@example.com", "random_forest", "2026-03-13", "2026-03-15 16:00:00"),
    ("noura@example.com", "naive", "2026-08-10", "2026-08-11 10:25:00"),
    ("faisal@example.com", "linear_regression", "2025-07-07", "2025-07-07 22:15:00"),
    ("faisal@example.com", "moving_average", "2026-02-19", "2026-02-19 14:50:00"),
    ("faisal@example.com", "random_forest", "2026-11-27", "2026-11-28 18:05:00"),
]
DEMO_HORIZON = 5


def build():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = ON")
    with open(os.path.join(BASE, "schema.sql"), encoding="utf-8") as f:
        con.executescript(f.read())

    for name, email, pw, role, created in DEMO_USERS:
        con.execute("INSERT INTO users (full_name, email, password_hash, role, created_at) VALUES (?,?,?,?,?)",
                    (name, email, generate_password_hash(pw), role, created))
    admin_id = con.execute("SELECT user_id FROM users WHERE role='admin'").fetchone()[0]

    with open(CSV_PATH, encoding="utf-8-sig") as f:
        con.executemany(
            "INSERT INTO gold_prices (price_date, price_usd_oz, price_sar_gram, source, added_by) VALUES (?,?,?,?,?)",
            ((r["date"], float(r["price_usd_oz"]), sar_gram(float(r["price_usd_oz"])), SOURCE, admin_id)
             for r in csv.DictReader(f)))

    for name, info in MODEL_INFO.items():
        con.execute("INSERT INTO models (model_name, display_name, algorithm, is_baseline) VALUES (?,?,?,?)",
                    (name, info["display"], info["algorithm"], info["baseline"]))
    retrain(con)

    rows = con.execute("SELECT price_date, price_usd_oz FROM gold_prices ORDER BY price_date").fetchall()
    dates = [r[0] for r in rows]
    prices = [r[1] for r in rows]
    for email, model, base, created in DEMO_REQUESTS:
        uid = con.execute("SELECT user_id FROM users WHERE email=?", (email,)).fetchone()[0]
        mid = con.execute("SELECT model_id FROM models WHERE model_name=?", (model,)).fetchone()[0]
        hist = prices[: dates.index(base) + 1]
        fc = GoldForecaster(model).fit(hist).forecast(hist, DEMO_HORIZON)
        for k, v in enumerate(fc, start=1):
            con.execute("INSERT INTO predictions (user_id, model_id, base_date, target_date, predicted_usd, created_at)"
                        " VALUES (?,?,?,?,?,?)", (uid, mid, base, add_trading_days(base, k), v, created))
    con.commit()

    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("users", "gold_prices", "models", "predictions")}
    print("تم إنشاء gold.db:", counts)
    for r in con.execute("SELECT display_name, mae, mape FROM models ORDER BY mape"):
        print(f"  {r[0]}: MAE = {r[1]:.2f} $ , MAPE = {r[2]:.3f}%")
    con.close()


if __name__ == "__main__":
    build()
