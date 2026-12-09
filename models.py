"""نماذج التنبؤ في GoldCast — على الأسعار اليومية (أيام التداول فقط).

كل نموذج يتنبأ بنسبة التغير في سعر يوم التداول القادم، ثم يُحسب السعر منها:
    السعر المتوقع = آخر سعر معروف × (1 + نسبة التغير المتوقعة)
المدخلات: نسب التغير في أيام التداول الخمسة السابقة (LAGS = 5، أي أسبوع تداول).
للأفق الأطول من يوم يُعاد استخدام التوقع كأنه قيمة معروفة (تنبؤ تكراري).
"""
import datetime as dt

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression

LAGS = 5
TEST_DAYS = 60        # فترة الاختبار: آخر 60 يوم تداول (قرابة 3 أشهر)
MAX_HORIZON = 30      # أقصى أفق للتنبؤ بأيام التداول

# الترتيب هنا هو ترتيب الظهور في الواجهات
MODEL_INFO = {
    "naive": {"display": "Naive Baseline", "algorithm": "Naive (سعر يوم التداول القادم = آخر سعر)", "baseline": 1},
    "moving_average": {"display": "Moving Average", "algorithm": "Moving Average (متوسط تغير آخر 5 أيام تداول)", "baseline": 0},
    "linear_regression": {"display": "Linear Regression", "algorithm": "Linear Regression", "baseline": 0},
    "random_forest": {"display": "Random Forest", "algorithm": "Random Forest", "baseline": 0},
    "ensemble": {"display": "Ensemble (LR + RF)",
                 "algorithm": "Ensemble (متوسط توقعات الانحدار الخطي والغابة العشوائية)", "baseline": 0},
}

# مكوّنات النموذج المدموج: يُؤخذ متوسط نسبة التغير المتوقعة منها
ENSEMBLE_PARTS = ("linear_regression", "random_forest")


def pct_changes(prices):
    p = np.asarray(prices, dtype=float)
    return np.diff(p) / p[:-1]


def lag_matrix(changes):
    X = np.array([changes[i - LAGS:i] for i in range(LAGS, len(changes))])
    y = changes[LAGS:]
    return X, y


class GoldForecaster:
    def __init__(self, name):
        if name not in MODEL_INFO:
            raise ValueError(f"نموذج غير معروف: {name}")
        self.name = name
        self.model = None

    def fit(self, prices):
        if self.name == "ensemble":
            self.model = [GoldForecaster(n).fit(prices) for n in ENSEMBLE_PARTS]
            return self
        if self.name in ("linear_regression", "random_forest"):
            X, y = lag_matrix(pct_changes(prices))
            if self.name == "linear_regression":
                self.model = LinearRegression()
            else:
                self.model = RandomForestRegressor(
                    n_estimators=100, max_depth=4, min_samples_leaf=20, random_state=42, n_jobs=-1
                )
            self.model.fit(X, y)
        return self

    def _next_changes(self, lag_rows):
        """lag_rows: مصفوفة (n × LAGS) → نسبة التغير المتوقعة لكل صف."""
        if self.name == "naive":
            return np.zeros(len(lag_rows))
        if self.name == "moving_average":
            return lag_rows.mean(axis=1)
        if self.name == "ensemble":
            return np.mean([m._next_changes(lag_rows) for m in self.model], axis=0)
        return self.model.predict(lag_rows)

    def forecast(self, prices, horizon=1):
        hist = list(map(float, prices))
        out = []
        for _ in range(horizon):
            lags = pct_changes(hist[-(LAGS + 1):]).reshape(1, -1)
            c = float(self._next_changes(lags)[0])
            nxt = hist[-1] * (1 + c)
            out.append(round(nxt, 2))
            hist.append(nxt)
        return out


def evaluate(name, prices, test_days=TEST_DAYS):
    """تقييم خارج العينة: يُدرَّب النموذج على كل الأيام التي تسبق فترة الاختبار فقط،
    ثم يتنبأ بكل يوم من آخر 60 يوم تداول اعتماداً على الأسعار الفعلية السابقة له
    (تنبؤ ليوم واحد للأمام)، فلا يرى النموذج أي سعر من فترة الاختبار أثناء التدريب."""
    p = np.asarray(prices, dtype=float)
    split = len(p) - test_days
    fc = GoldForecaster(name).fit(p[:split])
    ch = pct_changes(p)
    # صف التأخيرات لليوم t هو تغيرات الأيام t-LAGS .. t-1  (ch[i] = تغير اليوم i+1)
    rows = np.array([ch[t - 1 - LAGS:t - 1] for t in range(split, len(p))])
    pred = p[split - 1:-1] * (1 + fc._next_changes(rows))
    actual = p[split:]
    err = np.abs(pred - actual)
    return round(float(err.mean()), 2), round(float((err / actual * 100).mean()), 3)


def add_trading_days(date_str, n):
    """يضيف n يوم تداول (يتخطى السبت والأحد). العطل الرسمية غير معروفة مسبقاً."""
    d = dt.date.fromisoformat(date_str)
    while n > 0:
        d += dt.timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d.isoformat()
