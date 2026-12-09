-- GoldCast: مخطط قاعدة البيانات (SQLite) — بيانات يومية
-- أربعة جداول: users, gold_prices, models, predictions

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS predictions;
DROP TABLE IF EXISTS models;
DROP TABLE IF EXISTS gold_prices;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    user_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name      TEXT    NOT NULL,
    email          TEXT    NOT NULL UNIQUE,
    password_hash  TEXT    NOT NULL,
    role           TEXT    NOT NULL DEFAULT 'user' CHECK (role IN ('admin', 'user')),
    created_at     TEXT    NOT NULL DEFAULT (datetime('now')),
    last_login     TEXT
);

-- سعر يومي لكل يوم تداول (تثبيت LBMA قبل 2015، إغلاق Metals.dev من 2015) (لا توجد صفوف للسبت والأحد والعطل)
CREATE TABLE gold_prices (
    price_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    price_date      TEXT    NOT NULL UNIQUE,          -- YYYY-MM-DD
    price_usd_oz    REAL    NOT NULL CHECK (price_usd_oz > 0),
    price_sar_gram  REAL    NOT NULL CHECK (price_sar_gram > 0),
    source          TEXT    NOT NULL,
    added_by        INTEGER REFERENCES users(user_id)
);

CREATE TABLE models (
    model_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    model_name   TEXT    NOT NULL UNIQUE,              -- naive, moving_average, linear_regression, random_forest
    display_name TEXT    NOT NULL,
    algorithm    TEXT    NOT NULL,
    is_baseline  INTEGER NOT NULL DEFAULT 0 CHECK (is_baseline IN (0, 1)),
    mae          REAL,                                 -- متوسط الخطأ المطلق بالدولار
    mape         REAL,                                 -- متوسط نسبة الخطأ %
    train_until  TEXT                                  -- آخر يوم تداول في البيانات عند التقييم
);

CREATE TABLE predictions (
    prediction_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL REFERENCES users(user_id),
    model_id       INTEGER NOT NULL REFERENCES models(model_id),
    base_date      TEXT    NOT NULL,                   -- آخر يوم تداول معروف وقت الطلب
    target_date    TEXT    NOT NULL,                   -- يوم التداول المتنبأ به
    predicted_usd  REAL    NOT NULL CHECK (predicted_usd > 0),
    created_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX idx_predictions_user ON predictions(user_id);
CREATE INDEX idx_predictions_target ON predictions(target_date);
