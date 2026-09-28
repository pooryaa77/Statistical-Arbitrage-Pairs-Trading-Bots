import os
import time
import logging
import math
import subprocess
import platform
import numpy as np
import pandas as pd
import MetaTrader5 as mt5
from datetime import datetime, timezone

# =============================================================================
# 1. CONTROL PARAMETERS & CONFIGURATION HEAD
# =============================================================================

# --- MT5 Terminal Connection Settings ---
MT5_PATH = r"C:\Alpari MT5_B\terminal64.exe"
MT5_LOGIN = int(os.getenv("MT5_LOGIN", "0"))         # Set to your account number (must be an integer)
MT5_PASSWORD = os.getenv("MT5_PASSWORD", "")     # Set to your password
MT5_SERVER = "Alpari-MT5-Demo" # Set to your broker's server name

# --- Global Trading Parameters ---
MAGIC_NUMBER = 0
MAX_LOTS = 5.0           # <--- NEW: Absolute maximum lot size allowed per trade
MAX_SPREAD_PIPS = 6.0    # Abort entry if live bid-ask spread > 3 pips
Z_ENTRY = 2.0            # Z-Score entry threshold
Z_TP = 0.0               # Z-Score take profit (mean reversion)
Z_SL = 3.5               # Z-Score stop loss (regime break)
LOOKBACK_WINDOW = 30     # Rolling window for Mean and StdDev

# --- Module A: 2-Asset Pairs Config (15M & 1H Timeframes) ---
# Format: "PairName": {"active": bool, "tf": str, "leg1": str, "leg2": str, "hedge_ratio": float, "risk_pct": float}
PAIRS_CONFIG = {
    # 1H Timeframe Pairs
    "CADJPY_NZDJPY": {"active": True, "tf": "1h", "leg1": "CADJPY", "leg2": "NZDJPY", "hedge_ratio": 1.03, "risk_pct": 1.0},
    "USDDKK_USDNOK": {"active": True, "tf": "1h", "leg1": "USDDKK", "leg2": "USDNOK", "hedge_ratio": 0.51, "risk_pct": 1.0},
    "CADCHF_NZDCHF": {"active": True, "tf": "1h", "leg1": "CADCHF", "leg2": "NZDCHF", "hedge_ratio": 1.038, "risk_pct": 1.0},
    
    # 15M Timeframe Pairs
    "NZDCAD_NZDCHF": {"active": True, "tf": "15m", "leg1": "NZDCAD", "leg2": "NZDCHF", "hedge_ratio": 2.79, "risk_pct": 1.0},
    "AUDCHF_AUDNZD": {"active": True, "tf": "15m", "leg1": "AUDCHF", "leg2": "AUDNZD", "hedge_ratio": 0.315, "risk_pct": 1.0},
    "USDSEK_USDZAR": {"active": True, "tf": "15m", "leg1": "USDSEK", "leg2": "USDZAR", "hedge_ratio": 0.42, "risk_pct": 1.0},

    # 5M Timeframe Pairs
    "NZDCAD_NZDCHF_5M": {"active": True, "tf": "5m", "leg1": "NZDCAD", "leg2": "NZDCHF", "hedge_ratio": 2.79, "risk_pct": 1.0},
    "AUDCHF_AUDNZD_5M": {"active": True, "tf": "5m", "leg1": "AUDCHF", "leg2": "AUDNZD", "hedge_ratio": 0.315, "risk_pct": 1.0},
}

# --- Module B: 3-Asset Triad Config (Daily Timeframe) ---
# Format: "TriadName": {"active": bool, "tf": str, "anomaly": str, "anchor1": str, "anchor2": str, "hr_ab": float, "hr_ac": float, "risk_pct": float}
TRIADS_CONFIG = {
    "JPY_TRIAD": {
        "active": True, 
        "tf": "1d", 
        "anomaly": "CADJPY", 
        "anchor1": "EURJPY", 
        "anchor2": "AUDJPY", 
        "hr_ab": 0.54, 
        "hr_ac": 0.728, 
        "risk_pct": 5
    }
}

# =============================================================================
# 2. LOGGING SETUP
# =============================================================================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler("statarb_execution.log"), 
        logging.StreamHandler()
    ]
)

# =============================================================================
# 3. BROKER API WRAPPER (MT5)
# =============================================================================
class MT5Broker:
    def __init__(self, path=MT5_PATH, login=MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER):
        self.path = path
        self.login = login
        self.password = password
        self.server = server

    def connect(self, attempts=4, wait_sec=2.5, allow_fallback=True):
        """Launches MT5 in portable mode and attempts to log in."""
        
        # 1. Attempt to launch the terminal in portable mode
        if self.path and os.path.exists(self.path):
            try:
                logging.info(f"Attempting to launch MT5 portable mode at: {self.path}")
                subprocess.Popen([self.path, "/portable"], close_fds=(platform.system() != "Windows"))
                time.sleep(1.0) # Give it a second to spin up
            except Exception as e:
                logging.warning(f"Failed to auto-start MT5 process: {e}")
        elif self.path:
            raise RuntimeError(f"MT5_PATH points to a non-existent file: {self.path}")

        # Helper function for initialization
        def _try_init(use_path=True):
            kwargs = {}
            if use_path and self.path: kwargs["path"] = self.path
            if self.login: kwargs["login"] = int(self.login)
            if self.password: kwargs["password"] = self.password
            if self.server: kwargs["server"] = self.server
            
            ok = mt5.initialize(**kwargs)
            return ok, (None if ok else mt5.last_error())

        last_err = None

        # 2. Try initializing with the specific path
        for i in range(1, attempts + 1):
            ok, err = _try_init(use_path=True)
            if ok:
                acc = mt5.account_info()
                if acc:
                    logging.info(f"MT5 Connected (Path): login={acc.login} server={acc.server}")
                    return True
                else:
                    logging.warning("MT5 initialized but no account_info found.")
            
            last_err = err
            logging.warning(f"MT5 initialize attempt {i}/{attempts} failed: {err}")
            try: mt5.shutdown()
            except: pass
            time.sleep(wait_sec)

        # 3. Fallback: Try attaching to whatever terminal is already active in memory
        if allow_fallback:
            logging.info("Falling back to attach to active MT5 session without path...")
            for i in range(1, 3):
                ok, err = _try_init(use_path=False)
                if ok:
                    acc = mt5.account_info()
                    if acc:
                        logging.info(f"MT5 Connected (Fallback): login={acc.login} server={acc.server}")
                        return True
                
                last_err = err
                logging.warning(f"Fallback initialize attempt {i}/2 failed: {err}")
                try: mt5.shutdown()
                except: pass
                time.sleep(wait_sec)

        raise RuntimeError(f"Critical Error: mt5.initialize failed after all retries. Last error: {last_err}")

    def get_tf_constant(self, tf_str):
        mapping = {
            "5m": mt5.TIMEFRAME_M5,
            "15m": mt5.TIMEFRAME_M15,
            "1h": mt5.TIMEFRAME_H1,
            "1d": mt5.TIMEFRAME_D1
        }
        return mapping.get(tf_str.lower(), mt5.TIMEFRAME_M15)

    def get_close_prices(self, symbol, tf_str, window=35):
        """Fetches the last N closed candles."""
        tf = self.get_tf_constant(tf_str)
        # Start at index 1 to ignore the current forming (unclosed) candle
        rates = mt5.copy_rates_from_pos(symbol, tf, 1, window) 
        if rates is None or len(rates) == 0:
            return None
        return pd.Series([r['close'] for r in rates])

    def check_max_spread(self, symbol):
        """Validates that the current bid-ask spread is within acceptable limits."""
        tick = mt5.symbol_info_tick(symbol)
        info = mt5.symbol_info(symbol)
        if tick is None or info is None:
            return False
        spread_pips = (tick.ask - tick.bid) / (info.point * 10) # Assumes 5-digit broker pricing
        return spread_pips <= MAX_SPREAD_PIPS

    def calc_hedged_volumes(self, leg1, leg2, risk_pct, sl_price_distance, hedge_ratio=1.0):
        """Calculates Dollar-Neutral volumes for both legs of a pairs trade."""
        acc = mt5.account_info()
        info1 = mt5.symbol_info(leg1)
        info2 = mt5.symbol_info(leg2)

        # Fallback if MT5 fails to fetch data
        if not acc or not info1 or not info2:
            return 0.01, 0.01

        # --- 1. Calculate Leg 1 Volume (The Anchor) ---
        balance = float(acc.balance)
        risk_money = balance * (risk_pct / 100.0)
        
        # Prevent division by zero if std is incredibly small
        if sl_price_distance <= 0: sl_price_distance = info1.point * 100 

        loss_1lot_leg1 = (sl_price_distance / info1.trade_tick_size) * info1.trade_tick_value
        
        if loss_1lot_leg1 <= 0:
            vol_1 = info1.volume_min
        else:
            raw_vol_1 = risk_money / loss_1lot_leg1
            steps = int((raw_vol_1 - info1.volume_min) / info1.volume_step)
            vol_1 = info1.volume_min + steps * info1.volume_step
        
        # Cap Leg 1 at our safety max
        vol_1 = max(info1.volume_min, min(vol_1, MAX_LOTS, info1.volume_max))

        # --- 2. Calculate Leg 2 Volume (Dollar-Neutral Match) ---
        # We need the dollar value of 1 pip of Leg 2 to equal 1 pip of Leg 1
        notional_1 = (vol_1 / info1.trade_tick_size) * info1.trade_tick_value
        target_notional_2 = notional_1 * hedge_ratio
        
        # Reverse the math to find required volume for Leg 2
        raw_vol_2 = (target_notional_2 * info2.trade_tick_size) / info2.trade_tick_value
        
        steps_2 = int((raw_vol_2 - info2.volume_min) / info2.volume_step)
        vol_2 = info2.volume_min + steps_2 * info2.volume_step
        
        # Cap Leg 2 at our safety max
        vol_2 = max(info2.volume_min, min(vol_2, MAX_LOTS, info2.volume_max))

        return round(vol_1, 2), round(vol_2, 2)

    def execute_market_order(self, symbol, side, volume, comment=""):
        info = mt5.symbol_info(symbol)
        if info is None: return None
        
        tick = mt5.symbol_info_tick(symbol)
        price = tick.ask if side == "long" else tick.bid
        order_type = mt5.ORDER_TYPE_BUY if side == "long" else mt5.ORDER_TYPE_SELL
        
        req = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": float(volume),
            "type": order_type,
            "price": price,
            "deviation": 20,
            "magic": MAGIC_NUMBER,
            "comment": comment,
            "type_filling": self._get_filling_mode(symbol),
        }
        res = mt5.order_send(req)
        if res and res.retcode == mt5.TRADE_RETCODE_DONE:
            logging.info(f"Execution Success: {side.upper()} {volume} lots of {symbol}")
            return res.order
        else:
            err = mt5.last_error()
            logging.error(f"Execution Failed for {symbol}: Retcode {res.retcode if res else 'None'}, Error: {err}")
            return None

    def close_position_by_ticket(self, ticket):
        pos = mt5.positions_get(ticket=ticket)
        if not pos: return False
        p = pos[0]
        side = "short" if p.type == mt5.POSITION_TYPE_BUY else "long" # Open opposite to close
        req = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": p.symbol,
            "volume": p.volume,
            "type": mt5.ORDER_TYPE_SELL if side == "short" else mt5.ORDER_TYPE_BUY,
            "position": ticket,
            "price": mt5.symbol_info_tick(p.symbol).bid if side == "short" else mt5.symbol_info_tick(p.symbol).ask,
            "deviation": 20,
            "magic": MAGIC_NUMBER,
            "comment": "auto_close",
            "type_filling": self._get_filling_mode(p.symbol),
        }
        res = mt5.order_send(req)
        return res and res.retcode == mt5.TRADE_RETCODE_DONE
    def _get_filling_mode(self, symbol):
        """Dynamically determines the broker's allowed filling mode for the symbol."""
        info = mt5.symbol_info(symbol)
        if info is None: 
            return mt5.ORDER_FILLING_IOC
            
        # In the MT5 Python library, info.filling_mode returns an integer:
        # 1 = FOK (Fill or Kill)
        # 2 = IOC (Immediate or Cancel)
        # 3 = Both FOK and IOC are allowed
        
        if info.filling_mode == 1:
            return mt5.ORDER_FILLING_FOK
        elif info.filling_mode == 2:
            return mt5.ORDER_FILLING_IOC
        elif info.filling_mode == 3:
            # If both are supported, IOC is generally safer for StatArb to prevent complete rejections
            return mt5.ORDER_FILLING_IOC 
        else:
            # Fallback for standard Forex brokers if filling_mode isn't strictly defined
            return mt5.ORDER_FILLING_IOC
# =============================================================================
# 4. MATH ENGINE & STRATEGY MODULES
# =============================================================================
class MathEngine:
    @staticmethod
    def calculate_zscore(price_A, price_B, hedge_ratio, window):
        """Vectorized Z-Score calculation for pair spreads."""
        spread = price_A - (hedge_ratio * price_B)
        mean = spread.rolling(window=window).mean().iloc[-1]
        std = spread.rolling(window=window).std().iloc[-1]
        current_spread = spread.iloc[-1]
        
        if std == 0: return 0, current_spread, std
        z_score = (current_spread - mean) / std
        return z_score, current_spread, std

class ModuleAPairs:
    def __init__(self, broker: MT5Broker):
        self.broker = broker
        self.state = {} # Maps pair_name to dict: {'status': 'flat'|'long_spread'|'short_spread', 'tickets': []}

    def evaluate(self):
        for name, cfg in PAIRS_CONFIG.items():
            if not cfg["active"]: continue
            if name not in self.state: self.state[name] = {"status": "flat", "tickets": []}

            pA = self.broker.get_close_prices(cfg["leg1"], cfg["tf"], LOOKBACK_WINDOW + 5)
            pB = self.broker.get_close_prices(cfg["leg2"], cfg["tf"], LOOKBACK_WINDOW + 5)
            
            if pA is None or pB is None: continue
            
            z_score, spread, std = MathEngine.calculate_zscore(pA, pB, cfg["hedge_ratio"], LOOKBACK_WINDOW)
            logging.info(f"[Module A] {name} | Z-Score: {z_score:.2f}")

            status = self.state[name]["status"]

            # -- STATE MACHINE: ENTRY --
            if status == "flat":
                if z_score >= Z_ENTRY or z_score <= -Z_ENTRY:
                    # Friction Check
                    if not (self.broker.check_max_spread(cfg["leg1"]) and self.broker.check_max_spread(cfg["leg2"])):
                        logging.warning(f"Spread too high on {name}. Entry aborted.")
                        continue
                    
                    # Risk calc: Distance to SL is (Z_SL - Z_ENTRY) * std
                    sl_price_distance = abs(Z_SL - Z_ENTRY) * std
                    vol_A, vol_B = self.broker.calc_hedged_volumes(
                        cfg["leg1"], 
                        cfg["leg2"], 
                        cfg["risk_pct"], 
                        sl_price_distance, 
                        cfg["hedge_ratio"]
                    )
                    if z_score >= Z_ENTRY: # Short Spread
                        tA = self.broker.execute_market_order(cfg["leg1"], "short", vol_A, f"ShortSprd_{name}")
                        tB = self.broker.execute_market_order(cfg["leg2"], "long", vol_B, f"ShortSprd_{name}")
                        if tA and tB:
                            self.state[name] = {"status": "short_spread", "tickets": [tA, tB]}
                    
                    elif z_score <= -Z_ENTRY: # Long Spread
                        tA = self.broker.execute_market_order(cfg["leg1"], "long", vol_A, f"LongSprd_{name}")
                        tB = self.broker.execute_market_order(cfg["leg2"], "short", vol_B, f"LongSprd_{name}")
                        if tA and tB:
                            self.state[name] = {"status": "long_spread", "tickets": [tA, tB]}

            # -- STATE MACHINE: EXIT (TP & SL) --
            elif status in ["long_spread", "short_spread"]:
                # TP Condition (Mean Reversion)
                tp_hit = (status == "long_spread" and z_score >= Z_TP) or \
                         (status == "short_spread" and z_score <= Z_TP)
                # SL Condition (Regime Break)
                sl_hit = z_score >= Z_SL or z_score <= -Z_SL

                if tp_hit or sl_hit:
                    logging.info(f"[{'TP' if tp_hit else 'SL'} HIT] Closing {name}. Z-Score: {z_score:.2f}")
                    for ticket in self.state[name]["tickets"]:
                        self.broker.close_position_by_ticket(ticket)
                    self.state[name] = {"status": "flat", "tickets": []}

class ModuleBTriads:
    def __init__(self, broker: MT5Broker):
        self.broker = broker
        self.state = {}

    def evaluate(self):
        for name, cfg in TRIADS_CONFIG.items():
            if not cfg["active"]: continue
            if name not in self.state: self.state[name] = {"status": "flat", "tickets": []}

            pA = self.broker.get_close_prices(cfg["anomaly"], cfg["tf"], LOOKBACK_WINDOW + 5)
            pB = self.broker.get_close_prices(cfg["anchor1"], cfg["tf"], LOOKBACK_WINDOW + 5)
            pC = self.broker.get_close_prices(cfg["anchor2"], cfg["tf"], LOOKBACK_WINDOW + 5)

            if pA is None or pB is None or pC is None: continue

            # Calculate the 3 Spreads
            z_AB, _, std_AB = MathEngine.calculate_zscore(pA, pB, cfg["hr_ab"], LOOKBACK_WINDOW)
            z_AC, _, std_AC = MathEngine.calculate_zscore(pA, pC, cfg["hr_ac"], LOOKBACK_WINDOW)
            z_BC, _, _ = MathEngine.calculate_zscore(pB, pC, 1.0, LOOKBACK_WINDOW) # Anchor correlation check

            logging.info(f"[Module B] {name} | Z(A-B): {z_AB:.2f}, Z(A-C): {z_AC:.2f}, Z(B-C): {z_BC:.2f}")
            status = self.state[name]["status"]

            # -- STATE MACHINE: ENTRY --
            if status == "flat":
                anomaly_short = z_AB >= Z_ENTRY and z_AC >= Z_ENTRY and (-0.5 <= z_BC <= 0.5)
                anomaly_buy = z_AB <= -Z_ENTRY and z_AC <= -Z_ENTRY and (-0.5 <= z_BC <= 0.5)

                if anomaly_short or anomaly_buy:
                    # Friction Check
                    if not all(self.broker.check_max_spread(leg) for leg in [cfg["anomaly"], cfg["anchor1"], cfg["anchor2"]]):
                        logging.warning(f"Spread too high on {name} legs. Entry aborted.")
                        continue
                    
                    # Risk Calc: Based on worst-case Z distance for the anomaly leg
                    sl_dist = abs(Z_SL - Z_ENTRY) * max(std_AB, std_AC)
                    vol_A = self.broker.calc_risk_volume(cfg["anomaly"], cfg["risk_pct"], sl_dist)
                    vol_B = self.broker.calc_risk_volume(cfg["anchor1"], cfg["risk_pct"], sl_dist * cfg["hr_ab"])
                    vol_C = self.broker.calc_risk_volume(cfg["anchor2"], cfg["risk_pct"], sl_dist * cfg["hr_ac"])

                    if anomaly_short:
                        tA = self.broker.execute_market_order(cfg["anomaly"], "short", vol_A, f"TrdShort_{name}")
                        tB = self.broker.execute_market_order(cfg["anchor1"], "long", vol_B, f"TrdShort_{name}")
                        tC = self.broker.execute_market_order(cfg["anchor2"], "long", vol_C, f"TrdShort_{name}")
                        if tA and tB and tC:
                            self.state[name] = {"status": "short_anomaly", "tickets": [tA, tB, tC]}
                    
                    elif anomaly_buy:
                        tA = self.broker.execute_market_order(cfg["anomaly"], "long", vol_A, f"TrdBuy_{name}")
                        tB = self.broker.execute_market_order(cfg["anchor1"], "short", vol_B, f"TrdBuy_{name}")
                        tC = self.broker.execute_market_order(cfg["anchor2"], "short", vol_C, f"TrdBuy_{name}")
                        if tA and tB and tC:
                            self.state[name] = {"status": "long_anomaly", "tickets": [tA, tB, tC]}

            # -- STATE MACHINE: EXIT (TP & SL) --
            elif status in ["short_anomaly", "long_anomaly"]:
                # TP: Both spreads cross back to 0.0
                tp_hit = (status == "long_anomaly" and z_AB >= Z_TP and z_AC >= Z_TP) or \
                         (status == "short_anomaly" and z_AB <= Z_TP and z_AC <= Z_TP)
                
                # SL: Regime Break on EITHER leg
                sl_hit = (z_AB >= Z_SL or z_AB <= -Z_SL) or (z_AC >= Z_SL or z_AC <= -Z_SL)

                if tp_hit or sl_hit:
                    logging.info(f"[{'TP' if tp_hit else 'SL'} HIT] Closing Triad {name}.")
                    for ticket in self.state[name]["tickets"]:
                        self.broker.close_position_by_ticket(ticket)
                    self.state[name] = {"status": "flat", "tickets": []}


# =============================================================================
# 5. MAIN ORCHESTRATOR LOOP
# =============================================================================
class Orchestrator:
    def __init__(self):
        self.broker = MT5Broker()
        self.broker.connect()
        self.pairs_engine = ModuleAPairs(self.broker)
        self.triads_engine = ModuleBTriads(self.broker)
        self.last_candle_times = {"5m": 0,"15m": 0, "1h": 0, "1d": 0}

    def get_last_closed_bar_time(self, tf_str):
        tf = self.broker.get_tf_constant(tf_str)
        # Check standard pair for global market time
        rates = mt5.copy_rates_from_pos("EURUSD", tf, 0, 2) 
        if rates is None or len(rates) < 2: return 0
        return int(rates[0]["time"])

    def wait_for_new_candle(self):
        logging.info("Waiting for next candle close across all timeframes...")
        while True:
            time.sleep(2) # Polling rate
            for tf in ["5m","15m", "1h", "1d"]:
                current_time = self.get_last_closed_bar_time(tf)
                if self.last_candle_times[tf] == 0:
                    self.last_candle_times[tf] = current_time
                    continue
                
                if current_time > self.last_candle_times[tf]:
                    logging.info(f"New {tf.upper()} candle close detected.")
                    self.last_candle_times[tf] = current_time
                    return tf # Return the timeframe that triggered

    def run(self):
        logging.info("Starting StatArb Orchestrator...")
        # Initial run on startup
        self.pairs_engine.evaluate()
        self.triads_engine.evaluate()

        while True:
            try:
                # Execution blocked until a candle physically closes
                tf_triggered = self.wait_for_new_candle()
                
                # Route the evaluation based on which timeframe just closed
                if tf_triggered in ["5m","15m", "1h"]:
                    self.pairs_engine.evaluate()
                if tf_triggered == "1d":
                    self.triads_engine.evaluate()
                    
            except KeyboardInterrupt:
                logging.info("Orchestrator interrupted by user. Shutting down.")
                break
            except Exception as e:
                logging.error(f"Critical Loop Error: {e}. Recovering in 10 seconds.")
                time.sleep(10)
        
        mt5.shutdown()

if __name__ == "__main__":
    bot = Orchestrator()
    bot.run()