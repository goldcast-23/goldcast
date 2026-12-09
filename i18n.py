"""الترجمة: عربي (افتراضي) / إنجليزي.

كل نص في الواجهات يُكتب بالعربي داخل _("...")، وهنا مقابله الإنجليزي.
اللغة المختارة تُحفظ في session["lang"] عبر زر اللغة في زاوية الصفحة.
أي نص ليس له ترجمة هنا يظهر بالعربي كما هو (لا يتعطل شيء).
"""
from flask import session

LANGS = ("ar", "en")

EN = {
    # عام / القائمة
    "جولد كاست": "GoldCast",
    "لوحة التحكم": "Dashboard",
    "التنبؤ بالسعر": "Forecast",
    "بيانات الأسعار": "Price Data",
    "سجل تنبؤاتي": "My Forecasts",
    "لوحة الإدارة": "Admin Panel",
    "مدير": "Admin",
    "مستخدم": "User",
    "تسجيل الخروج": "Log out",
    "مرجع": "Baseline",
    "لأغراض تعليمية وليست نصيحة استثمارية": "For educational purposes only, not investment advice",
    "التنبؤات تقديرات من نماذج إحصائية وقد تخطئ كثيراً، ولا تُبنى عليها قرارات شراء أو بيع.":
        "Forecasts are statistical estimates and can be badly wrong; do not base buy or sell decisions on them.",

    # الدخول والتسجيل
    "تسجيل الدخول": "Log in",
    "نظام تعليمي للتنبؤ بأسعار الذهب اليومية": "An educational system for forecasting daily gold prices",
    "البريد الإلكتروني": "Email",
    "كلمة المرور": "Password",
    "ليس لديك حساب؟": "Don't have an account?",
    "إنشاء حساب جديد": "Create a new account",
    "إنشاء حساب": "Sign up",
    "الاسم الكامل": "Full name",
    "كلمة المرور (6 أحرف على الأقل)": "Password (at least 6 characters)",
    "إنشاء الحساب": "Create account",
    "لديك حساب؟": "Already have an account?",
    "البريد الإلكتروني أو كلمة المرور غير صحيحة.": "Incorrect email or password.",
    "التسجيل مغلق حالياً.": "Registration is currently closed.",
    "أدخل الاسم وبريداً إلكترونياً صحيحاً.": "Enter your name and a valid email.",
    "كلمة المرور يجب أن تكون 6 أحرف على الأقل.": "Password must be at least 6 characters.",
    "تم إنشاء الحساب بنجاح، سجّل دخولك الآن.": "Account created. Please log in.",
    "هذا البريد مسجّل مسبقاً.": "This email is already registered.",
    "هذه الصفحة للمدير فقط.": "This page is for admins only.",

    # لوحة التحكم
    "مرحباً {name} — آخر سعر يومي في قاعدة البيانات: {date}":
        "Welcome {name} — latest daily price in the database: {date}",
    "السعر المباشر الآن": "Live price now",
    "الأونصة (دولار)": "Ounce (USD)",
    "جرام 24 (ريال)": "24K gram (SAR)",
    "التغير عن آخر إغلاق": "Change since last close",
    "جارٍ جلب السعر…": "Fetching price…",
    "— المصدر: ": "— Source: ",
    "آخر تحديث: ": "Last update: ",
    " — يتحدث تلقائياً كل 30 ثانية": " — refreshes every 30 seconds",
    "تعذّر جلب السعر المباشر حالياً، ستُعاد المحاولة تلقائياً.":
        "Couldn't fetch the live price right now; retrying automatically.",
    "سعر الأونصة (دولار)": "Ounce price (USD)",
    "جرام 24: {v} ر.س": "24K gram: {v} SAR",
    "التغير اليومي": "Daily change",
    "مقارنة بيوم التداول السابق": "vs. previous trading day",
    "التغير خلال 30 يوماً": "30-day change",
    "التغير خلال سنة": "1-year change",
    "حركة السعر اليومية — آخر {n} يوم تداول": "Daily price — last {n} trading days",
    "توقع يوم التداول القادم": "Next trading day forecast",
    "أدق نموذج تعلّم آلي:": "Most accurate ML model:",
    "متوسط نسبة الخطأ": "mean error",
    "الخط الأساسي الساذج (السعر لا يتغير):": "Naive baseline (price unchanged):",
    "خطؤه": "error",
    "لم يتفوق أي نموذج حتى الآن على الخط الأساسي الساذج في آخر 60 يوم تداول.":
        "No model has beaten the naive baseline over the last 60 trading days yet.",
    "تنبؤ مفصّل": "Detailed forecast",
    "آخر تنبؤاتي": "My recent forecasts",
    "تاريخ الطلب": "Requested",
    "النموذج": "Model",
    "اليوم المستهدف": "Target day",
    "السعر المتوقع": "Predicted price",
    "لا توجد تنبؤات بعد.": "No forecasts yet.",

    # التنبؤ
    "التنبؤ بسعر الذهب اليومي": "Daily Gold Price Forecast",
    "اختر النموذج وعدد أيام التداول القادمة، وسيُحفظ التنبؤ في سجلك تلقائياً":
        "Choose a model and number of upcoming trading days; the forecast is saved to your history",
    "إعدادات التنبؤ": "Forecast settings",
    "خطأ": "error",
    "عدد أيام التداول القادمة (1–{n})": "Upcoming trading days (1–{n})",
    "تشغيل التنبؤ": "Run forecast",
    "دقة النماذج (آخر 60 يوم تداول)": "Model accuracy (last 60 trading days)",
    "الخط الأساسي الساذج يفترض أن سعر يوم التداول القادم = سعر اليوم. النموذج المفيد يجب أن يكون خطؤه أقل منه.":
        "The naive baseline assumes the next trading day's price = today's price. A useful model must have a lower error.",
    "أيام التداول المستهدفة تتخطى السبت والأحد فقط؛ إن صادف أحدها عطلة رسمية فلن يكون له سعر فعلي.":
        "Target days skip weekends only; if one falls on a public holiday it will have no actual price.",
    "النتيجة": "Result",
    "النتيجة — {m}": "Result — {m}",
    "انطلاقاً من سعر {d}": "Starting from the price on {d}",
    "السعر الفعلي (آخر 60 يوم تداول)": "Actual price (last 60 trading days)",
    "يوم التداول": "Trading day",
    "السعر المتوقع (دولار/أونصة)": "Predicted (USD/oz)",
    "ر.س": "SAR",
    "للمقارنة: الخط الأساسي الساذج يتوقع {v} لكل الأيام.":
        "For comparison: the naive baseline predicts {v} for every day.",
    "هذا النموذج كان أدق منه في آخر 60 يوم تداول.":
        "This model was more accurate than it over the last 60 trading days.",
    "وكان الخط الساذج أدق من هذا النموذج في آخر 60 يوم تداول ({a}% مقابل {b}%).":
        "The naive baseline was more accurate than this model over the last 60 trading days ({a}% vs {b}%).",
    "اختر النموذج واضغط «تشغيل التنبؤ» لعرض النتيجة.": "Choose a model and press “Run forecast” to see the result.",
    "اختر نموذجاً صحيحاً وعدد أيام تداول بين 1 و{n}.": "Choose a valid model and between 1 and {n} trading days.",
    "تم حفظ التنبؤ في سجلك.": "Forecast saved to your history.",

    # البيانات
    "بيانات الأسعار اليومية": "Daily Price Data",
    "السعر اليومي للذهب بالدولار للأونصة، لأيام التداول فقط (لا أسعار للسبت والأحد والعطل) — قبل 2015 تثبيت LBMA، ومن 2015 إغلاق Metals.dev":
        "Daily gold price in USD per ounce, trading days only (no weekend or holiday prices) — LBMA fix before 2015, Metals.dev close from 2015",
    "السنة كاملة": "Full year",
    "عرض": "Show",
    "تصدير كل البيانات CSV": "Export all data (CSV)",
    "أدنى سعر — {p}": "Low — {p}",
    "أعلى سعر — {p}": "High — {p}",
    "المتوسط — {p}": "Average — {p}",
    "أيام التداول": "Trading days",
    "التاريخ": "Date",
    "دولار / أونصة": "USD / oz",
    "ريال / جرام 24": "SAR / 24K gram",
    "المصدر": "Source",
    "أضافه": "Added by",

    # السجل
    "مقارنة تنبؤاتك السابقة بالسعر الفعلي لذلك اليوم عند توفره":
        "Your past forecasts compared with the actual price once available",
    "يوم الأساس": "Base day",
    "المتوقع": "Predicted",
    "الفعلي": "Actual",
    "نسبة الخطأ": "Error",
    "لا تداول (عطلة)": "No trading (holiday)",
    "بانتظار البيانات": "Awaiting data",

    # الإدارة
    "إدارة البيانات والنماذج والمستخدمين": "Manage data, models and users",
    "المستخدمون": "Users",
    "سجلات الأسعار": "Price records",
    "النماذج": "Models",
    "التنبؤات": "Forecasts",
    "إضافة / تعديل سعر يومي": "Add / edit a daily price",
    "السعر اليومي (دولار/أونصة)": "Daily price (USD/oz)",
    "حفظ السعر": "Save price",
    "استيراد ملف CSV": "Import CSV file",
    "ملف بعمودين: date (YYYY-MM-DD), price_usd_oz": "File with two columns: date (YYYY-MM-DD), price_usd_oz",
    "استيراد": "Import",
    "حتى": "Until",
    "إعادة التدريب": "Retrain",
    "الاسم": "Name",
    "البريد": "Email",
    "الصلاحية": "Role",
    "عدد التنبؤات": "Forecasts",
    "تاريخ التسجيل": "Joined",
    "آخر دخول (بتوقيت السعودية)": "Last login (Saudi time)",
    "لم يدخل بعد": "Never",
    "تم حفظ سعر {d}. اضغط «إعادة التدريب» لتحديث دقة النماذج.":
        "Saved the price for {d}. Press “Retrain” to update model accuracy.",
    "السبت والأحد ليسا أيام تداول، أدخل سعر يوم عمل.": "Saturday and Sunday are not trading days; enter a weekday price.",
    "أدخل تاريخاً وسعراً موجباً صحيحاً.": "Enter a valid date and a positive price.",
    "تم استيراد {n} سجلاً يومياً": "Imported {n} daily records",
    "، وتُخطّي {n} صفاً (عطل أو قيم فارغة).": ", skipped {n} rows (holidays or empty values).",
    "تعذّر قراءة الملف. يجب أن يحتوي عمودي date و price_usd_oz.":
        "Couldn't read the file. It must have date and price_usd_oz columns.",
    "تمت إعادة التدريب وتحديث دقة النماذج.": "Models retrained and accuracy updated.",
}

MONTHS = {
    "ar": ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
           "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"],
    "en": ["January", "February", "March", "April", "May", "June",
           "July", "August", "September", "October", "November", "December"],
}

# كلمات تُخزَّن بالعربي في عمود «المصدر» بقاعدة البيانات
SOURCE_WORDS = {"مباشر": "Live", "إدخال يدوي": "Manual entry", "استيراد CSV": "CSV import", "تاريخي": "historical"}


def current_lang():
    lang = session.get("lang", "ar")
    return lang if lang in LANGS else "ar"


def _(text, **kw):
    """يرجع النص باللغة الحالية، مع تعويض {متغيرات} إن وُجدت."""
    if current_lang() == "en":
        text = EN.get(text, text)
    return text.format(**kw) if kw else text


def tr_source(text):
    """يترجم وصف مصدر السعر المخزَّن في القاعدة."""
    if current_lang() != "en" or not text:
        return text
    for ar, en in SOURCE_WORDS.items():
        text = text.replace(ar, en)
    return text
