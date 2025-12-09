"""
Test Script for Live Trading Bot
=================================
اسکریپت تست برای بررسی عملکرد ربات
"""

import sys
import logging
from datetime import datetime

import config
from mt5_connector import MT5Connector
from trading_engine import TradingEngine


# تنظیم logging ساده
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_mt5_connection():
    """تست اتصال به MT5"""
    print("\n" + "="*80)
    print("TEST 1: MT5 Connection")
    print("="*80)
    
    mt5 = MT5Connector()
    
    if mt5.connect():
        print("✅ MT5 Connection: SUCCESS")
        
        # دریافت اطلاعات حساب
        account_info = mt5.get_account_info()
        if account_info:
            print(f"   Account: {account_info['login']}")
            print(f"   Balance: ${account_info['balance']:,.2f}")
            print(f"   Equity: ${account_info['equity']:,.2f}")
            print(f"   Server: {account_info['server']}")
        
        mt5.disconnect()
        return True
    else:
        print("❌ MT5 Connection: FAILED")
        return False


def test_data_fetching():
    """تست دریافت داده"""
    print("\n" + "="*80)
    print("TEST 2: Data Fetching")
    print("="*80)
    
    mt5 = MT5Connector()
    
    if not mt5.connect():
        print("❌ Cannot connect to MT5")
        return False
    
    data = mt5.get_historical_data(
        symbol=config.SYMBOL,
        timeframe=config.TIMEFRAME_M15,
        bars=100
    )
    
    if data is not None and len(data) > 0:
        print(f"✅ Data Fetching: SUCCESS")
        print(f"   Bars received: {len(data)}")
        print(f"   From: {data.iloc[0]['time']}")
        print(f"   To: {data.iloc[-1]['time']}")
        print(f"   Last Close: {data.iloc[-1]['close']:.2f}")
        mt5.disconnect()
        return True
    else:
        print("❌ Data Fetching: FAILED")
        mt5.disconnect()
        return False


def test_trading_engine():
    """تست موتور معاملاتی"""
    print("\n" + "="*80)
    print("TEST 3: Trading Engine")
    print("="*80)
    
    mt5 = MT5Connector()
    
    if not mt5.connect():
        print("❌ Cannot connect to MT5")
        return False
    
    engine = TradingEngine(mt5, config)
    
    # دریافت داده
    data = engine.update_data()
    if data is None:
        print("❌ Trading Engine: Cannot fetch data")
        mt5.disconnect()
        return False
    
    print(f"✅ Trading Engine: Initialized")
    print(f"   Data bars: {len(data)}")
    
    # تحلیل بازار
    signal = engine.analyze_market(data)
    if signal:
        print(f"   🎯 Signal detected: {signal['type']}")
        print(f"      Entry: {signal['entry']:.2f}")
        print(f"      SL: {signal['sl']:.2f}")
        print(f"      TP: {signal['tp']:.2f}")
    else:
        print("   ℹ️  No signal at this moment")
    
    # آمار
    stats = engine.get_statistics()
    print(f"   Balance: ${stats['balance']:,.2f}")
    print(f"   Open Positions: {stats['open_positions']}")
    
    mt5.disconnect()
    return True


def test_lot_calculation():
    """تست محاسبه حجم"""
    print("\n" + "="*80)
    print("TEST 4: Lot Size Calculation")
    print("="*80)
    
    mt5 = MT5Connector()
    
    if not mt5.connect():
        print("❌ Cannot connect to MT5")
        return False
    
    account_info = mt5.get_account_info()
    balance = account_info['balance']
    
    # مثال: Entry 4200, SL 4150
    entry = 4200
    sl = 4150
    
    lot_size = mt5.calculate_lot_size(
        balance=balance,
        risk_percent=config.RISK_PERCENT,
        entry=entry,
        sl=sl,
        symbol=config.SYMBOL
    )
    
    risk_amount = balance * (config.RISK_PERCENT / 100)
    sl_distance = abs(entry - sl)
    potential_loss = lot_size * sl_distance * 100
    
    print(f"✅ Lot Calculation:")
    print(f"   Balance: ${balance:,.2f}")
    print(f"   Risk: {config.RISK_PERCENT}% = ${risk_amount:,.2f}")
    print(f"   Entry: {entry:.2f}")
    print(f"   SL: {sl:.2f}")
    print(f"   SL Distance: {sl_distance:.2f}")
    print(f"   Calculated Lot: {lot_size:.2f}")
    print(f"   Potential Loss: ${potential_loss:,.2f}")
    
    mt5.disconnect()
    return True


def test_safety_limits():
    """تست محدودیت‌های امنیتی"""
    print("\n" + "="*80)
    print("TEST 5: Safety Limits")
    print("="*80)
    
    mt5 = MT5Connector()
    
    if not mt5.connect():
        print("❌ Cannot connect to MT5")
        return False
    
    engine = TradingEngine(mt5, config)
    
    is_safe = engine.check_safety_limits()
    
    print(f"✅ Safety Check:")
    print(f"   Max Daily Loss: {config.MAX_DAILY_LOSS_PERCENT}%")
    print(f"   Max Drawdown: {config.MAX_DRAWDOWN_PERCENT}%")
    print(f"   Status: {'SAFE ✅' if is_safe else 'UNSAFE ⚠️'}")
    print(f"   Trading Allowed: {'YES' if engine.is_trading_allowed else 'NO'}")
    
    mt5.disconnect()
    return True


def run_all_tests():
    """اجرای تمام تست‌ها"""
    print("\n" + "="*80)
    print("🧪 Live Trading Bot - Test Suite")
    print("="*80)
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Symbol: {config.SYMBOL}")
    print(f"Timeframe: M{config.TIMEFRAME_M15}")
    print(f"Mode: {'DEMO' if config.DEMO_MODE else 'LIVE'}")
    print("="*80)
    
    tests = [
        ("MT5 Connection", test_mt5_connection),
        ("Data Fetching", test_data_fetching),
        ("Trading Engine", test_trading_engine),
        ("Lot Calculation", test_lot_calculation),
        ("Safety Limits", test_safety_limits),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            logger.error(f"Test '{name}' failed with exception: {e}", exc_info=True)
            results.append((name, False))
    
    # خلاصه نتایج
    print("\n" + "="*80)
    print("📊 Test Results Summary")
    print("="*80)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status:12} {name}")
    
    print("="*80)
    print(f"Total: {passed}/{total} tests passed")
    print("="*80)
    
    if passed == total:
        print("\n🎉 All tests passed! Bot is ready to run.")
        return 0
    else:
        print(f"\n⚠️ {total - passed} test(s) failed. Please fix issues before running bot.")
        return 1


if __name__ == "__main__":
    sys.exit(run_all_tests())
