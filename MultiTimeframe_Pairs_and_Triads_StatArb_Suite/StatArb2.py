import os
import csv
import time
import logging
import subprocess
import platform
import numpy as np
import pandas as pd
import MetaTrader5 as mt5
from datetime import datetime

# =============================================================================
# 1. CONTROL PARAMETERS & CONFIGURATION HEAD
# =============================================================================

# --- MT5 Terminal Connection Settings ---
MT5_PATH = r"C:\Alpari MT5_B\terminal64.exe"
MT5_LOGIN = int(os.getenv("MT5_LOGIN", "0"))         
MT5_PASSWORD = os.getenv("MT5_PASSWORD", "")     
MT5_SERVER = "Alpari-MT5-Demo" 

# --- Global Trading Parameters ---
MAGIC_NUMBER = 0
MAX_LOTS = 5.0           
MAX_SPREAD_PIPS = 3.0    
Z_ENTRY = 2.0            
Z_TP = 0.0               
Z_SL = 3.5               
LOOKBACK_WINDOW = 30     

# --- CSV Journal Path ---
JOURNAL_PATH = "statarb_journal.csv"

# --- Module A: 2-Asset Pairs Config ---
PAIRS_CONFIG = {
    # Daily
    "AUDCHF_CADCHF": {"active": True, "tf": "1d", "leg1": "AUDCHF", "leg2": "CADCHF", "hedge_ratio": 0.95, "risk_pct": 1.0},
    # 4H
    "AUDUSD_NZDUSD": {"active": True, "tf": "4h", "leg1": "AUDUSD", "leg2": "NZDUSD", "hedge_ratio": 1.04, "risk_pct": 1.0},
    
    # 1H Timeframe Pairs
    "EURJPY_GBPJPY": {"active": True, "tf": "1h", "leg1": "EURJPY", "leg2": "GBPJPY", "hedge_ratio": 0.86, "risk_pct": 1.0},
    "EURNZD_GBPNZD": {"active": True, "tf": "1h", "leg1": "EURNZD", "leg2": "GBPNZD", "hedge_ratio": 0.86, "risk_pct": 1.0},
    "EURAUD_GBPAUD": {"active": True, "tf": "1h", "leg1": "EURAUD", "leg2": "GBPAUD", "hedge_ratio": 0.81, "risk_pct": 1.0},
    "EURCAD_GBPCAD": {"active": True, "tf": "1h", "leg1": "EURCAD", "leg2": "GBPCAD", "hedge_ratio": 0.82, "risk_pct": 1.0},
    "EURUSD_GBPUSD": {"active": True, "tf": "1h", "leg1": "EURUSD", "leg2": "GBPUSD", "hedge_ratio": 0.78, "risk_pct": 1.0},
    "EURCHF_GBPCHF": {"active": True, "tf": "1h", "leg1": "EURCHF", "leg2": "GBPCHF", "hedge_ratio": 0.72, "risk_pct": 1.0},
    
    # 15M Timeframe Pairs
    "EURJPY_GBPJPY_15m": {"active": True, "tf": "15m", "leg1": "EURJPY", "leg2": "GBPJPY", "hedge_ratio": 1.15, "risk_pct": 1.0},
    "EURNZD_GBPNZD_15m": {"active": True, "tf": "15m", "leg1": "EURNZD", "leg2": "GBPNZD", "hedge_ratio": 1.49, "risk_pct": 1.0},
    "EURCAD_GBPCAD_15m": {"active": True, "tf": "15m", "leg1": "EURCAD", "leg2": "GBPCAD", "hedge_ratio": 1.49, "risk_pct": 1.0},
    "CHFJPY_EURJPY": {"active": True, "tf": "15m", "leg1": "CHFJPY", "leg2": "EURJPY", "hedge_ratio": 1.23, "risk_pct": 1.0},
    "AUDJPY_CADJPY": {"active": True, "tf": "15m", "leg1": "AUDJPY", "leg2": "CADJPY", "hedge_ratio": 1.52, "risk_pct": 1.0},

    # 5M Timeframe Pairs
    "EURAUD_GBPAUD_5m": {"active": True, "tf": "5m", "leg1": "EURAUD", "leg2": "GBPAUD", "hedge_ratio": 0.91, "risk_pct": 1.0},
    "EURUSD_GBPUSD_5m": {"active": True, "tf": "5m", "leg1": "EURUSD", "leg2": "GBPUSD", "hedge_ratio": 0.6, "risk_pct": 1.0},
    "EURNZD_GBPNZD_5m": {"active": True, "tf": "5m", "leg1": "EURNZD", "leg2": "GBPNZD", "hedge_ratio": 1, "risk_pct": 1.0},
    "EURSEK_USDSEK": {"active": True, "tf": "5m", "leg1": "EURSEK", "leg2": "USDSEK", "hedge_ratio": 0.74, "risk_pct": 1.0},
    "CADCHF_USDCHF": {"active": True, "tf": "5m", "leg1": "CADCHF", "leg2": "USDCHF", "hedge_ratio": 0.25, "risk_pct": 1.0},
    "GBPUSD_NZDUSD": {"active": True, "tf": "5m", "leg1": "GBPUSD", "leg2": "NZDUSD", "hedge_ratio": 1.21, "risk_pct": 1.0},
    "CADJPY_GBPJPY": {"active": True, "tf": "5m", "leg1": "CADJPY", "leg2": "GBPJPY", "hedge_ratio": 0.6, "risk_pct": 1.0},
}

# --- Module B: 3-Asset Triad Config ---
TRIADS_CONFIG = {
    "JPY_TRIAD": {
        "active": True, 
        "tf": "1d", 
        "anomaly": "CADJPY", 
        "anchor1": "EURJPY", 
        "anchor2": "AUDJPY", 
        "risk_pct": 1.5
    },
    "JPY_TRIAD_4h": {
        "active": True, 
        "tf": "4h", 
        "anomaly": "AUDJPY", 
        "anchor1": "CADJPY", 
        "anchor2": "NZDJPY", 
        "risk_pct": 1.5
    },
    "CHF_TRIAD": {
        "active": True, 
        "tf": "15m", 
        "anomaly": "USDCHF", 
        "anchor1": "CADCHF", 
        "anchor2": "GBPCHF", 
        "risk_pct": 1.5
    },
    "GBP_TRIAD": {
        "active": True, 
        "tf": "15m", 
        "anomaly": "GBPCAD", 
        "anchor1": "GBPUSD", 
        "anchor2": "EURUSD", 
        "risk_pct": 1.5
    }
}

# =============================================================================
# 2. LOGGING & JOURNAL SETUP
# =============================================================================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[logging.FileHandler("statarb_execution.log"), logging.StreamHandler()]
)

def init_journal():
    if not os.path.exists(JOURNAL_PATH):
        with open(JOURNAL_PATH, mode='w', newline='') as file:
            writer = csv.writer(file)
            writer.writerow([
                "Action", "Time", "Ticket", "Pair_Name", "Timeframe", "Symbol", 
                "Type", "Volume", "Z_Score", "Spread_Pips", "Reason", "PnL"
            ])

def log_trade(action, ticket, pair_name, tf, symbol, trade_type, vol, z_score, spread, reason, pnl=""):
    with open(JOURNAL_PATH, mode='a', newline='') as file:
        writer = csv.writer(file)
        writer.writerow([
            action, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), ticket, pair_name, 
            tf, symbol, trade_type, vol, round(z_score, 2), round(spread, 2), reason, pnl
        ])

init_journal()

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
        if self.path and os.path.exists(self.path):
            try:
                subprocess.Popen([self.path, "/portable"], close_fds=(platform.system() != "Windows"))
                time.sleep(1.0) 
            except Exception as e:
                logging.warning(f"Failed to auto-start MT5 process: {e}")
        elif self.path:
            raise RuntimeError(f"MT5_PATH non-existent: {self.path}")

        def _try_init(use_path=True):
            kwargs = {}
            if use_path and self.path: kwargs["path"] = self.path
            if self.login: kwargs["login"] = int(self.login)
            if self.password: kwargs["password"] = self.password
            if self.server: kwargs["server"] = self.server
            ok = mt5.initialize(**kwargs)
            return ok, (None if ok else mt5.last_error())

        last_err = None
        for i in range(1, attempts + 1):
            ok, err = _try_init(use_path=True)
            if ok and mt5.account_info():
                logging.info(f"MT5 Connected (Path): login={mt5.account_info().login}")
                return True
            last_err = err
            try: mt5.shutdown()
            except: pass
            time.sleep(wait_sec)

        if allow_fallback:
            for i in range(1, 3):
                ok, err = _try_init(use_path=False)
                if ok and mt5.account_info():
                    logging.info(f"MT5 Connected (Fallback): login={mt5.account_info().login}")
                    return True
                last_err = err
                try: mt5.shutdown()
                except: pass
                time.sleep(wait_sec)
        raise RuntimeError(f"mt5.initialize failed. Error: {last_err}")

    def get_tf_constant(self, tf_str):
        mapping = {
            "5m": mt5.TIMEFRAME_M5, 
            "15m": mt5.TIMEFRAME_M15, 
            "1h": mt5.TIMEFRAME_H1, 
            "4h": mt5.TIMEFRAME_H4,  # ADDED: 4H timeframe mapping
            "1d": mt5.TIMEFRAME_D1
        }
        return mapping.get(tf_str.lower(), mt5.TIMEFRAME_M15)

    def get_close_prices(self, symbol, tf_str, window=35):
        tf = self.get_tf_constant(tf_str)
        rates = mt5.copy_rates_from_pos(symbol, tf, 1, window) 
        if rates is None or len(rates) == 0: return None
        return pd.Series([r['close'] for r in rates])

    def check_max_spread(self, symbol):
        tick = mt5.symbol_info_tick(symbol)
        info = mt5.symbol_info(symbol)
        if tick is None or info is None: return False, 0
        spread_pips = (tick.ask - tick.bid) / (info.point * 10) 
        return spread_pips <= MAX_SPREAD_PIPS, spread_pips

    def _get_filling_mode(self, symbol):
        info = mt5.symbol_info(symbol)
        if info is None: return mt5.ORDER_FILLING_IOC
        if info.filling_mode == 1: return mt5.ORDER_FILLING_FOK
        elif info.filling_mode == 2: return mt5.ORDER_FILLING_IOC
        else: return mt5.ORDER_FILLING_IOC

    def calc_dollar_neutral_volumes(self, leg1, leg2, risk_pct, sl_price_distance, hedge_ratio):
        acc = mt5.account_info()
        info1 = mt5.symbol_info(leg1)
        info2 = mt5.symbol_info(leg2)

        if not acc or not info1 or not info2 or sl_price_distance <= 0:
            return 0.01, 0.01, 0

        balance = float(acc.balance)
        risk_money = balance * (risk_pct / 100.0)
        
        loss_1lot_leg1 = (sl_price_distance / info1.trade_tick_size) * info1.trade_tick_value
        
        if loss_1lot_leg1 <= 0:
            vol_1 = info1.volume_min
        else:
            raw_vol_1 = risk_money / loss_1lot_leg1
            steps_1 = int((raw_vol_1 - info1.volume_min) / info1.volume_step)
            vol_1 = info1.volume_min + steps_1 * info1.volume_step
            
        vol_1 = max(info1.volume_min, min(vol_1, MAX_LOTS, info1.volume_max))

        dollar_value_1_lot_1 = (1.0 / info1.trade_tick_size) * info1.trade_tick_value
        dollar_value_1_lot_2 = (1.0 / info2.trade_tick_size) * info2.trade_tick_value
        
        if dollar_value_1_lot_2 > 0:
            raw_vol_2 = vol_1 * hedge_ratio * (dollar_value_1_lot_1 / dollar_value_1_lot_2)
        else:
            raw_vol_2 = info2.volume_min

        steps_2 = int((raw_vol_2 - info2.volume_min) / info2.volume_step)
        vol_2 = info2.volume_min + steps_2 * info2.volume_step
        vol_2 = max(info2.volume_min, min(vol_2, MAX_LOTS, info2.volume_max))

        return round(vol_1, 2), round(vol_2, 2), sl_price_distance

    def execute_market_order_with_sl(self, symbol, side, volume, sl_distance, comment=""):
        info = mt5.symbol_info(symbol)
        if info is None: return None
        
        tick = mt5.symbol_info_tick(symbol)
        price = tick.ask if side == "long" else tick.bid
        
        if side == "long":
            sl_price = price - sl_distance
        else:
            sl_price = price + sl_distance
            
        order_type = mt5.ORDER_TYPE_BUY if side == "long" else mt5.ORDER_TYPE_SELL
        
        req = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": float(volume),
            "type": order_type,
            "price": price,
            "sl": round(sl_price, info.digits),
            "deviation": 20,
            "magic": MAGIC_NUMBER,
            "comment": comment,
            "type_filling": self._get_filling_mode(symbol),
        }
        res = mt5.order_send(req)
        if res and res.retcode == mt5.TRADE_RETCODE_DONE:
            logging.info(f"Execution Success: {side.upper()} {volume} lots of {symbol} (SL: {round(sl_price, info.digits)})")
            return res.order
        else:
            err = mt5.last_error()
            logging.error(f"Execution Failed for {symbol}: Retcode {res.retcode if res else 'None'}, Error: {err}")
            return None

    def close_position_by_ticket(self, ticket):
        pos = mt5.positions_get(ticket=ticket)
        if not pos: return False, 0.0
        p = pos[0]
        side = "short" if p.type == mt5.POSITION_TYPE_BUY else "long" 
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
        
        if res and res.retcode == mt5.TRADE_RETCODE_DONE:
            return True, p.profit 
        return False, 0.0

# =============================================================================
# 4. MATH ENGINE & STRATEGY MODULES
# =============================================================================
class MathEngine:
    @staticmethod
    def calculate_zscore(price_A, price_B, hedge_ratio, window):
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
        self.state = {} 

    def evaluate(self):
        for name, cfg in PAIRS_CONFIG.items():
            if not cfg["active"]: continue
            if name not in self.state: self.state[name] = {"status": "flat", "tickets": []}

            pA = self.broker.get_close_prices(cfg["leg1"], cfg["tf"], LOOKBACK_WINDOW + 5)
            pB = self.broker.get_close_prices(cfg["leg2"], cfg["tf"], LOOKBACK_WINDOW + 5)
            if pA is None or pB is None: continue
            
            z_score, spread_val, std = MathEngine.calculate_zscore(pA, pB, cfg["hedge_ratio"], LOOKBACK_WINDOW)
            logging.info(f"[Module A] {name} | Z-Score: {z_score:.2f}")

            status = self.state[name]["status"]

            # -- ENTRY LOGIC --
            if status == "flat":
                if z_score >= Z_ENTRY or z_score <= -Z_ENTRY:
                    ok_A, sprd_A = self.broker.check_max_spread(cfg["leg1"])
                    ok_B, sprd_B = self.broker.check_max_spread(cfg["leg2"])
                    
                    if not (ok_A and ok_B):
                        logging.warning(f"Spread too high on {name}. Entry aborted.")
                        continue
                    
                    sl_dist_A = abs(Z_SL - Z_ENTRY) * std
                    vol_A, vol_B, sl_dist_A = self.broker.calc_dollar_neutral_volumes(
                        cfg["leg1"], cfg["leg2"], cfg["risk_pct"], sl_dist_A, cfg["hedge_ratio"]
                    )

                    reason = f"Entry (Z={round(z_score,2)})"

                    if z_score >= Z_ENTRY: 
                        tA = self.broker.execute_market_order_with_sl(cfg["leg1"], "short", vol_A, sl_dist_A, f"ShortSprd_{name}")
                        tB = self.broker.execute_market_order_with_sl(cfg["leg2"], "long", vol_B, sl_dist_A, f"ShortSprd_{name}") 
                        if tA and tB:
                            self.state[name] = {"status": "short_spread", "tickets": [tA, tB]}
                            log_trade("OPEN", tA, name, cfg["tf"], cfg["leg1"], "Short", vol_A, z_score, sprd_A, reason)
                            log_trade("OPEN", tB, name, cfg["tf"], cfg["leg2"], "Long", vol_B, z_score, sprd_B, reason)
                    
                    elif z_score <= -Z_ENTRY: 
                        tA = self.broker.execute_market_order_with_sl(cfg["leg1"], "long", vol_A, sl_dist_A, f"LongSprd_{name}")
                        tB = self.broker.execute_market_order_with_sl(cfg["leg2"], "short", vol_B, sl_dist_A, f"LongSprd_{name}")
                        if tA and tB:
                            self.state[name] = {"status": "long_spread", "tickets": [tA, tB]}
                            log_trade("OPEN", tA, name, cfg["tf"], cfg["leg1"], "Long", vol_A, z_score, sprd_A, reason)
                            log_trade("OPEN", tB, name, cfg["tf"], cfg["leg2"], "Short", vol_B, z_score, sprd_B, reason)

            # -- EXIT LOGIC --
            elif status in ["long_spread", "short_spread"]:
                open_positions = mt5.positions_get(symbol=cfg["leg1"])
                open_tickets = [p.ticket for p in open_positions] if open_positions else []
                
                hard_sl_hit = False
                for t in self.state[name]["tickets"]:
                    if t not in open_tickets:
                        hard_sl_hit = True
                        break

                tp_hit = (status == "long_spread" and z_score >= Z_TP) or (status == "short_spread" and z_score <= Z_TP)
                z_sl_hit = z_score >= Z_SL or z_score <= -Z_SL

                if tp_hit or z_sl_hit or hard_sl_hit:
                    reason = "TP Hit" if tp_hit else "Z-Score SL Hit" if z_sl_hit else "Hard Price SL Hit"
                    logging.info(f"[{reason}] Closing {name}. Z-Score: {z_score:.2f}")
                    
                    for ticket in self.state[name]["tickets"]:
                        if ticket in open_tickets or tp_hit or z_sl_hit:
                            success, pnl = self.broker.close_position_by_ticket(ticket)
                            if success or hard_sl_hit:
                                if hard_sl_hit and not success:
                                    deals = mt5.history_deals_get(position=ticket)
                                    pnl = deals[-1].profit if deals else 0.0
                                    
                                pos_info = mt5.history_deals_get(position=ticket)
                                sym = pos_info[0].symbol if pos_info else "Unknown"
                                
                                log_trade("CLOSE", ticket, name, cfg["tf"], sym, "Close", 0, z_score, 0, reason, pnl)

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

            # For triads, we assume a 1.0 hedge ratio between the assets since we didn't specify them in config
            z_AB, _, std_AB = MathEngine.calculate_zscore(pA, pB, 1.0, LOOKBACK_WINDOW)
            z_AC, _, std_AC = MathEngine.calculate_zscore(pA, pC, 1.0, LOOKBACK_WINDOW)
            z_BC, _, _ = MathEngine.calculate_zscore(pB, pC, 1.0, LOOKBACK_WINDOW)

            logging.info(f"[Module B] {name} | Z(A-B): {z_AB:.2f}, Z(A-C): {z_AC:.2f}, Z(B-C): {z_BC:.2f}")
            status = self.state[name]["status"]

            # -- ENTRY LOGIC --
            if status == "flat":
                anomaly_short = z_AB >= Z_ENTRY and z_AC >= Z_ENTRY and (-0.5 <= z_BC <= 0.5)
                anomaly_buy = z_AB <= -Z_ENTRY and z_AC <= -Z_ENTRY and (-0.5 <= z_BC <= 0.5)

                if anomaly_short or anomaly_buy:
                    ok_A, sprd_A = self.broker.check_max_spread(cfg["anomaly"])
                    ok_B, sprd_B = self.broker.check_max_spread(cfg["anchor1"])
                    ok_C, sprd_C = self.broker.check_max_spread(cfg["anchor2"])
                    
                    if not (ok_A and ok_B and ok_C):
                        logging.warning(f"Spread too high on {name} legs. Entry aborted.")
                        continue
                    
                    sl_dist_A = abs(Z_SL - Z_ENTRY) * max(std_AB, std_AC)
                    
                    # Using dollar-neutral sizing against Anchor 1 and Anchor 2
                    vol_A, vol_B, _ = self.broker.calc_dollar_neutral_volumes(cfg["anomaly"], cfg["anchor1"], cfg["risk_pct"], sl_dist_A, 1.0)
                    _, vol_C, _ = self.broker.calc_dollar_neutral_volumes(cfg["anomaly"], cfg["anchor2"], cfg["risk_pct"], sl_dist_A, 1.0)

                    reason = "Triad Anomaly Entry"

                    if anomaly_short:
                        tA = self.broker.execute_market_order_with_sl(cfg["anomaly"], "short", vol_A, sl_dist_A, f"TrdShort_{name}")
                        tB = self.broker.execute_market_order_with_sl(cfg["anchor1"], "long", vol_B, sl_dist_A, f"TrdShort_{name}")
                        tC = self.broker.execute_market_order_with_sl(cfg["anchor2"], "long", vol_C, sl_dist_A, f"TrdShort_{name}")
                        if tA and tB and tC:
                            self.state[name] = {"status": "short_anomaly", "tickets": [tA, tB, tC]}
                            log_trade("OPEN", tA, name, cfg["tf"], cfg["anomaly"], "Short", vol_A, z_AB, sprd_A, reason)
                            log_trade("OPEN", tB, name, cfg["tf"], cfg["anchor1"], "Long", vol_B, z_AB, sprd_B, reason)
                            log_trade("OPEN", tC, name, cfg["tf"], cfg["anchor2"], "Long", vol_C, z_AC, sprd_C, reason)
                    
                    elif anomaly_buy:
                        tA = self.broker.execute_market_order_with_sl(cfg["anomaly"], "long", vol_A, sl_dist_A, f"TrdBuy_{name}")
                        tB = self.broker.execute_market_order_with_sl(cfg["anchor1"], "short", vol_B, sl_dist_A, f"TrdBuy_{name}")
                        tC = self.broker.execute_market_order_with_sl(cfg["anchor2"], "short", vol_C, sl_dist_A, f"TrdBuy_{name}")
                        if tA and tB and tC:
                            self.state[name] = {"status": "long_anomaly", "tickets": [tA, tB, tC]}
                            log_trade("OPEN", tA, name, cfg["tf"], cfg["anomaly"], "Long", vol_A, z_AB, sprd_A, reason)
                            log_trade("OPEN", tB, name, cfg["tf"], cfg["anchor1"], "Short", vol_B, z_AB, sprd_B, reason)
                            log_trade("OPEN", tC, name, cfg["tf"], cfg["anchor2"], "Short", vol_C, z_AC, sprd_C, reason)

            # -- EXIT LOGIC --
            elif status in ["short_anomaly", "long_anomaly"]:
                open_positions = mt5.positions_get(symbol=cfg["anomaly"])
                open_tickets = [p.ticket for p in open_positions] if open_positions else []
                
                hard_sl_hit = False
                for t in self.state[name]["tickets"]:
                    if t not in open_tickets:
                        hard_sl_hit = True
                        break

                tp_hit = (status == "long_anomaly" and z_AB >= Z_TP and z_AC >= Z_TP) or \
                         (status == "short_anomaly" and z_AB <= Z_TP and z_AC <= Z_TP)
                sl_hit = (z_AB >= Z_SL or z_AB <= -Z_SL) or (z_AC >= Z_SL or z_AC <= -Z_SL)

                if tp_hit or sl_hit or hard_sl_hit:
                    reason = "TP Hit" if tp_hit else "Z-Score SL Hit" if sl_hit else "Hard Price SL Hit"
                    logging.info(f"[{reason}] Closing Triad {name}.")
                    
                    for ticket in self.state[name]["tickets"]:
                        if ticket in open_tickets or tp_hit or sl_hit:
                            success, pnl = self.broker.close_position_by_ticket(ticket)
                            if success or hard_sl_hit:
                                if hard_sl_hit and not success:
                                    deals = mt5.history_deals_get(position=ticket)
                                    pnl = deals[-1].profit if deals else 0.0
                                    
                                pos_info = mt5.history_deals_get(position=ticket)
                                sym = pos_info[0].symbol if pos_info else "Unknown"
                                log_trade("CLOSE", ticket, name, cfg["tf"], sym, "Close", 0, z_AB, 0, reason, pnl)

                    self.state[name] = {"status": "flat", "tickets": []}

# =============================================================================
# 5. MAIN ORCHESTRATOR LOOP
# =============================================================================
class Orchestrator:
    def __init__(self):
        self.broker = MT5Broker()
        self.broker.connect()
        self.pairs_engine = ModuleAPairs(self.broker)
        # ADDED: Initialize the triads engine here so it isn't missing
        self.triads_engine = ModuleBTriads(self.broker)
        
        # ADDED: "4h" to the internal clock array
        self.last_candle_times = {"5m": 0, "15m": 0, "1h": 0, "4h": 0, "1d": 0}

    def get_last_closed_bar_time(self, tf_str):
        tf = self.broker.get_tf_constant(tf_str)
        rates = mt5.copy_rates_from_pos("EURUSD", tf, 0, 2) 
        if rates is None or len(rates) < 2: return 0
        return int(rates[0]["time"])

    def wait_for_new_candle(self):
        logging.info("Waiting for next candle close across all timeframes...")
        while True:
            time.sleep(2) 
            # ADDED: "4h" to the polling loop
            for tf in ["5m", "15m", "1h", "4h", "1d"]:
                current_time = self.get_last_closed_bar_time(tf)
                if self.last_candle_times[tf] == 0:
                    self.last_candle_times[tf] = current_time
                    continue
                
                if current_time > self.last_candle_times[tf]:
                    logging.info(f"New {tf.upper()} candle close detected.")
                    self.last_candle_times[tf] = current_time
                    return tf

    def run(self):
        logging.info("Starting StatArb Orchestrator...")
        self.pairs_engine.evaluate()

        while True:
            try:
                tf_triggered = self.wait_for_new_candle()
                if tf_triggered in ["5m", "15m", "1h", "4h", "1d"]:
                    self.pairs_engine.evaluate()
                
                if tf_triggered in ["15m", "4h", "1d"]:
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