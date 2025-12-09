"""
Live Trading Bot - Main Entry Point
====================================
نقطه ورود اصلی ربات معامله‌گری زنده
"""

import sys
import time
import logging
from datetime import datetime, timedelta
from typing import Dict
import pandas as pd
import signal
import MetaTrader5 as mt5

import config
from mt5_connector import MT5Connector
from trading_engine import TradingEngine
from save_file_gold import log as save_log, save_trade_to_csv, save_position_close, get_daily_stats


# متغیر global برای ذخیره اختلاف زمانی سرور
SERVER_TIME_OFFSET = None


class BrokerTimeFormatter(logging.Formatter):
    """Formatter سفارشی که زمان را به ساعت سرور بروکر تبدیل می‌کند"""
    
    def formatTime(self, record, datefmt=None):
        """تبدیل زمان به ساعت سرور بروکر"""
        if SERVER_TIME_OFFSET is not None:
            # تبدیل به ساعت سرور
            ct = datetime.fromtimestamp(record.created) + SERVER_TIME_OFFSET
        else:
            # اگر هنوز اختلاف زمانی محاسبه نشده، از ساعت local استفاده کن
            ct = datetime.fromtimestamp(record.created)
        
        if datefmt:
            s = ct.strftime(datefmt)
        else:
            s = ct.strftime("%Y-%m-%d %H:%M:%S")
        
        return s


def get_server_time_offset():
    """محاسبه اختلاف زمانی بین کامپیوتر و سرور بروکر"""
    try:
        # دریافت یک کندل از سرور
        rates = mt5.copy_rates_from_pos("XAUUSD", mt5.TIMEFRAME_M1, 0, 1)
        if rates is not None and len(rates) > 0:
            # زمان سرور (آخرین کندل)
            server_time = pd.to_datetime(rates[0]['time'], unit='s')
            # زمان محلی
            local_time = datetime.now()
            # محاسبه اختلاف
            offset = server_time - local_time
            return offset
    except:
        pass
    
    return timedelta(0)  # اگر نتوانست، 0 برگردان


# تنظیم logging
def setup_logging():
    """تنظیم سیستم لاگ با ساعت سرور بروکر"""
    global SERVER_TIME_OFFSET
    
    # محاسبه اختلاف زمانی (بعد از initialize MT5)
    SERVER_TIME_OFFSET = get_server_time_offset()
    
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # استفاده از formatter سفارشی
    formatter = BrokerTimeFormatter(log_format)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    
    # File handler
    file_handler = logging.FileHandler(config.LOG_FILE, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    
    # Root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG if config.LOG_LEVEL == 'DEBUG' else logging.INFO)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)
    
    return logging.getLogger(__name__)


# راه‌اندازی اولیه logger (بدون ساعت سرور)
logger = logging.getLogger(__name__)


class LiveTradingBot:
    """ربات معامله‌گری زنده"""
    
    def __init__(self):
        self.mt5 = None
        self.engine = None
        self.running = False
        self.start_time = None
        
    def initialize(self) -> bool:
        """راه‌اندازی ربات"""
        global logger
        try:
            # اتصال به MT5 (بدون نیاز به account/password/server)
            # فقط باید MT5 Terminal باز و لاگین شده باشد
            self.mt5 = MT5Connector()
            
            if not self.mt5.connect():
                print("❌ Failed to connect to MT5 - Make sure MT5 Terminal is open and logged in")
                return False
            
            # حالا که MT5 متصل شد، logging را با ساعت سرور راه‌اندازی می‌کنیم
            logger = setup_logging()
            
            logger.info("="*80)
            logger.info("🤖 Live Trading Bot - Initializing")
            logger.info("="*80)
            logger.info(f"Symbol: {config.SYMBOL}")
            logger.info(f"Timeframe: M{config.TIMEFRAME_M15}")
            logger.info(f"Threshold: ${config.THRESHOLD}")
            logger.info(f"Risk: {config.RISK_PERCENT}%")
            logger.info(f"RR: 1:{config.WIN_RATIO}")
            logger.info(f"Mode: {'DEMO' if config.DEMO_MODE else 'LIVE'}")
            logger.info(f"Dry Run: {'YES' if config.DRY_RUN else 'NO'}")
            
            # نمایش اختلاف زمانی
            if SERVER_TIME_OFFSET:
                offset_hours = SERVER_TIME_OFFSET.total_seconds() / 3600
                logger.info(f"⏰ Server Time Offset: {offset_hours:+.1f} hours")
            
            logger.info("="*80)
            
            # لاگ با رنگ
            save_log("="*80, color='cyan')
            save_log("🤖 Live Trading Bot - Starting", color='green')
            save_log(f"Symbol: {config.SYMBOL} | Timeframe: M{config.TIMEFRAME_M15} | Threshold: ${config.THRESHOLD}", color='cyan')
            save_log(f"Risk: {config.RISK_PERCENT}% | RR: 1:{config.WIN_RATIO}", color='cyan')
            save_log("="*80, color='cyan')
            
            # ایجاد موتور معاملاتی
            self.engine = TradingEngine(self.mt5, config)
            
            logger.info("✅ Bot initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"Initialization error: {e}", exc_info=True)
            return False
    
    def shutdown(self):
        """خاموش کردن ربات"""
        logger.info("Shutting down bot...")
        
        if self.mt5:
            # نمایش آمار نهایی
            stats = self.engine.get_statistics() if self.engine else {}
            logger.info("="*80)
            logger.info("📊 Final Statistics:")
            logger.info(f"   Total Trades: {stats.get('total_trades', 0)}")
            logger.info(f"   Open Positions: {stats.get('open_positions', 0)}")
            logger.info(f"   Closed Positions: {stats.get('closed_positions', 0)}")
            logger.info(f"   Balance: ${stats.get('balance', 0):,.2f}")
            logger.info(f"   Equity: ${stats.get('equity', 0):,.2f}")
            logger.info(f"   Profit: ${stats.get('profit', 0):,.2f}")
            logger.info("="*80)
            
            self.mt5.disconnect()
        
        logger.info("✅ Bot shutdown complete")
    
    def run(self):
        """اجرای حلقه اصلی ربات"""
        try:
            self.running = True
            self.start_time = datetime.now()
            iteration = 0
            last_status_time = datetime.now()
            
            logger.info("🚀 Bot started - Entering main loop")
            logger.info(f"Loop interval: {config.LOOP_INTERVAL} seconds")
            logger.info(f"Check new candle only: {config.CHECK_NEW_CANDLE}")
            logger.info("="*80)
            
            while self.running:
                try:
                    iteration += 1
                    current_time = datetime.now()
                    
                    # نمایش وضعیت هر 5 دقیقه
                    if (current_time - last_status_time).total_seconds() >= 300:
                        self._print_status(iteration)
                        last_status_time = current_time
                    
                    # بررسی محدودیت‌های امنیتی
                    if not self.engine.check_safety_limits():
                        logger.warning("⚠️ Safety limits breached - Trading stopped")
                        time.sleep(60)  # صبر 1 دقیقه
                        continue
                    
                    # بررسی ساعات معاملاتی
                    if not self.engine.check_trading_hours():
                        logger.debug("Outside trading hours")
                        time.sleep(60)
                        continue
                    
                    # دریافت داده جدید
                    data = self.engine.update_data()
                    if data is None:
                        time.sleep(config.LOOP_INTERVAL)
                        continue
                    
                    # تحلیل بازار
                    signal = self.engine.analyze_market(data)
                    
                    if signal:
                        logger.info("="*80)
                        logger.info(f"🎯 SIGNAL DETECTED: {signal['type']}")
                        logger.info(f"   Time: {signal['time']}")
                        logger.info(f"   Entry: {signal['entry']:.2f}")
                        logger.info(f"   SL: {signal['sl']:.2f}")
                        logger.info(f"   TP: {signal['tp']:.2f}")
                        logger.info(f"   Fib 0: {signal['fib0']:.2f}")
                        logger.info(f"   Fib 0.705: {signal['fib0705']:.2f}")
                        logger.info(f"   Fib 1: {signal['fib1']:.2f}")
                        logger.info("="*80)
                        
                        # لاگ رنگی
                        save_log("="*80, color='yellow')
                        save_log(f"🎯 SIGNAL: {signal['type']} at {signal['entry']:.2f}", color='yellow')
                        save_log(f"SL: {signal['sl']:.2f} | TP: {signal['tp']:.2f}", color='yellow')
                        
                        # اجرای سیگنال
                        if self.engine.execute_signal(signal):
                            logger.info("✅ Signal executed successfully")
                            save_log("✅ Trade executed successfully", color='green')
                            
                            # ذخیره در CSV
                            lot_size = self.engine.last_lot_size if hasattr(self.engine, 'last_lot_size') else 0
                            save_trade_to_csv({
                                'time': signal['time'],
                                'type': signal['type'],
                                'entry': signal['entry'],
                                'sl': signal['sl'],
                                'tp': signal['tp'],
                                'lot_size': lot_size,
                                'status': 'OPENED'
                            })
                        else:
                            logger.error("❌ Failed to execute signal")
                            save_log("❌ Failed to execute signal", level='error', color='red')
                    
                    # به‌روزرسانی پوزیشن‌ها
                    self.engine.update_positions()
                    
                    # استراحت
                    time.sleep(config.LOOP_INTERVAL)
                    
                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    logger.error(f"Error in main loop: {e}", exc_info=True)
                    time.sleep(config.LOOP_INTERVAL)
            
        except KeyboardInterrupt:
            logger.info("\n⚠️ Keyboard interrupt received")
        except Exception as e:
            logger.error(f"Fatal error in main loop: {e}", exc_info=True)
        finally:
            self.shutdown()
    
    def _print_status(self, iteration: int):
        """چاپ وضعیت فعلی"""
        try:
            stats = self.engine.get_statistics()
            runtime = datetime.now() - self.start_time
            
            # آمار روزانه از فایل
            daily_stats = get_daily_stats()
            
            logger.info("="*80)
            logger.info(f"📊 Status Update - Iteration #{iteration}")
            logger.info(f"   Runtime: {str(runtime).split('.')[0]}")
            logger.info(f"   Total Trades: {stats['total_trades']}")
            logger.info(f"   Open Positions: {stats['open_positions']}")
            logger.info(f"   Balance: ${stats['balance']:,.2f}")
            logger.info(f"   Equity: ${stats['equity']:,.2f}")
            logger.info(f"   Floating P/L: ${stats['profit']:,.2f}")
            logger.info(f"   Trading Allowed: {'YES' if stats['is_trading_allowed'] else 'NO'}")
            logger.info(f"   Today: {daily_stats['total_trades']} trades | Win: {daily_stats['win_trades']} | Profit: ${daily_stats['total_profit']:.2f}")
            logger.info("="*80)
            
            # لاگ رنگی
            save_log(f"📊 Status: {stats['open_positions']} open | Balance: ${stats['balance']:,.2f} | Today: {daily_stats['total_trades']} trades", color='blue')
            
        except Exception as e:
            logger.error(f"Error printing status: {e}")
    
    def _save_trade_to_csv(self, signal: Dict):
        """ذخیره معامله در CSV"""
        try:
            trade_data = {
                'time': signal['time'],
                'type': signal['type'],
                'entry': signal['entry'],
                'sl': signal['sl'],
                'tp': signal['tp'],
                'fib0': signal['fib0'],
                'fib0705': signal['fib0705'],
                'fib1': signal['fib1'],
                'fib0_time': signal['fib0_time'],
                'fib1_time': signal['fib1_time']
            }
            
            # خواندن CSV موجود یا ایجاد جدید
            try:
                df = pd.read_csv(config.TRADES_CSV_FILE)
            except FileNotFoundError:
                df = pd.DataFrame()
            
            # اضافه کردن تریدجدید
            df = pd.concat([df, pd.DataFrame([trade_data])], ignore_index=True)
            
            # ذخیره
            df.to_csv(config.TRADES_CSV_FILE, index=False)
            logger.debug(f"Trade saved to {config.TRADES_CSV_FILE}")
            
        except Exception as e:
            logger.error(f"Error saving trade to CSV: {e}")


def signal_handler(sig, frame):
    """مدیریت سیگنال Ctrl+C"""
    logger.info("\n⚠️ Received signal to stop")
    sys.exit(0)


def main():
    """تابع اصلی"""
    # ثبت signal handler
    signal.signal(signal.SIGINT, signal_handler)
    
    # ایجاد و راه‌اندازی ربات
    bot = LiveTradingBot()
    
    if not bot.initialize():
        logger.error("❌ Failed to initialize bot")
        return 1
    
    # اجرای ربات
    bot.run()
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
