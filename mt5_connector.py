"""
MT5 Connector for Live Trading Bot
===================================
اتصال به متاتریدر 5 و مدیریت معاملات
"""

import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime
import logging
from typing import Optional, Dict, List
import time

logger = logging.getLogger(__name__)


class MT5Connector:
    """کلاس اتصال به MT5 و مدیریت معاملات
    
    نکته: MT5 بدون نیاز به account/password/server متصل می‌شود
    فقط باید MT5 Terminal باز و لاگین شده باشد
    """
    
    def __init__(self):
        self.connected = False
        
    def connect(self) -> bool:
        """اتصال به MT5"""
        try:
            if not mt5.initialize():
                logger.error(f"MT5 initialize failed: {mt5.last_error()}")
                return False
            
            account_info = mt5.account_info()
            if account_info is None:
                logger.error("Failed to get account info - Make sure MT5 Terminal is open and logged in")
                mt5.shutdown()
                return False
            
            self.connected = True
            logger.info(f"✅ Connected to MT5")
            logger.info(f"   Account: {account_info.login}")
            logger.info(f"   Balance: ${account_info.balance:,.2f}")
            logger.info(f"   Equity: ${account_info.equity:,.2f}")
            logger.info(f"   Server: {account_info.server}")
            
            return True
            
        except Exception as e:
            logger.error(f"Connection error: {e}")
            return False
    
    def disconnect(self):
        """قطع اتصال از MT5"""
        if self.connected:
            mt5.shutdown()
            self.connected = False
            logger.info("Disconnected from MT5")
    
    def get_account_info(self) -> Optional[Dict]:
        """دریافت اطلاعات حساب"""
        try:
            account_info = mt5.account_info()
            if account_info is None:
                return None
            
            return {
                'login': account_info.login,
                'balance': account_info.balance,
                'equity': account_info.equity,
                'margin': account_info.margin,
                'free_margin': account_info.margin_free,
                'profit': account_info.profit,
                'server': account_info.server,
                'currency': account_info.currency
            }
        except Exception as e:
            logger.error(f"Error getting account info: {e}")
            return None
    
    def get_historical_data(self, symbol: str, timeframe: int, bars: int) -> Optional[pd.DataFrame]:
        """
        دریافت داده‌های تاریخی
        
        Parameters:
        -----------
        symbol : str
            نماد (مثلاً XAUUSD)
        timeframe : int
            تایم‌فریم (مثلاً 15 برای M15)
        bars : int
            تعداد کندل
        """
        try:
            # تبدیل timeframe به فرمت MT5
            if timeframe == 1:
                mt5_timeframe = mt5.TIMEFRAME_M1
            elif timeframe == 5:
                mt5_timeframe = mt5.TIMEFRAME_M5
            elif timeframe == 15:
                mt5_timeframe = mt5.TIMEFRAME_M15
            elif timeframe == 30:
                mt5_timeframe = mt5.TIMEFRAME_M30
            elif timeframe == 60:
                mt5_timeframe = mt5.TIMEFRAME_H1
            elif timeframe == 240:
                mt5_timeframe = mt5.TIMEFRAME_H4
            elif timeframe == 1440:
                mt5_timeframe = mt5.TIMEFRAME_D1
            else:
                logger.error(f"Unsupported timeframe: {timeframe}")
                return None
            
            # دریافت داده
            rates = mt5.copy_rates_from_pos(symbol, mt5_timeframe, 0, bars)
            
            if rates is None or len(rates) == 0:
                logger.error(f"Failed to get rates: {mt5.last_error()}")
                return None
            
            # تبدیل به DataFrame
            df = pd.DataFrame(rates)
            df['time'] = pd.to_datetime(df['time'], unit='s')
            
            # اضافه کردن ستون status
            df['status'] = np.where(df['open'] > df['close'], 'bearish', 'bullish')
            
            logger.debug(f"Fetched {len(df)} bars for {symbol}")
            
            return df
            
        except Exception as e:
            logger.error(f"Error fetching historical data: {e}")
            return None
    
    def calculate_lot_size(self, balance: float, risk_percent: float, entry: float, sl: float, symbol: str = "XAUUSD") -> float:
        """
        محاسبه حجم معامله بر اساس ریسک
        
        Parameters:
        -----------
        balance : float
            موجودی حساب
        risk_percent : float
            درصد ریسک
        entry : float
            قیمت ورود
        sl : float
            استاپ لاس
        symbol : str
            نماد
        """
        try:
            # مقدار ریسک به دلار
            risk_amount = balance * (risk_percent / 100)
            
            # فاصله استاپ
            sl_distance = abs(entry - sl)
            
            # برای طلا: هر 1 لات = 100 اونس
            # هر 1 دلار حرکت = 100 دلار سود/زیان
            lot_size = risk_amount / (sl_distance * 100)
            
            # گرد کردن به 2 رقم اعشار
            lot_size = round(lot_size, 2)
            
            # حداقل و حداکثر لات
            symbol_info = mt5.symbol_info(symbol)
            if symbol_info:
                min_lot = symbol_info.volume_min
                max_lot = symbol_info.volume_max
                lot_step = symbol_info.volume_step
                
                # اعمال محدودیت‌ها
                lot_size = max(min_lot, min(lot_size, max_lot))
                
                # گرد کردن به step
                lot_size = round(lot_size / lot_step) * lot_step
            
            return lot_size
            
        except Exception as e:
            logger.error(f"Error calculating lot size: {e}")
            return 0.01  # حداقل لات
    
    def open_trade(self, symbol: str, order_type: str, entry: float, sl: float, tp: float, 
                   lot_size: float, comment: str = "", magic: int = 234000, dry_run: bool = False) -> Optional[Dict]:
        """
        باز کردن معامله جدید
        
        Parameters:
        -----------
        symbol : str
            نماد
        order_type : str
            'BUY' یا 'SELL'
        entry : float
            قیمت ورود (فعلاً از قیمت فعلی استفاده می‌شود)
        sl : float
            استاپ لاس
        tp : float
            تیک پرافیت
        lot_size : float
            حجم معامله
        comment : str
            توضیحات
        magic : int
            شماره منحصر به فرد
        dry_run : bool
            شبیه‌سازی بدون باز کردن واقعی
        """
        try:
            if dry_run:
                logger.info(f"[DRY RUN] {order_type} {lot_size} lots {symbol} @ {entry:.2f}, SL: {sl:.2f}, TP: {tp:.2f}")
                return {
                    'ticket': 0,
                    'type': order_type,
                    'symbol': symbol,
                    'volume': lot_size,
                    'entry': entry,
                    'sl': sl,
                    'tp': tp,
                    'time': datetime.now(),
                    'comment': comment,
                    'dry_run': True
                }
            
            # تعیین نوع سفارش
            if order_type.upper() == 'BUY':
                trade_type = mt5.ORDER_TYPE_BUY
                price = mt5.symbol_info_tick(symbol).ask
            elif order_type.upper() == 'SELL':
                trade_type = mt5.ORDER_TYPE_SELL
                price = mt5.symbol_info_tick(symbol).bid
            else:
                logger.error(f"Invalid order type: {order_type}")
                return None
            
            # ایجاد request
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": lot_size,
                "type": trade_type,
                "price": price,
                "sl": sl,
                "tp": tp,
                "magic": magic,
                "comment": comment,
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            # ارسال سفارش
            result = mt5.order_send(request)
            
            if result is None:
                logger.error(f"Order send failed: {mt5.last_error()}")
                return None
            
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"Order failed: retcode={result.retcode}, comment={result.comment}")
                return None
            
            logger.info(f"✅ {order_type} opened: Ticket #{result.order}, {lot_size} lots @ {result.price:.2f}")
            
            return {
                'ticket': result.order,
                'type': order_type,
                'symbol': symbol,
                'volume': lot_size,
                'entry': result.price,
                'sl': sl,
                'tp': tp,
                'time': datetime.now(),
                'comment': comment,
                'dry_run': False
            }
            
        except Exception as e:
            logger.error(f"Error opening trade: {e}")
            return None
    
    def get_open_positions(self, symbol: str = None, magic: int = None) -> List[Dict]:
        """
        دریافت پوزیشن‌های باز
        
        Parameters:
        -----------
        symbol : str
            فیلتر بر اساس نماد
        magic : int
            فیلتر بر اساس magic number
        """
        try:
            positions = mt5.positions_get(symbol=symbol) if symbol else mt5.positions_get()
            
            if positions is None:
                return []
            
            result = []
            for pos in positions:
                # فیلتر magic number
                if magic is not None and pos.magic != magic:
                    continue
                
                result.append({
                    'ticket': pos.ticket,
                    'time': datetime.fromtimestamp(pos.time),
                    'type': 'BUY' if pos.type == mt5.ORDER_TYPE_BUY else 'SELL',
                    'symbol': pos.symbol,
                    'volume': pos.volume,
                    'entry': pos.price_open,
                    'sl': pos.sl,
                    'tp': pos.tp,
                    'current_price': pos.price_current,
                    'profit': pos.profit,
                    'swap': pos.swap,
                    'comment': pos.comment,
                    'magic': pos.magic
                })
            
            return result
            
        except Exception as e:
            logger.error(f"Error getting positions: {e}")
            return []
    
    def close_position(self, ticket: int, dry_run: bool = False) -> bool:
        """
        بستن پوزیشن
        
        Parameters:
        -----------
        ticket : int
            شماره تیکت
        dry_run : bool
            شبیه‌سازی
        """
        try:
            if dry_run:
                logger.info(f"[DRY RUN] Close position #{ticket}")
                return True
            
            # دریافت اطلاعات پوزیشن
            positions = mt5.positions_get(ticket=ticket)
            if not positions or len(positions) == 0:
                logger.warning(f"Position #{ticket} not found")
                return False
            
            position = positions[0]
            
            # تعیین نوع سفارش بستن
            if position.type == mt5.ORDER_TYPE_BUY:
                close_type = mt5.ORDER_TYPE_SELL
                price = mt5.symbol_info_tick(position.symbol).bid
            else:
                close_type = mt5.ORDER_TYPE_BUY
                price = mt5.symbol_info_tick(position.symbol).ask
            
            # ایجاد request
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": position.symbol,
                "volume": position.volume,
                "type": close_type,
                "position": ticket,
                "price": price,
                "magic": position.magic,
                "comment": "close position",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            # ارسال
            result = mt5.order_send(request)
            
            if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"Failed to close position #{ticket}: {result.comment if result else 'Unknown error'}")
                return False
            
            logger.info(f"✅ Position #{ticket} closed")
            return True
            
        except Exception as e:
            logger.error(f"Error closing position: {e}")
            return False
    
    def modify_position(self, ticket: int, new_sl: float = None, new_tp: float = None, dry_run: bool = False) -> bool:
        """
        تغییر SL/TP پوزیشن
        
        Parameters:
        -----------
        ticket : int
            شماره تیکت
        new_sl : float
            استاپ لاس جدید
        new_tp : float
            تیک پرافیت جدید
        dry_run : bool
            شبیه‌سازی
        """
        try:
            if dry_run:
                logger.info(f"[DRY RUN] Modify position #{ticket}, SL: {new_sl}, TP: {new_tp}")
                return True
            
            # دریافت پوزیشن
            positions = mt5.positions_get(ticket=ticket)
            if not positions or len(positions) == 0:
                logger.warning(f"Position #{ticket} not found")
                return False
            
            position = positions[0]
            
            # استفاده از مقادیر فعلی اگر جدید داده نشده
            sl = new_sl if new_sl is not None else position.sl
            tp = new_tp if new_tp is not None else position.tp
            
            # ایجاد request
            request = {
                "action": mt5.TRADE_ACTION_SLTP,
                "symbol": position.symbol,
                "position": ticket,
                "sl": sl,
                "tp": tp,
            }
            
            # ارسال
            result = mt5.order_send(request)
            
            if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"Failed to modify position #{ticket}: {result.comment if result else 'Unknown error'}")
                return False
            
            logger.info(f"✅ Position #{ticket} modified: SL={sl:.2f}, TP={tp:.2f}")
            return True
            
        except Exception as e:
            logger.error(f"Error modifying position: {e}")
            return False
    
    def get_deal_history(self, ticket: int = None, days: int = 7) -> List[Dict]:
        """
        دریافت تاریخچه معاملات
        
        Parameters:
        -----------
        ticket : int
            شماره پوزیشن (اگر None باشد، همه معاملات)
        days : int
            تعداد روز گذشته
        
        Returns:
        --------
        List[Dict]: لیست معاملات
        """
        try:
            from datetime import datetime, timedelta
            
            # بازه زمانی
            to_date = datetime.now()
            from_date = to_date - timedelta(days=days)
            
            # دریافت deals
            if ticket:
                deals = mt5.history_deals_get(position=ticket)
            else:
                deals = mt5.history_deals_get(from_date, to_date)
            
            if deals is None or len(deals) == 0:
                return []
            
            # تبدیل به list of dict
            result = []
            for deal in deals:
                result.append({
                    'ticket': deal.ticket,
                    'order': deal.order,
                    'time': datetime.fromtimestamp(deal.time),
                    'type': deal.type,
                    'entry': deal.entry,
                    'position_id': deal.position_id,
                    'volume': deal.volume,
                    'price': deal.price,
                    'commission': deal.commission,
                    'swap': deal.swap,
                    'profit': deal.profit,
                    'symbol': deal.symbol,
                    'comment': deal.comment,
                    'magic': deal.magic
                })
            
            return result
            
        except Exception as e:
            logger.error(f"Error getting deal history: {e}")
            return []
