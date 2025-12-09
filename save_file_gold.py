"""
System for saving logs and trade data
======================================
سیستم ذخیره لاگ‌ها و داده‌های معاملاتی
"""

from datetime import datetime
from pathlib import Path
from colorama import init, Fore

# Initialize colorama
init(autoreset=True)

# Log directory path
LOG_DIR = Path(__file__).resolve().parent / "trading-analytics-logger" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)


def log(msg, level='info', color=None, save_to_file=True):
    """
    لاگ کردن پیام با رنگ و ذخیره در فایل
    
    Parameters:
    -----------
    msg: str
        پیام برای لاگ
    level: str
        سطح لاگ (info, warning, error)
    color: str
        رنگ نمایش (red, green, yellow, blue, cyan, magenta, white)
    save_to_file: bool
        آیا در فایل ذخیره شود؟
    """
    # نمایش در کنسول با رنگ
    color_prefix = getattr(Fore, color.upper(), '') if color else ''
    print(f"{color_prefix}{msg}")
    
    # ذخیره در فایل TXT روزانه
    if save_to_file:
        log_filename = LOG_DIR / f"gold_swing_logs_{datetime.now().strftime('%Y-%m-%d')}.txt"
        try:
            with open(log_filename, 'a', encoding='utf-8') as f:
                timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                f.write(f"[{timestamp}] [{level.upper()}] {msg}\n")
        except Exception as e:
            print(f"❌ Error saving log: {e}")


def save_trade_to_csv(trade_data: dict):
    """
    ذخیره اطلاعات معامله در فایل CSV
    
    Parameters:
    -----------
    trade_data: dict
        دیکشنری حاوی اطلاعات معامله
        {
            'time': datetime,
            'type': 'BUY' or 'SELL',
            'entry': float,
            'sl': float,
            'tp': float,
            'lot_size': float,
            'ticket': int (optional),
            'status': str (optional)
        }
    """
    csv_filename = LOG_DIR / "trades_history.csv"
    
    # اگر فایل وجود نداره، هدر بساز
    if not csv_filename.exists():
        with open(csv_filename, 'w', encoding='utf-8') as f:
            f.write("Time,Type,Entry,SL,TP,LotSize,Risk($),RR,Ticket,Status\n")
    
    # اضافه کردن معامله
    try:
        with open(csv_filename, 'a', encoding='utf-8') as f:
            time_str = trade_data.get('time', datetime.now()).strftime('%Y-%m-%d %H:%M:%S')
            trade_type = trade_data.get('type', 'UNKNOWN')
            entry = trade_data.get('entry', 0)
            sl = trade_data.get('sl', 0)
            tp = trade_data.get('tp', 0)
            lot_size = trade_data.get('lot_size', 0)
            ticket = trade_data.get('ticket', 'N/A')
            status = trade_data.get('status', 'PENDING')
            
            # محاسبه Risk و RR
            risk_dollars = abs(entry - sl) * lot_size * 100  # برای XAUUSD
            rr_ratio = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0
            
            f.write(f"{time_str},{trade_type},{entry:.2f},{sl:.2f},{tp:.2f},{lot_size:.2f},"
                   f"{risk_dollars:.2f},{rr_ratio:.2f},{ticket},{status}\n")
            
        log(f"💾 Trade saved to CSV: {trade_type} at {entry:.2f}", color='cyan')
        
    except Exception as e:
        log(f"❌ Error saving trade to CSV: {e}", level='error', color='red')


def save_swing_to_file(swing_data: dict):
    """
    ذخیره اطلاعات Swing شناسایی شده
    
    Parameters:
    -----------
    swing_data: dict
        {
            'time': datetime,
            'type': 'BULLISH' or 'BEARISH',
            'leg1_start': float,
            'leg1_end': float,
            'leg2_start': float,
            'leg2_end': float,
            'leg3_start': float,
            'leg3_end': float,
            'fib_0': float,
            'fib_705': float,
            'fib_1': float
        }
    """
    csv_filename = LOG_DIR / "swings_detected.csv"
    
    if not csv_filename.exists():
        with open(csv_filename, 'w', encoding='utf-8') as f:
            f.write("Time,Type,Leg1_Start,Leg1_End,Leg2_Start,Leg2_End,Leg3_Start,Leg3_End,"
                   "Fib_0,Fib_705,Fib_1\n")
    
    try:
        with open(csv_filename, 'a', encoding='utf-8') as f:
            time_str = swing_data.get('time', datetime.now()).strftime('%Y-%m-%d %H:%M:%S')
            f.write(f"{time_str},"
                   f"{swing_data.get('type', 'UNKNOWN')},"
                   f"{swing_data.get('leg1_start', 0):.2f},"
                   f"{swing_data.get('leg1_end', 0):.2f},"
                   f"{swing_data.get('leg2_start', 0):.2f},"
                   f"{swing_data.get('leg2_end', 0):.2f},"
                   f"{swing_data.get('leg3_start', 0):.2f},"
                   f"{swing_data.get('leg3_end', 0):.2f},"
                   f"{swing_data.get('fib_0', 0):.2f},"
                   f"{swing_data.get('fib_705', 0):.2f},"
                   f"{swing_data.get('fib_1', 0):.2f}\n")
    except Exception as e:
        log(f"❌ Error saving swing: {e}", level='error', color='red')


def save_position_close(close_data: dict):
    """
    ذخیره اطلاعات بسته شدن پوزیشن
    
    Parameters:
    -----------
    close_data: dict
        {
            'time': datetime,
            'ticket': int,
            'type': 'BUY' or 'SELL',
            'entry': float,
            'exit': float,
            'lot_size': float,
            'profit': float,
            'reason': str (SL, TP, Manual)
        }
    """
    csv_filename = LOG_DIR / "positions_closed.csv"
    
    if not csv_filename.exists():
        with open(csv_filename, 'w', encoding='utf-8') as f:
            f.write("Time,Ticket,Type,Entry,Exit,LotSize,Profit,Reason\n")
    
    try:
        with open(csv_filename, 'a', encoding='utf-8') as f:
            time_str = close_data.get('time', datetime.now()).strftime('%Y-%m-%d %H:%M:%S')
            f.write(f"{time_str},"
                   f"{close_data.get('ticket', 'N/A')},"
                   f"{close_data.get('type', 'UNKNOWN')},"
                   f"{close_data.get('entry', 0):.2f},"
                   f"{close_data.get('exit', 0):.2f},"
                   f"{close_data.get('lot_size', 0):.2f},"
                   f"{close_data.get('profit', 0):.2f},"
                   f"{close_data.get('reason', 'UNKNOWN')}\n")
            
        log(f"💾 Position close saved: Ticket {close_data.get('ticket')} - Profit ${close_data.get('profit', 0):.2f}", 
            color='cyan')
            
    except Exception as e:
        log(f"❌ Error saving position close: {e}", level='error', color='red')


def get_daily_stats():
    """
    دریافت آمار معاملات امروز از فایل CSV
    
    Returns:
    --------
    dict: آمار روزانه
    """
    csv_filename = LOG_DIR / "positions_closed.csv"
    
    if not csv_filename.exists():
        return {
            'total_trades': 0,
            'total_profit': 0,
            'win_trades': 0,
            'loss_trades': 0,
            'win_rate': 0
        }
    
    try:
        import pandas as pd
        df = pd.read_csv(csv_filename)
        
        # فیلتر معاملات امروز
        today = datetime.now().strftime('%Y-%m-%d')
        df['Time'] = pd.to_datetime(df['Time'])
        today_trades = df[df['Time'].dt.strftime('%Y-%m-%d') == today]
        
        total_trades = len(today_trades)
        total_profit = today_trades['Profit'].sum() if total_trades > 0 else 0
        win_trades = len(today_trades[today_trades['Profit'] > 0])
        loss_trades = len(today_trades[today_trades['Profit'] <= 0])
        win_rate = (win_trades / total_trades * 100) if total_trades > 0 else 0
        
        return {
            'total_trades': total_trades,
            'total_profit': total_profit,
            'win_trades': win_trades,
            'loss_trades': loss_trades,
            'win_rate': win_rate
        }
        
    except Exception as e:
        log(f"❌ Error getting daily stats: {e}", level='error', color='red')
        return {
            'total_trades': 0,
            'total_profit': 0,
            'win_trades': 0,
            'loss_trades': 0,
            'win_rate': 0
        }
