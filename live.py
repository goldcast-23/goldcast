"""السعر المباشر للذهب (XAU/USD) من مصدر خارجي موثوق.

ترتيب المصادر:
  1) GoldAPI.io — إذا وُضع المفتاح في متغير البيئة GOLDAPI_KEY
     (تسجيل مجاني على https://www.goldapi.io بدون بطاقة).
     مصدره أسواق الفوركس و LBMA، ويوفر أيضاً أسعاراً تاريخية لملء الأيام الناقصة.
  2) xaus.com — مجاني وبدون مفتاح، يُستخدم احتياطياً إذا لم يتوفر المفتاح أو تعطّل المصدر الأول.

السعر يُحفظ في ذاكرة مؤقتة 60 ثانية حتى لا تُستهلك حصة الطلبات المجانية،
ويُسجَّل في جدول gold_prices كسعر «اليوم» (يُحدَّث خلال اليوم، فيبقى آخر سعر في اليوم هو سعره).
الأيام السابقة لا تتغير، فتبقى الأسعار التاريخية محفوظة كما هي.

يعتمد على مكتبة Python القياسية فقط (urllib)، فلا يحتاج تثبيت مكتبات إضافية.
"""
import datetime as dt
import json
import os
import threading
import time
import urllib.request

CACHE_SECONDS = 60          # أقل مدة بين طلبين للمصدر الخارجي
SAVE_EVERY_SECONDS = 900    # حفظ سعر اليوم في القاعدة كل 15 دقيقة كحد أقصى
TIMEOUT = 8

_lock = threading.Lock()
_cache = {"data": None, "at": 0.0}
_last_save = {"at": 0.0}


def _get_json(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "GoldCast/1.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8"))


def _goldapi():
    key = os.environ.get("GOLDAPI_KEY")
    if not key:
        return None
    d = _get_json("https://www.goldapi.io/api/XAU/USD", {"x-access-token": key})
    return {"price": float(d["price"]), "change_pct": d.get("chp"), "source": "GoldAPI.io"}


def _xaus():
    d = _get_json("https://xaus.com/api/v1/spot")
    return {"price": float(d["spot_usd_oz"]), "change_pct": None, "source": "xaus.com"}


PROVIDERS = [_goldapi, _xaus]


def fetch_live(force=False):
    """يرجع {'price', 'source', 'change_pct', 'fetched_at'} أو None إذا تعذّر كل المصادر."""
    with _lock:
        if not force and _cache["data"] and time.time() - _cache["at"] < CACHE_SECONDS:
            return _cache["data"]
        for provider in PROVIDERS:
            try:
                d = provider()
            except Exception:
                d = None
            if d and d["price"] > 0:
                d["price"] = round(d["price"], 2)
                d["fetched_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
                _cache.update(data=d, at=time.time())
                return d
        return _cache["data"]   # آخر سعر ناجح (إن وجد) بدلاً من لا شيء


def save_today(con, live, sar_gram):
    """يسجّل سعر اليوم (أيام العمل فقط) ولا يلمس الأيام السابقة."""
    today = dt.datetime.now(dt.timezone.utc).date()
    if live is None or today.weekday() >= 5:
        return False
    if time.time() - _last_save["at"] < SAVE_EVERY_SECONDS:
        return False
    con.execute(
        "INSERT INTO gold_prices (price_date, price_usd_oz, price_sar_gram, source) VALUES (?,?,?,?) "
        "ON CONFLICT(price_date) DO UPDATE SET price_usd_oz=excluded.price_usd_oz, "
        "price_sar_gram=excluded.price_sar_gram, source=excluded.source "
        "WHERE gold_prices.source NOT IN ('إدخال يدوي')",
        (today.isoformat(), live["price"], sar_gram(live["price"]), "مباشر — " + live["source"]))
    con.commit()
    _last_save["at"] = time.time()
    return True


def backfill(con, sar_gram, max_days=15):
    """يملأ أيام العمل الناقصة بين آخر سعر في القاعدة وأمس من GoldAPI (يحتاج GOLDAPI_KEY).

    مفيد عندما يتوقف الخادم أيامًا (مثلاً الاستضافة المجانية تنام عند عدم الاستخدام).
    """
    key = os.environ.get("GOLDAPI_KEY")
    if not key:
        return 0
    last = con.execute("SELECT MAX(price_date) FROM gold_prices").fetchone()[0]
    day = dt.date.fromisoformat(last) + dt.timedelta(days=1)
    yesterday = dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1)
    n = 0
    while day <= yesterday and n < max_days:
        if day.weekday() < 5:
            try:
                d = _get_json(f"https://www.goldapi.io/api/XAU/USD/{day:%Y%m%d}", {"x-access-token": key})
                p = float(d["price"])
                if p > 0:
                    con.execute("INSERT OR IGNORE INTO gold_prices (price_date, price_usd_oz, price_sar_gram, source)"
                                " VALUES (?,?,?,?)", (day.isoformat(), round(p, 2), sar_gram(p), "GoldAPI.io — تاريخي"))
                    n += 1
            except Exception:
                pass   # عطلة رسمية أو خطأ مؤقت: نتجاوز اليوم
        day += dt.timedelta(days=1)
    con.commit()
    return n
