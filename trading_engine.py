"""
Live Trading Bot - Main Trading Logic
======================================
ربات معامله‌گری زنده با منطق مشابه بک‌تست
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
from typing import Dict, List, Optional
import time

from fibo_calculate_gold import fibonacci_retracement
from get_legs_gold import get_legs
from swing_gold import get_swing_points

logger = logging.getLogger(__name__)


class BotState:
    """وضعیت ربات برای ردیابی سیگنال‌ها"""
    def __init__(self):
        self.reset()

    def reset(self):
        self.fib_levels = None
        self.first_touch = False
        self.first_touch_value = None
        self.second_touch = False
        self.second_touch_value = None
        self.fib0_time = None
        self.fib1_time = None
        self.fib0_price = None
        self.fib1_price = None


class TradingEngine:
    """موتور معامله‌گری اصلی"""
    
    def __init__(self, mt5_connector, config):
        """
        Parameters:
        -----------
        mt5_connector : MT5Connector
            کانکتور MT5
        config : module
            ماژول تنظیمات
        """
        self.mt5 = mt5_connector
        self.config = config
        self.state = BotState()
        self.last_swing_type = None
        self.last_candle_time = None
        
        # آمار
        self.total_trades = 0
        self.wins = 0
        self.losses = 0
        self.open_positions = []
        self.closed_positions = []
        
        # Safety
        self.daily_start_balance = None
        self.peak_balance = None
        self.is_trading_allowed = True
        
        logger.info("Trading Engine initialized")
    
    def update_data(self) -> Optional[pd.DataFrame]:
        """دریافت و آپدیت داده‌های بازار"""
        try:
            data = self.mt5.get_historical_data(
                symbol=self.config.SYMBOL,
                timeframe=self.config.TIMEFRAME_M15,
                bars=self.config.BARS_TO_FETCH
            )
            
            if data is None or len(data) == 0:
                logger.error("Failed to fetch market data")
                return None
            
            # بررسی کندل جدید
            if self.config.CHECK_NEW_CANDLE:
                current_candle_time = data.iloc[-1]['time']
                if self.last_candle_time is not None:
                    if current_candle_time <= self.last_candle_time:
                        logger.debug("No new candle yet")
                        return None
                self.last_candle_time = current_candle_time
            
            return data
            
        except Exception as e:
            logger.error(f"Error updating data: {e}")
            return None
    
    def check_safety_limits(self) -> bool:
        """بررسی محدودیت‌های امنیتی"""
        try:
            account_info = self.mt5.get_account_info()
            if not account_info:
                logger.error("Cannot get account info for safety check")
                return False
            
            current_balance = account_info['balance']
            current_equity = account_info['equity']
            
            # تنظیم peak و daily start
            if self.peak_balance is None:
                self.peak_balance = current_equity
            else:
                self.peak_balance = max(self.peak_balance, current_equity)
            
            if self.daily_start_balance is None:
                self.daily_start_balance = current_balance
            
            # بررسی ضرر روزانه
            if self.config.ENABLE_MAX_DAILY_LOSS:
                daily_loss = ((self.daily_start_balance - current_equity) / self.daily_start_balance) * 100
                if daily_loss > self.config.MAX_DAILY_LOSS_PERCENT:
                    logger.warning(f"⚠️ Daily loss limit reached: {daily_loss:.2f}%")
                    self.is_trading_allowed = False
                    return False
            
            # بررسی drawdown کل
            if self.config.ENABLE_MAX_DRAWDOWN:
                drawdown = ((self.peak_balance - current_equity) / self.peak_balance) * 100
                if drawdown > self.config.MAX_DRAWDOWN_PERCENT:
                    logger.warning(f"⚠️ Max drawdown reached: {drawdown:.2f}%")
                    self.is_trading_allowed = False
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking safety limits: {e}")
            return False
    
    def check_trading_hours(self) -> bool:
        """بررسی ساعات معاملاتی"""
        if self.config.TRADING_START_HOUR is None:
            return True
        
        now = datetime.utcnow()
        current_hour = now.hour
        
        if self.config.TRADING_END_HOUR > self.config.TRADING_START_HOUR:
            # عادی: مثلاً 7 تا 21
            return self.config.TRADING_START_HOUR <= current_hour < self.config.TRADING_END_HOUR
        else:
            # شبانه: مثلاً 21 تا 7
            return current_hour >= self.config.TRADING_START_HOUR or current_hour < self.config.TRADING_END_HOUR
    
    def analyze_market(self, data: pd.DataFrame) -> Optional[Dict]:
        """
        تحلیل بازار و تولید سیگنال
        
        Returns:
        --------
        Dict یا None
            اگر سیگنال باشد: {'type': 'BUY'/'SELL', 'entry': float, 'sl': float, 'tp': float, ...}
        """
        try:
            current_idx = len(data) - 1
            current_candle = data.iloc[current_idx]
            
            # محاسبه legs
            legs = get_legs(data=data, custom_threshold=self.config.THRESHOLD)
            
            if len(legs) < 2:
                return None
            
            # استفاده از 2 یا 3 leg آخر
            if len(legs) >= 3:
                legs = legs[-3:]
            else:
                legs = legs[-2:]
            
            # بررسی swing
            swing_type, is_swing = get_swing_points(
                data=data,
                legs=legs,
                min_candles=self.config.MIN_CANDLES
            )
            
            # Phase 1: ایجاد Fibonacci
            if is_swing:
                should_create_fib = False
                
                if swing_type == 'bullish':
                    if len(legs) >= 3:
                        should_create_fib = current_candle['close'] > legs[1]['start_value']
                    else:
                        should_create_fib = True
                    
                    if should_create_fib and (not self.state.fib_levels or self.last_swing_type != swing_type):
                        self.state.reset()
                        if len(legs) >= 3:
                            self.state.fib_levels = fibonacci_retracement(
                                start_price=legs[2]['end_value'],
                                end_price=legs[2]['start_value']
                            )
                            self.state.fib0_time = data.iloc[legs[2]['end']]['time']
                            self.state.fib1_time = data.iloc[legs[2]['start']]['time']
                            self.state.fib0_price = legs[2]['end_value']
                            self.state.fib1_price = legs[2]['start_value']
                        else:
                            self.state.fib_levels = fibonacci_retracement(
                                start_price=legs[1]['end_value'],
                                end_price=legs[1]['start_value']
                            )
                            self.state.fib0_time = data.iloc[legs[1]['end']]['time']
                            self.state.fib1_time = data.iloc[legs[1]['start']]['time']
                            self.state.fib0_price = legs[1]['end_value']
                            self.state.fib1_price = legs[1]['start_value']
                        
                        self.last_swing_type = swing_type
                        logger.info(f"📊 BULLISH Fibonacci created: {self.state.fib0_price:.2f} → {self.state.fib1_price:.2f}")
                
                elif swing_type == 'bearish':
                    if len(legs) >= 3:
                        should_create_fib = current_candle['close'] < legs[1]['start_value']
                    else:
                        should_create_fib = True
                    
                    if should_create_fib and (not self.state.fib_levels or self.last_swing_type != swing_type):
                        self.state.reset()
                        if len(legs) >= 3:
                            self.state.fib_levels = fibonacci_retracement(
                                start_price=legs[2]['end_value'],
                                end_price=legs[2]['start_value']
                            )
                            self.state.fib0_time = data.iloc[legs[2]['end']]['time']
                            self.state.fib1_time = data.iloc[legs[2]['start']]['time']
                            self.state.fib0_price = legs[2]['end_value']
                            self.state.fib1_price = legs[2]['start_value']
                        else:
                            self.state.fib_levels = fibonacci_retracement(
                                start_price=legs[1]['end_value'],
                                end_price=legs[1]['start_value']
                            )
                            self.state.fib0_time = data.iloc[legs[1]['end']]['time']
                            self.state.fib1_time = data.iloc[legs[1]['start']]['time']
                            self.state.fib0_price = legs[1]['end_value']
                            self.state.fib1_price = legs[1]['start_value']
                        
                        self.last_swing_type = swing_type
                        logger.info(f"📊 BEARISH Fibonacci created: {self.state.fib0_price:.2f} → {self.state.fib1_price:.2f}")
            
            # Phase 2: به‌روزرسانی Fibonacci و بررسی تاچ
            if self.state.fib_levels:
                if self.last_swing_type == 'bullish':
                    # آپدیت fib 0 اگر high جدید بالاتر رفت
                    if current_candle['high'] > self.state.fib_levels['0.0']:
                        self.state.fib_levels = fibonacci_retracement(
                            start_price=current_candle['high'],
                            end_price=self.state.fib_levels['1.0']
                        )
                        self.state.fib0_time = current_candle['time']
                        self.state.fib0_price = current_candle['high']
                        logger.debug(f"Fib 0 updated: {self.state.fib0_price:.2f}")
                    
                    # اگر پایین تر از fib 1 رفت، reset
                    elif current_candle['low'] < self.state.fib_levels['1.0']:
                        logger.debug("Price broke below Fib 1.0, resetting")
                        self.state.reset()
                        self.last_swing_type = None
                    
                    # بررسی تاچ به 0.705
                    elif current_candle['low'] <= self.state.fib_levels['0.705'] * (1 + self.config.FIB_TOLERANCE):
                        if not self.state.first_touch:
                            self.state.first_touch_value = current_candle
                            self.state.first_touch = True
                            logger.debug("First touch detected (BULLISH)")
                        elif self.state.first_touch and not self.state.second_touch:
                            if current_candle['status'] != self.state.first_touch_value['status']:
                                self.state.second_touch_value = current_candle
                                self.state.second_touch = True
                                logger.info("✅ Second touch confirmed (BULLISH)")
                
                elif self.last_swing_type == 'bearish':
                    # آپدیت fib 0 اگر low جدید پایین تر رفت
                    if current_candle['low'] < self.state.fib_levels['0.0']:
                        self.state.fib_levels = fibonacci_retracement(
                            start_price=current_candle['low'],
                            end_price=self.state.fib_levels['1.0']
                        )
                        self.state.fib0_time = current_candle['time']
                        self.state.fib0_price = current_candle['low']
                        logger.debug(f"Fib 0 updated: {self.state.fib0_price:.2f}")
                    
                    # اگر بالاتر از fib 1 رفت، reset
                    elif current_candle['high'] > self.state.fib_levels['1.0']:
                        logger.debug("Price broke above Fib 1.0, resetting")
                        self.state.reset()
                        self.last_swing_type = None
                    
                    # بررسی تاچ به 0.705
                    elif current_candle['high'] >= self.state.fib_levels['0.705'] * (1 - self.config.FIB_TOLERANCE):
                        if not self.state.first_touch:
                            self.state.first_touch_value = current_candle
                            self.state.first_touch = True
                            logger.debug("First touch detected (BEARISH)")
                        elif self.state.first_touch and not self.state.second_touch:
                            if current_candle['status'] != self.state.first_touch_value['status']:
                                self.state.second_touch_value = current_candle
                                self.state.second_touch = True
                                logger.info("✅ Second touch confirmed (BEARISH)")
            
            # تولید سیگنال BUY
            if self.last_swing_type == 'bullish' and self.state.second_touch:
                entry_price = float(current_candle['close'])
                candidate_sl = self.state.fib_levels['1.0']
                
                if candidate_sl < entry_price:
                    stop = float(candidate_sl)
                    stop_distance = entry_price - stop
                    tp = entry_price + (stop_distance * self.config.WIN_RATIO)
                    
                    signal = {
                        'type': 'BUY',
                        'entry': entry_price,
                        'sl': stop,
                        'tp': tp,
                        'fib0': self.state.fib_levels['0.0'],
                        'fib0705': self.state.fib_levels['0.705'],
                        'fib1': self.state.fib_levels['1.0'],
                        'fib0_time': self.state.fib0_time,
                        'fib1_time': self.state.fib1_time,
                        'time': current_candle['time']
                    }
                    
                    # Reset بعد از سیگنال
                    self.state.reset()
                    self.last_swing_type = None
                    
                    return signal
            
            # تولید سیگنال SELL
            if self.last_swing_type == 'bearish' and self.state.second_touch:
                entry_price = float(current_candle['close'])
                candidate_sl = self.state.fib_levels['1.0']
                
                if candidate_sl > entry_price:
                    stop = float(candidate_sl)
                    stop_distance = stop - entry_price
                    tp = entry_price - (stop_distance * self.config.WIN_RATIO)
                    
                    signal = {
                        'type': 'SELL',
                        'entry': entry_price,
                        'sl': stop,
                        'tp': tp,
                        'fib0': self.state.fib_levels['0.0'],
                        'fib0705': self.state.fib_levels['0.705'],
                        'fib1': self.state.fib_levels['1.0'],
                        'fib0_time': self.state.fib0_time,
                        'fib1_time': self.state.fib1_time,
                        'time': current_candle['time']
                    }
                    
                    # Reset بعد از سیگنال
                    self.state.reset()
                    self.last_swing_type = None
                    
                    return signal
            
            return None
            
        except Exception as e:
            logger.error(f"Error analyzing market: {e}", exc_info=True)
            return None
    
    def execute_signal(self, signal: Dict) -> bool:
        """
        اجرای سیگنال و باز کردن معامله
        
        Parameters:
        -----------
        signal : Dict
            سیگنال معاملاتی
        """
        try:
            # دریافت موجودی
            account_info = self.mt5.get_account_info()
            if not account_info:
                logger.error("Cannot get account info")
                return False
            
            balance = account_info['balance']
            
            # محاسبه حجم
            lot_size = self.mt5.calculate_lot_size(
                balance=balance,
                risk_percent=self.config.RISK_PERCENT,
                entry=signal['entry'],
                sl=signal['sl'],
                symbol=self.config.SYMBOL
            )
            
            if lot_size <= 0:
                logger.error("Invalid lot size")
                return False
            
            # ذخیره lot_size برای استفاده در main.py
            self.last_lot_size = lot_size
            
            # باز کردن معامله
            result = self.mt5.open_trade(
                symbol=self.config.SYMBOL,
                order_type=signal['type'],
                entry=signal['entry'],
                sl=signal['sl'],
                tp=signal['tp'],
                lot_size=lot_size,
                comment=f"Bot {signal['type']}",
                magic=234000,
                dry_run=self.config.DRY_RUN
            )
            
            if result:
                self.total_trades += 1
                self.open_positions.append({
                    **result,
                    'signal': signal,
                    'lot_size': lot_size
                })
                
                logger.info(f"🚀 {signal['type']} Position Opened:")
                logger.info(f"   Entry: {signal['entry']:.2f}")
                logger.info(f"   SL: {signal['sl']:.2f}")
                logger.info(f"   TP: {signal['tp']:.2f}")
                logger.info(f"   Lot Size: {lot_size:.2f}")
                logger.info(f"   Risk: {self.config.RISK_PERCENT}%")
                
                return True
            else:
                logger.error("Failed to open position")
                return False
                
        except Exception as e:
            logger.error(f"Error executing signal: {e}")
            return False
    
    def update_positions(self):
        """به‌روزرسانی وضعیت پوزیشن‌ها"""
        try:
            # دریافت پوزیشن‌های باز از MT5
            mt5_positions = self.mt5.get_open_positions(symbol=self.config.SYMBOL, magic=234000)
            mt5_tickets = {pos['ticket'] for pos in mt5_positions}
            
            # بررسی پوزیشن‌های بسته شده
            for pos in self.open_positions[:]:
                if pos['ticket'] not in mt5_tickets and pos['ticket'] != 0:  # 0 = dry run
                    # پوزیشن بسته شده - دریافت جزئیات از history
                    from save_file_gold import save_position_close, log as save_log
                    
                    # تلاش برای دریافت اطلاعات دقیق از history
                    deals = self.mt5.get_deal_history(ticket=pos['ticket'])
                    profit = 0
                    exit_price = 0
                    reason = 'UNKNOWN'
                    
                    if deals and len(deals) > 0:
                        # آخرین deal معمولاً close است
                        close_deal = deals[-1]
                        profit = close_deal.get('profit', 0)
                        exit_price = close_deal.get('price', 0)
                        
                        # تشخیص دلیل بسته شدن
                        if abs(exit_price - pos['signal']['sl']) < 1.0:  # نزدیک به SL
                            reason = 'SL'
                            self.losses += 1
                        elif abs(exit_price - pos['signal']['tp']) < 1.0:  # نزدیک به TP
                            reason = 'TP'
                            self.wins += 1
                        else:
                            reason = 'MANUAL'
                    
                    # ذخیره در فایل
                    save_position_close({
                        'time': datetime.now(),
                        'ticket': pos['ticket'],
                        'type': pos['signal']['type'],
                        'entry': pos['signal']['entry'],
                        'exit': exit_price,
                        'lot_size': pos.get('lot_size', 0),
                        'profit': profit,
                        'reason': reason
                    })
                    
                    # حذف از open positions
                    self.open_positions.remove(pos)
                    self.closed_positions.append({
                        **pos,
                        'close_time': datetime.now(),
                        'profit': profit,
                        'reason': reason
                    })
                    
                    # لاگ رنگی
                    color = 'green' if profit > 0 else 'red'
                    save_log(f"📊 Position #{pos['ticket']} closed: {reason} | Profit: ${profit:.2f}", color=color)
                    logger.info(f"Position #{pos['ticket']} closed - Profit: ${profit:.2f} ({reason})")
            
        except Exception as e:
            logger.error(f"Error updating positions: {e}")
    
    def get_statistics(self) -> Dict:
        """دریافت آمار معاملات"""
        account_info = self.mt5.get_account_info()
        
        return {
            'total_trades': self.total_trades,
            'open_positions': len(self.open_positions),
            'closed_positions': len(self.closed_positions),
            'balance': account_info['balance'] if account_info else 0,
            'equity': account_info['equity'] if account_info else 0,
            'profit': account_info['profit'] if account_info else 0,
            'is_trading_allowed': self.is_trading_allowed
        }
