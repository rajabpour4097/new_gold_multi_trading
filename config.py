"""
Configuration File for Live Trading Bot
========================================
تنظیمات ربات معامله‌گری زنده

نکته مهم:
---------
MT5 بدون نیاز به وارد کردن account/password/server متصل می‌شود
فقط باید MT5 Terminal باز و لاگین شده باشد
"""

# Trading Parameters
SYMBOL = "XAUUSD"
TIMEFRAME_M15 = 15  # 15 minutes
WINDOW_SIZE = 60  # تعداد کندل برای پنجره تحلیل (مشابه ربات قبلی)
BARS_TO_FETCH = 120  # window_size × 2 (مشابه ربات قبلی: 60 × 2 = 120)
THRESHOLD = 18  # دلار
MIN_CANDLES = 2  # حداقل کندل برای تایید swing

# Risk Management
# نکته: Balance از MT5 Account خوانده می‌شود (نه hardcoded)
RISK_PERCENT = 1.0  # درصد ریسک هر معامله
WIN_RATIO = 1.0  # RR 1:1
MAX_OPEN_POSITIONS = 20  # حداکثر پوزیشن همزمان (بدون محدودیت عملی)

# Fibonacci Levels
FIB_ENTRY_LEVEL = 0.705  # سطح ورود
FIB_TOLERANCE = 0.01  # تلورانس برای تشخیص تاچ (1%)

# Loop Settings
LOOP_INTERVAL = 15  # ثانیه - بررسی هر 15 ثانیه
CHECK_NEW_CANDLE = True  # فقط در کندل جدید چک کند

# Logging
LOG_FILE = "live_trading_bot.log"
LOG_LEVEL = "INFO"  # DEBUG, INFO, WARNING, ERROR
SAVE_TRADES_CSV = True
TRADES_CSV_FILE = "live_trades.csv"

# Email Notifications (Optional)
ENABLE_EMAIL = False
EMAIL_HOST = "smtp.gmail.com"
EMAIL_PORT = 587
EMAIL_FROM = "your_email@gmail.com"
EMAIL_PASSWORD = "your_app_password"
EMAIL_TO = "your_email@gmail.com"

# Safety Features
ENABLE_MAX_DAILY_LOSS = True
MAX_DAILY_LOSS_PERCENT = 5.0  # حداکثر 5% ضرر روزانه
ENABLE_MAX_DRAWDOWN = True
MAX_DRAWDOWN_PERCENT = 20.0  # حداکثر 20% drawdown کل

# Trading Hours (UTC) - None = 24/7
TRADING_START_HOUR = None  # مثلاً 7 برای ساعت 7 صبح UTC
TRADING_END_HOUR = None    # مثلاً 21 برای ساعت 9 شب UTC

# Testing Mode
DEMO_MODE = True  # True = حساب دمو، False = حساب واقعی
DRY_RUN = False   # True = شبیه‌سازی بدون باز کردن معامله واقعی
