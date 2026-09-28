import os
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
MAX_LOTS = 1.0           
MAX_SPREAD_PIPS = 3.0    
Z_ENTRY = 2.0            
Z_TP = 0.0               
Z_SL = 3.5               
LOOKBACK_WINDOW = 30     

LIVE_1M_EXITS = True
SL_MODE = 2
STD_MULTIPLIER = 1.5     
ATR_MULTIPLIER = 3.0     
ATR_PERIOD = 14          
TRAIL_STEP_PIPS = 2.0    

# --- CSV Journal Paths ---
JOURNAL_PATH = "statarb_journal_master.csv"
RESULTS_PATH = "statarb_results.csv"

# --- Module A: 2-Asset Pairs Config ---
PAIRS_CONFIG = {
    "AUDCHF_CADCHF_1d": {"active": True, "tf": "1d", "leg1": "AUDCHF", "leg2": "CADCHF", "hedge_ratio": 0.95, "risk_pct": 1.0},
    "AUDUSD_NZDUSD_4h": {"active": True, "tf": "4h", "leg1": "AUDUSD", "leg2": "NZDUSD", "hedge_ratio": 1.04, "risk_pct": 1.0},
    "EURJPY_GBPJPY_1h": {"active": True, "tf": "1h", "leg1": "EURJPY", "leg2": "GBPJPY", "hedge_ratio": 0.86, "risk_pct": 1.0},
    "EURNZD_GBPNZD_1h": {"active": True, "tf": "1h", "leg1": "EURNZD", "leg2": "GBPNZD", "hedge_ratio": 0.86, "risk_pct": 1.0},
    "EURAUD_GBPAUD_1h": {"active": True, "tf": "1h", "leg1": "EURAUD", "leg2": "GBPAUD", "hedge_ratio": 0.81, "risk_pct": 1.0},
    "EURCAD_GBPCAD_1h": {"active": True, "tf": "1h", "leg1": "EURCAD", "leg2": "GBPCAD", "hedge_ratio": 0.82, "risk_pct": 1.0},
    "EURUSD_GBPUSD_1h": {"active": True, "tf": "1h", "leg1": "EURUSD", "leg2": "GBPUSD", "hedge_ratio": 0.78, "risk_pct": 1.0},
    "EURCHF_GBPCHF_1h": {"active": True, "tf": "1h", "leg1": "EURCHF", "leg2": "GBPCHF", "hedge_ratio": 0.72, "risk_pct": 1.0},
    "EURJPY_GBPJPY_15m": {"active": True, "tf": "15m", "leg1": "EURJPY", "leg2": "GBPJPY", "hedge_ratio": 1.15, "risk_pct": 1.0},
    "EURNZD_GBPNZD_15m": {"active": True, "tf": "15m", "leg1": "EURNZD", "leg2": "GBPNZD", "hedge_ratio": 1.49, "risk_pct": 1.0},
    "EURCAD_GBPCAD_15m": {"active": True, "tf": "15m", "leg1": "EURCAD", "leg2": "GBPCAD", "hedge_ratio": 1.49, "risk_pct": 1.0},
    "CHFJPY_EURJPY_15m": {"active": True, "tf": "15m", "leg1": "CHFJPY", "leg2": "EURJPY", "hedge_ratio": 1.23, "risk_pct": 1.0},
    "AUDJPY_CADJPY_15m": {"active": True, "tf": "15m", "leg1": "AUDJPY", "leg2": "CADJPY", "hedge_ratio": 1.52, "risk_pct": 1.0},
    "EURAUD_GBPAUD_5m": {"active": True, "tf": "5m", "leg1": "EURAUD", "leg2": "GBPAUD", "hedge_ratio": 0.91, "risk_pct": 0.5},
    "EURUSD_GBPUSD_5m": {"active": True, "tf": "5m", "leg1": "EURUSD", "leg2": "GBPUSD", "hedge_ratio": 0.6, "risk_pct": 0.5},
    "EURNZD_GBPNZD_5m": {"active": True, "tf": "5m", "leg1": "EURNZD", "leg2": "GBPNZD", "hedge_ratio": 1, "risk_pct": 0.5},
    "EURSEK_USDSEK_5m": {"active": True, "tf": "5m", "leg1": "EURSEK", "leg2": "USDSEK", "hedge_ratio": 0.74, "risk_pct": 0.5},
    "CADCHF_USDCHF_5m": {"active": True, "tf": "5m", "leg1": "CADCHF", "leg2": "USDCHF", "hedge_ratio": 0.25, "risk_pct": 0.5},
    "GBPUSD_NZDUSD_5m": {"active": True, "tf": "5m", "leg1": "GBPUSD", "leg2": "NZDUSD", "hedge_ratio": 1.21, "risk_pct": 0.5},
    "CADJPY_GBPJPY_5m": {"active": True, "tf": "5m", "leg1": "CADJPY", "leg2": "GBPJPY", "hedge_ratio": 0.6, "risk_pct": 0.5},
}

# --- Module B: 3-Asset Triad Config ---
TRIADS_CONFIG = {
    "JPY_TRIAD_1d": {"active": True, "tf": "1d", "anomaly": "CADJPY", "anchor1": "EURJPY", "anchor2": "AUDJPY", "risk_pct": 1.5},
    "JPY_TRIAD_4h": {"active": True, "tf": "4h", "anomaly": "AUDJPY", "anchor1": "CADJPY", "anchor2": "NZDJPY", "risk_pct": 1.5},
    "CHF_TRIAD_15m": {"active": True, "tf": "15m", "anomaly": "USDCHF", "anchor1": "CADCHF", "anchor2": "GBPCHF", "risk_pct": 1.5},
    "GBP_TRIAD_15m": {"active": True, "tf": "15m", "anomaly": "GBPCAD", "anchor1": "GBPUSD", "anchor2": "EURUSD", "risk_pct": 1.5}
}

# --- Module C: 4-Asset Basket Config ---
BASKET_CONFIG = {
    "CHF_BASKET_4H": {"active": True, "tf": "4h", "anomaly": "AUDCHF", "anchors": ["CADCHF", "EURCHF", "NZDCHF"], "risk_pct": 1.5}
}

# =============================================================================
# 2. LOGGING & JOURNAL SETUP
# =============================================================================
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s', handlers=[logging.FileHandler("statarb_execution.log"), logging.StreamHandler()])

def init_journals():
    """Creates the Master Journal, Timeframe Journals, and Results Ledger."""
    columns_journal = ["Ticket", "Pair_Name", "Timeframe", "Symbol", "Type", "Volume", "Entry_Time", "Entry_Z_Score", "Spread_Pips", "Entry_Reason", "Exit_Time", "Exit_Z_Score", "Exit_Reason", "PnL"]
    columns_results = ["Pair_Name", "Timeframe", "Total_Trades", "Wins", "Losses", "Win_Rate_%", "Total_PnL"]
    
    if not os.path.exists(JOURNAL_PATH):
        pd.DataFrame(columns=columns_journal).to_csv(JOURNAL_PATH, index=False)
    
    for tf in ["1m", "5m", "15m", "1h", "4h", "1d"]:
        tf_path = f"statarb_journal_{tf}.csv"
        if not os.path.exists(tf_path):
            pd.DataFrame(columns=columns_journal).to_csv(tf_path, index=False)
            
    if not os.path.exists(RESULTS_PATH):
        pd.DataFrame(columns=columns_results).to_csv(RESULTS_PATH, index=False)

def log_trade_open(ticket, pair_name, tf, symbol, trade_type, vol, z_score, spread, reason):
    """Appends a new row to the Master and TF journals when a trade opens."""
    entry_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    new_row = pd.DataFrame([{
        "Ticket": ticket, "Pair_Name": pair_name, "Timeframe": tf, "Symbol": symbol,
        "Type": trade_type, "Volume": vol, "Entry_Time": entry_time,
        "Entry_Z_Score": round(z_score, 2), "Spread_Pips": round(spread, 2),
        "Entry_Reason": reason, "Exit_Time": "", "Exit_Z_Score": "", "Exit_Reason": "", "PnL": ""
    }])
    new_row.to_csv(JOURNAL_PATH, mode='a', header=False, index=False)
    new_row.to_csv(f"statarb_journal_{tf}.csv", mode='a', header=False, index=False)

def log_trade_close(ticket, tf, exit_z_score, exit_reason, pnl):
    """Finds the open row by Ticket and updates it with exit data in Master and TF journals."""
    exit_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Update Master
    df = pd.read_csv(JOURNAL_PATH)
    idx = df.index[df['Ticket'] == ticket].tolist()
    if idx:
        df.at[idx[0], 'Exit_Time'] = exit_time
        df.at[idx[0], 'Exit_Z_Score'] = round(exit_z_score, 2)
        df.at[idx[0], 'Exit_Reason'] = exit_reason
        df.at[idx[0], 'PnL'] = round(pnl, 2)
        df.to_csv(JOURNAL_PATH, index=False)
        
    # Update TF Journal
    tf_path = f"statarb_journal_{tf}.csv"
    if os.path.exists(tf_path):
        df_tf = pd.read_csv(tf_path)
        idx_tf = df_tf.index[df_tf['Ticket'] == ticket].tolist()
        if idx_tf:
            df_tf.at[idx_tf[0], 'Exit_Time'] = exit_time
            df_tf.at[idx_tf[0], 'Exit_Z_Score'] = round(exit_z_score, 2)
            df_tf.at[idx_tf[0], 'Exit_Reason'] = exit_reason
            df_tf.at[idx_tf[0], 'PnL'] = round(pnl, 2)
            df_tf.to_csv(tf_path, index=False)

def update_results(pair_name, tf, net_pnl):
    """Calculates win rate and tracks aggregate PnL per strategy configuration."""
    df = pd.read_csv(RESULTS_PATH)
    
    if pair_name in df['Pair_Name'].values:
        idx = df.index[df['Pair_Name'] == pair_name][0]
        df.at[idx, 'Total_Trades'] += 1
        if net_pnl > 0: df.at[idx, 'Wins'] += 1
        elif net_pnl < 0: df.at[idx, 'Losses'] += 1
        
        df.at[idx, 'Total_PnL'] += round(net_pnl, 2)
        trades = df.at[idx, 'Total_Trades']
        wins = df.at[idx, 'Wins']
        df.at[idx, 'Win_Rate_%'] = round((wins / trades) * 100, 2)
    else:
        wins = 1 if net_pnl > 0 else 0
        losses = 1 if net_pnl < 0 else 0
        win_rate = 100.0 if wins > 0 else 0.0
        new_row = pd.DataFrame([{
            "Pair_Name": pair_name, "Timeframe": tf, "Total_Trades": 1,
            "Wins": wins, "Losses": losses, "Win_Rate_%": win_rate, "Total_PnL": round(net_pnl, 2)
        }])
        df = pd.concat([df, new_row], ignore_index=True)
        
    df.to_csv(RESULTS_PATH, index=False)

init_journals()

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
            except Exception as e: logging.warning(f"Failed to auto-start MT5 process: {e}")
        elif self.path: raise RuntimeError(f"MT5_PATH non-existent: {self.path}")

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
                logging.info(f"MT5 Connected: login={mt5.account_info().login}")
                return True
            last_err = err
            try: mt5.shutdown()
            except: pass
            time.sleep(wait_sec)

        if allow_fallback:
            for i in range(1, 3):
                ok, err = _try_init(use_path=False)
                if ok and mt5.account_info(): return True
                last_err = err
                try: mt5.shutdown()
                except: pass
                time.sleep(wait_sec)
        raise RuntimeError(f"mt5.initialize failed. Error: {last_err}")

    def get_tf_constant(self, tf_str):
        mapping = {"1m": mt5.TIMEFRAME_M1, "5m": mt5.TIMEFRAME_M5, "15m": mt5.TIMEFRAME_M15, "1h": mt5.TIMEFRAME_H1, "4h": mt5.TIMEFRAME_H4, "1d": mt5.TIMEFRAME_D1}
        return mapping.get(tf_str.lower(), mt5.TIMEFRAME_M15)

    def get_ohlc_rates(self, symbol, tf_str, window=35, live=False):
        tf = self.get_tf_constant(tf_str)
        start_idx = 0 if live else 1
        rates = mt5.copy_rates_from_pos(symbol, tf, start_idx, window) 
        if rates is None or len(rates) == 0: return None
        return rates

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

        if not acc or not info1 or not info2 or sl_price_distance <= 0: return 0.01, 0.01, 0

        balance = float(acc.balance)
        risk_money = balance * (risk_pct / 100.0)
        
        loss_1lot_leg1 = (sl_price_distance / info1.trade_tick_size) * info1.trade_tick_value
        if loss_1lot_leg1 <= 0: vol_1 = info1.volume_min
        else:
            raw_vol_1 = risk_money / loss_1lot_leg1
            steps_1 = int((raw_vol_1 - info1.volume_min) / info1.volume_step)
            vol_1 = info1.volume_min + steps_1 * info1.volume_step
            
        vol_1 = max(info1.volume_min, min(vol_1, MAX_LOTS, info1.volume_max))

        dollar_value_1_lot_1 = (1.0 / info1.trade_tick_size) * info1.trade_tick_value
        dollar_value_1_lot_2 = (1.0 / info2.trade_tick_size) * info2.trade_tick_value
        
        if dollar_value_1_lot_2 > 0: raw_vol_2 = vol_1 * hedge_ratio * (dollar_value_1_lot_1 / dollar_value_1_lot_2)
        else: raw_vol_2 = info2.volume_min

        steps_2 = int((raw_vol_2 - info2.volume_min) / info2.volume_step)
        vol_2 = info2.volume_min + steps_2 * info2.volume_step
        vol_2 = max(info2.volume_min, min(vol_2, MAX_LOTS, info2.volume_max))

        return round(vol_1, 2), round(vol_2, 2), sl_price_distance

    def calc_basket_volumes(self, anomaly, anchors, risk_pct, sl_price_distance):
        acc = mt5.account_info()
        infoA = mt5.symbol_info(anomaly)
        
        if not acc or not infoA or sl_price_distance <= 0: return 0.01, [0.01] * len(anchors)

        balance = float(acc.balance)
        risk_money = balance * (risk_pct / 100.0)

        loss_1lot_A = (sl_price_distance / infoA.trade_tick_size) * infoA.trade_tick_value
        if loss_1lot_A <= 0: vol_A = infoA.volume_min
        else:
            raw_vol_A = risk_money / loss_1lot_A
            steps_A = int((raw_vol_A - infoA.volume_min) / infoA.volume_step)
            vol_A = infoA.volume_min + steps_A * infoA.volume_step
            
        vol_A = max(infoA.volume_min, min(vol_A, MAX_LOTS, infoA.volume_max))

        dollar_val_A = (vol_A / infoA.trade_tick_size) * infoA.trade_tick_value
        target_dollar_per_anchor = dollar_val_A / len(anchors)

        anchor_vols = []
        for anc in anchors:
            info_anc = mt5.symbol_info(anc)
            if not info_anc:
                anchor_vols.append(0.01)
                continue
            
            val_1lot_anc = (1.0 / info_anc.trade_tick_size) * info_anc.trade_tick_value
            if val_1lot_anc > 0: raw_vol_anc = target_dollar_per_anchor / val_1lot_anc
            else: raw_vol_anc = info_anc.volume_min
                
            steps_anc = int((raw_vol_anc - info_anc.volume_min) / info_anc.volume_step)
            v_anc = info_anc.volume_min + steps_anc * info_anc.volume_step
            v_anc = max(info_anc.volume_min, min(v_anc, MAX_LOTS, info_anc.volume_max))
            anchor_vols.append(round(v_anc, 2))

        return round(vol_A, 2), anchor_vols

    def execute_market_order_with_sl(self, symbol, side, volume, sl_distance, comment=""):
        info = mt5.symbol_info(symbol)
        if info is None: return None
        tick = mt5.symbol_info_tick(symbol)
        price = tick.ask if side == "long" else tick.bid
        
        if sl_distance > 0:
            sl_price = price - sl_distance if side == "long" else price + sl_distance
            sl_price = round(sl_price, info.digits)
        else:
            sl_price = 0.0 
            
        order_type = mt5.ORDER_TYPE_BUY if side == "long" else mt5.ORDER_TYPE_SELL
        req = {
            "action": mt5.TRADE_ACTION_DEAL, "symbol": symbol, "volume": float(volume),
            "type": order_type, "price": price, "sl": sl_price, "deviation": 20,
            "magic": MAGIC_NUMBER, "comment": comment, "type_filling": self._get_filling_mode(symbol),
        }
        res = mt5.order_send(req)
        if res and res.retcode == mt5.TRADE_RETCODE_DONE:
            logging.info(f"Execution Success: {side.upper()} {volume} lots of {symbol} (SL: {sl_price})")
            return res.order
        else:
            logging.error(f"Execution Failed for {symbol}: Retcode {res.retcode if res else 'None'}, Error: {mt5.last_error()}")
            return None

    def modify_trailing_sl(self, ticket, current_price, atr_distance, info):
        pos = mt5.positions_get(ticket=ticket)
        if not pos: return False
        p = pos[0]
        step_points = TRAIL_STEP_PIPS * 10 * info.point
        current_sl = p.sl
        
        if p.type == mt5.POSITION_TYPE_BUY:
            new_sl = current_price - atr_distance
            if new_sl > current_sl + step_points and new_sl < current_price:
                req = {"action": mt5.TRADE_ACTION_SLTP, "position": ticket, "sl": round(new_sl, info.digits), "magic": MAGIC_NUMBER}
                if mt5.order_send(req).retcode == mt5.TRADE_RETCODE_DONE: return True
        elif p.type == mt5.POSITION_TYPE_SELL:
            new_sl = current_price + atr_distance
            if (current_sl == 0.0 or new_sl < current_sl - step_points) and new_sl > current_price:
                req = {"action": mt5.TRADE_ACTION_SLTP, "position": ticket, "sl": round(new_sl, info.digits), "magic": MAGIC_NUMBER}
                if mt5.order_send(req).retcode == mt5.TRADE_RETCODE_DONE: return True
        return False

    def close_position_by_ticket(self, ticket):
        pos = mt5.positions_get(ticket=ticket)
        if not pos: return False, 0.0
        p = pos[0]
        side = "short" if p.type == mt5.POSITION_TYPE_BUY else "long" 
        req = {
            "action": mt5.TRADE_ACTION_DEAL, "symbol": p.symbol, "volume": p.volume,
            "type": mt5.ORDER_TYPE_SELL if side == "short" else mt5.ORDER_TYPE_BUY,
            "position": ticket, "price": mt5.symbol_info_tick(p.symbol).bid if side == "short" else mt5.symbol_info_tick(p.symbol).ask,
            "deviation": 20, "magic": MAGIC_NUMBER, "comment": "auto_close", "type_filling": self._get_filling_mode(p.symbol),
        }
        res = mt5.order_send(req)
        if res and res.retcode == mt5.TRADE_RETCODE_DONE: return True, p.profit 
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

    @staticmethod
    def calculate_atr(rates, window):
        df = pd.DataFrame(rates)
        if len(df) < window: return 0.0
        df['prev_close'] = df['close'].shift(1)
        df['tr1'] = df['high'] - df['low']
        df['tr2'] = abs(df['high'] - df['prev_close'])
        df['tr3'] = abs(df['low'] - df['prev_close'])
        df['tr'] = df[['tr1', 'tr2', 'tr3']].max(axis=1)
        return df['tr'].rolling(window=window).mean().iloc[-1]

class ModuleAPairs:
    def __init__(self, broker: MT5Broker):
        self.broker = broker
        self.state = {} 

    def evaluate(self, tf_triggered, is_1m_check=False):
        for name, cfg in PAIRS_CONFIG.items():
            if not cfg["active"]: continue
            if name not in self.state: self.state[name] = {"status": "flat", "tickets": []}
            status = self.state[name]["status"]

            eval_entry = (status == "flat" and not is_1m_check and cfg["tf"] == tf_triggered)
            if LIVE_1M_EXITS: eval_exit = (status != "flat" and is_1m_check)
            else: eval_exit = (status != "flat" and not is_1m_check and cfg["tf"] == tf_triggered)

            if not eval_entry and not eval_exit: continue

            use_live = is_1m_check 
            rates_A = self.broker.get_ohlc_rates(cfg["leg1"], cfg["tf"], LOOKBACK_WINDOW + ATR_PERIOD, live=use_live)
            rates_B = self.broker.get_ohlc_rates(cfg["leg2"], cfg["tf"], LOOKBACK_WINDOW + ATR_PERIOD, live=use_live)
            if rates_A is None or rates_B is None: continue
            
            pA = pd.Series([r['close'] for r in rates_A])
            pB = pd.Series([r['close'] for r in rates_B])
            z_score, _, std = MathEngine.calculate_zscore(pA, pB, cfg["hedge_ratio"], LOOKBACK_WINDOW)

            if eval_entry:
                if z_score >= Z_ENTRY or z_score <= -Z_ENTRY:
                    ok_A, sprd_A = self.broker.check_max_spread(cfg["leg1"])
                    ok_B, sprd_B = self.broker.check_max_spread(cfg["leg2"])
                    if not (ok_A and ok_B): continue
                    
                    if SL_MODE == 1: sl_dist_A = STD_MULTIPLIER * std
                    elif SL_MODE in [2, 3, 4]: sl_dist_A = ATR_MULTIPLIER * MathEngine.calculate_atr(rates_A, ATR_PERIOD)

                    vol_A, vol_B, _ = self.broker.calc_dollar_neutral_volumes(cfg["leg1"], cfg["leg2"], cfg["risk_pct"], sl_dist_A, cfg["hedge_ratio"])

                    broker_sl_dist_A = 0.0 if SL_MODE == 2 else sl_dist_A
                    if SL_MODE in [3, 4]: broker_sl_dist_B = ATR_MULTIPLIER * MathEngine.calculate_atr(rates_B, ATR_PERIOD)
                    else: broker_sl_dist_B = broker_sl_dist_A

                    reason = f"Entry (Z={round(z_score,2)}) [Mode {SL_MODE}]"

                    if z_score >= Z_ENTRY: 
                        tA = self.broker.execute_market_order_with_sl(cfg["leg1"], "short", vol_A, broker_sl_dist_A, f"ShortSprd_{name}")
                        tB = self.broker.execute_market_order_with_sl(cfg["leg2"], "long", vol_B, broker_sl_dist_B, f"ShortSprd_{name}") 
                        if tA and tB:
                            self.state[name] = {"status": "short_spread", "tickets": [tA, tB], "leg1_sym": cfg["leg1"], "leg2_sym": cfg["leg2"]}
                            log_trade_open(tA, name, cfg["tf"], cfg["leg1"], "Short", vol_A, z_score, sprd_A, reason)
                            log_trade_open(tB, name, cfg["tf"], cfg["leg2"], "Long", vol_B, z_score, sprd_B, reason)
                    elif z_score <= -Z_ENTRY: 
                        tA = self.broker.execute_market_order_with_sl(cfg["leg1"], "long", vol_A, broker_sl_dist_A, f"LongSprd_{name}")
                        tB = self.broker.execute_market_order_with_sl(cfg["leg2"], "short", vol_B, broker_sl_dist_B, f"LongSprd_{name}")
                        if tA and tB:
                            self.state[name] = {"status": "long_spread", "tickets": [tA, tB], "leg1_sym": cfg["leg1"], "leg2_sym": cfg["leg2"]}
                            log_trade_open(tA, name, cfg["tf"], cfg["leg1"], "Long", vol_A, z_score, sprd_A, reason)
                            log_trade_open(tB, name, cfg["tf"], cfg["leg2"], "Short", vol_B, z_score, sprd_B, reason)

            if eval_exit:
                open_positions = mt5.positions_get()
                open_tickets = [p.ticket for p in open_positions] if open_positions else []
                hard_sl_hit = any(t not in open_tickets for t in self.state[name]["tickets"])

                if SL_MODE == 4 and not hard_sl_hit:
                    symA, symB = self.state[name]["leg1_sym"], self.state[name]["leg2_sym"]
                    tickA, tickB = mt5.symbol_info_tick(symA), mt5.symbol_info_tick(symB)
                    infoA, infoB = mt5.symbol_info(symA), mt5.symbol_info(symB)
                    if tickA and tickB and infoA and infoB:
                        self.broker.modify_trailing_sl(self.state[name]["tickets"][0], tickA.bid if status == "long_spread" else tickA.ask, MathEngine.calculate_atr(rates_A, ATR_PERIOD) * ATR_MULTIPLIER, infoA)
                        self.broker.modify_trailing_sl(self.state[name]["tickets"][1], tickB.ask if status == "long_spread" else tickB.bid, MathEngine.calculate_atr(rates_B, ATR_PERIOD) * ATR_MULTIPLIER, infoB)

                tp_hit = (status == "long_spread" and z_score >= Z_TP) or (status == "short_spread" and z_score <= Z_TP)
                z_sl_hit = z_score >= Z_SL or z_score <= -Z_SL

                if tp_hit or z_sl_hit or hard_sl_hit:
                    reason = "TP Hit" if tp_hit else "Z-Score SL Hit" if z_sl_hit else "Hard Price SL Hit"
                    logging.info(f"[{reason}] Closing Pair {name}. Live Z-Score: {z_score:.2f}")
                    
                    net_pnl = 0.0
                    for ticket in self.state[name]["tickets"]:
                        if ticket in open_tickets or tp_hit or z_sl_hit:
                            success, pnl = self.broker.close_position_by_ticket(ticket)
                            if success or hard_sl_hit:
                                if hard_sl_hit and not success: 
                                    deals = mt5.history_deals_get(position=ticket)
                                    pnl = deals[-1].profit if deals else 0.0
                                net_pnl += pnl
                                log_trade_close(ticket, cfg["tf"], z_score, reason, pnl)
                                
                    update_results(name, cfg["tf"], net_pnl)
                    self.state[name] = {"status": "flat", "tickets": []}

class ModuleBTriads:
    def __init__(self, broker: MT5Broker):
        self.broker = broker
        self.state = {}

    def evaluate(self, tf_triggered, is_1m_check=False):
        for name, cfg in TRIADS_CONFIG.items():
            if not cfg["active"]: continue
            if name not in self.state: self.state[name] = {"status": "flat", "tickets": []}
            status = self.state[name]["status"]

            eval_entry = (status == "flat" and not is_1m_check and cfg["tf"] == tf_triggered)
            if LIVE_1M_EXITS: eval_exit = (status != "flat" and is_1m_check)
            else: eval_exit = (status != "flat" and not is_1m_check and cfg["tf"] == tf_triggered)

            if not eval_entry and not eval_exit: continue

            use_live = is_1m_check 
            rates_A = self.broker.get_ohlc_rates(cfg["anomaly"], cfg["tf"], LOOKBACK_WINDOW + ATR_PERIOD, live=use_live)
            rates_B = self.broker.get_ohlc_rates(cfg["anchor1"], cfg["tf"], LOOKBACK_WINDOW + ATR_PERIOD, live=use_live)
            rates_C = self.broker.get_ohlc_rates(cfg["anchor2"], cfg["tf"], LOOKBACK_WINDOW + ATR_PERIOD, live=use_live)

            if rates_A is None or rates_B is None or rates_C is None: continue
            pA, pB, pC = pd.Series([r['close'] for r in rates_A]), pd.Series([r['close'] for r in rates_B]), pd.Series([r['close'] for r in rates_C])

            z_AB, _, std_AB = MathEngine.calculate_zscore(pA, pB, 1.0, LOOKBACK_WINDOW)
            z_AC, _, std_AC = MathEngine.calculate_zscore(pA, pC, 1.0, LOOKBACK_WINDOW)
            z_BC, _, _ = MathEngine.calculate_zscore(pB, pC, 1.0, LOOKBACK_WINDOW)

            if eval_entry:
                anomaly_short = z_AB >= Z_ENTRY and z_AC >= Z_ENTRY and (-0.5 <= z_BC <= 0.5)
                anomaly_buy = z_AB <= -Z_ENTRY and z_AC <= -Z_ENTRY and (-0.5 <= z_BC <= 0.5)

                if anomaly_short or anomaly_buy:
                    ok_A, sprd_A = self.broker.check_max_spread(cfg["anomaly"])
                    ok_B, sprd_B = self.broker.check_max_spread(cfg["anchor1"])
                    ok_C, sprd_C = self.broker.check_max_spread(cfg["anchor2"])
                    if not (ok_A and ok_B and ok_C): continue
                    
                    if SL_MODE == 1: sl_dist_A = STD_MULTIPLIER * max(std_AB, std_AC)
                    elif SL_MODE in [2, 3, 4]: sl_dist_A = ATR_MULTIPLIER * MathEngine.calculate_atr(rates_A, ATR_PERIOD)

                    vol_A, vol_B, _ = self.broker.calc_dollar_neutral_volumes(cfg["anomaly"], cfg["anchor1"], cfg["risk_pct"], sl_dist_A, 1.0)
                    _, vol_C, _ = self.broker.calc_dollar_neutral_volumes(cfg["anomaly"], cfg["anchor2"], cfg["risk_pct"], sl_dist_A, 1.0)

                    broker_sl = 0.0 if SL_MODE == 2 else sl_dist_A
                    reason = "Triad Entry"

                    if anomaly_short:
                        tA = self.broker.execute_market_order_with_sl(cfg["anomaly"], "short", vol_A, broker_sl, f"TrdShort_{name}")
                        tB = self.broker.execute_market_order_with_sl(cfg["anchor1"], "long", vol_B, broker_sl, f"TrdShort_{name}")
                        tC = self.broker.execute_market_order_with_sl(cfg["anchor2"], "long", vol_C, broker_sl, f"TrdShort_{name}")
                        if tA and tB and tC:
                            self.state[name] = {"status": "short_anomaly", "tickets": [tA, tB, tC]}
                            log_trade_open(tA, name, cfg["tf"], cfg["anomaly"], "Short", vol_A, z_AB, sprd_A, reason)
                            log_trade_open(tB, name, cfg["tf"], cfg["anchor1"], "Long", vol_B, z_AB, sprd_B, reason)
                            log_trade_open(tC, name, cfg["tf"], cfg["anchor2"], "Long", vol_C, z_AC, sprd_C, reason)
                    elif anomaly_buy:
                        tA = self.broker.execute_market_order_with_sl(cfg["anomaly"], "long", vol_A, broker_sl, f"TrdBuy_{name}")
                        tB = self.broker.execute_market_order_with_sl(cfg["anchor1"], "short", vol_B, broker_sl, f"TrdBuy_{name}")
                        tC = self.broker.execute_market_order_with_sl(cfg["anchor2"], "short", vol_C, broker_sl, f"TrdBuy_{name}")
                        if tA and tB and tC:
                            self.state[name] = {"status": "long_anomaly", "tickets": [tA, tB, tC]}
                            log_trade_open(tA, name, cfg["tf"], cfg["anomaly"], "Long", vol_A, z_AB, sprd_A, reason)
                            log_trade_open(tB, name, cfg["tf"], cfg["anchor1"], "Short", vol_B, z_AB, sprd_B, reason)
                            log_trade_open(tC, name, cfg["tf"], cfg["anchor2"], "Short", vol_C, z_AC, sprd_C, reason)

            if eval_exit:
                open_positions = mt5.positions_get() 
                open_tickets = [p.ticket for p in open_positions] if open_positions else []
                hard_sl_hit = any(t not in open_tickets for t in self.state[name]["tickets"])

                tp_hit = (status == "long_anomaly" and z_AB >= Z_TP and z_AC >= Z_TP) or (status == "short_anomaly" and z_AB <= Z_TP and z_AC <= Z_TP)
                sl_hit = (z_AB >= Z_SL or z_AB <= -Z_SL) or (z_AC >= Z_SL or z_AC <= -Z_SL)

                if tp_hit or sl_hit or hard_sl_hit:
                    reason = "TP Hit" if tp_hit else "Z-Score SL Hit" if sl_hit else "Hard Price SL Hit"
                    logging.info(f"[{reason}] Closing Triad {name}.")
                    
                    net_pnl = 0.0
                    for ticket in self.state[name]["tickets"]:
                        if ticket in open_tickets or tp_hit or sl_hit:
                            success, pnl = self.broker.close_position_by_ticket(ticket)
                            if success or hard_sl_hit:
                                if hard_sl_hit and not success: 
                                    deals = mt5.history_deals_get(position=ticket)
                                    pnl = deals[-1].profit if deals else 0.0
                                net_pnl += pnl
                                log_trade_close(ticket, cfg["tf"], z_AB, reason, pnl)
                    
                    update_results(name, cfg["tf"], net_pnl)
                    self.state[name] = {"status": "flat", "tickets": []}

class ModuleCBasket:
    def __init__(self, broker: MT5Broker):
        self.broker = broker
        self.state = {}

    def evaluate(self, tf_triggered, is_1m_check=False):
        for name, cfg in BASKET_CONFIG.items():
            if not cfg["active"]: continue
            if name not in self.state: self.state[name] = {"status": "flat", "tickets": []}
            status = self.state[name]["status"]

            eval_entry = (status == "flat" and not is_1m_check and cfg["tf"] == tf_triggered)
            if LIVE_1M_EXITS: eval_exit = (status != "flat" and is_1m_check)
            else: eval_exit = (status != "flat" and not is_1m_check and cfg["tf"] == tf_triggered)

            if not eval_entry and not eval_exit: continue

            use_live = is_1m_check 
            rA = self.broker.get_ohlc_rates(cfg["anomaly"], cfg["tf"], LOOKBACK_WINDOW + ATR_PERIOD, live=use_live)
            rB = self.broker.get_ohlc_rates(cfg["anchors"][0], cfg["tf"], LOOKBACK_WINDOW + ATR_PERIOD, live=use_live)
            rC = self.broker.get_ohlc_rates(cfg["anchors"][1], cfg["tf"], LOOKBACK_WINDOW + ATR_PERIOD, live=use_live)
            rD = self.broker.get_ohlc_rates(cfg["anchors"][2], cfg["tf"], LOOKBACK_WINDOW + ATR_PERIOD, live=use_live)

            if rA is None or rB is None or rC is None or rD is None: continue
            pA, pB, pC, pD = pd.Series([r['close'] for r in rA]), pd.Series([r['close'] for r in rB]), pd.Series([r['close'] for r in rC]), pd.Series([r['close'] for r in rD])

            z_AB, _, std_AB = MathEngine.calculate_zscore(pA, pB, 1.0, LOOKBACK_WINDOW)
            z_AC, _, std_AC = MathEngine.calculate_zscore(pA, pC, 1.0, LOOKBACK_WINDOW)
            z_AD, _, std_AD = MathEngine.calculate_zscore(pA, pD, 1.0, LOOKBACK_WINDOW)
            z_BC, _, _ = MathEngine.calculate_zscore(pB, pC, 1.0, LOOKBACK_WINDOW)
            z_BD, _, _ = MathEngine.calculate_zscore(pB, pD, 1.0, LOOKBACK_WINDOW)
            z_CD, _, _ = MathEngine.calculate_zscore(pC, pD, 1.0, LOOKBACK_WINDOW)

            anomaly_z_scores = [z_AB, z_AC, z_AD]
            anchor_z_scores = [z_BC, z_BD, z_CD]

            if eval_entry:
                anomaly_short = all(z >= Z_ENTRY for z in anomaly_z_scores) and all(-0.5 <= z <= 0.5 for z in anchor_z_scores)
                anomaly_buy = all(z <= -Z_ENTRY for z in anomaly_z_scores) and all(-0.5 <= z <= 0.5 for z in anchor_z_scores)

                if anomaly_short or anomaly_buy:
                    checks = [self.broker.check_max_spread(s) for s in [cfg["anomaly"]] + cfg["anchors"]]
                    if not all(c[0] for c in checks): continue
                    
                    if SL_MODE == 1: sl_dist_A = STD_MULTIPLIER * max([std_AB, std_AC, std_AD])
                    elif SL_MODE in [2, 3, 4]: sl_dist_A = ATR_MULTIPLIER * MathEngine.calculate_atr(rA, ATR_PERIOD)

                    vol_A, anchor_vols = self.broker.calc_basket_volumes(cfg["anomaly"], cfg["anchors"], cfg["risk_pct"], sl_dist_A)
                    broker_sl = 0.0 if SL_MODE == 2 else sl_dist_A
                    reason = "Basket Entry"

                    if anomaly_short:
                        tA = self.broker.execute_market_order_with_sl(cfg["anomaly"], "short", vol_A, broker_sl, f"BskShort_{name}")
                        t_anchors = [self.broker.execute_market_order_with_sl(cfg["anchors"][i], "long", anchor_vols[i], broker_sl, f"BskShort_{name}") for i in range(3)]
                        if tA and all(t_anchors):
                            self.state[name] = {"status": "short_anomaly", "tickets": [tA] + t_anchors}
                            log_trade_open(tA, name, cfg["tf"], cfg["anomaly"], "Short", vol_A, z_AB, 0, reason)
                            for i, t in enumerate(t_anchors): log_trade_open(t, name, cfg["tf"], cfg["anchors"][i], "Long", anchor_vols[i], anomaly_z_scores[i], 0, reason)
                                
                    elif anomaly_buy:
                        tA = self.broker.execute_market_order_with_sl(cfg["anomaly"], "long", vol_A, broker_sl, f"BskBuy_{name}")
                        t_anchors = [self.broker.execute_market_order_with_sl(cfg["anchors"][i], "short", anchor_vols[i], broker_sl, f"BskBuy_{name}") for i in range(3)]
                        if tA and all(t_anchors):
                            self.state[name] = {"status": "long_anomaly", "tickets": [tA] + t_anchors}
                            log_trade_open(tA, name, cfg["tf"], cfg["anomaly"], "Long", vol_A, z_AB, 0, reason)
                            for i, t in enumerate(t_anchors): log_trade_open(t, name, cfg["tf"], cfg["anchors"][i], "Short", anchor_vols[i], anomaly_z_scores[i], 0, reason)

            if eval_exit:
                open_positions = mt5.positions_get() 
                open_tickets = [p.ticket for p in open_positions] if open_positions else []
                hard_sl_hit = any(t not in open_tickets for t in self.state[name]["tickets"])

                tp_hit = (status == "long_anomaly" and all(z >= Z_TP for z in anomaly_z_scores)) or (status == "short_anomaly" and all(z <= Z_TP for z in anomaly_z_scores))
                sl_hit = any(z >= Z_SL or z <= -Z_SL for z in anomaly_z_scores)

                if tp_hit or sl_hit or hard_sl_hit:
                    reason = "TP Hit" if tp_hit else "Z-Score SL Hit" if sl_hit else "Hard Price SL Hit"
                    logging.info(f"[{reason}] Closing Basket {name}.")
                    
                    net_pnl = 0.0
                    for ticket in self.state[name]["tickets"]:
                        if ticket in open_tickets or tp_hit or sl_hit:
                            success, pnl = self.broker.close_position_by_ticket(ticket)
                            if success or hard_sl_hit:
                                if hard_sl_hit and not success: 
                                    deals = mt5.history_deals_get(position=ticket)
                                    pnl = deals[-1].profit if deals else 0.0
                                net_pnl += pnl
                                log_trade_close(ticket, cfg["tf"], z_AB, reason, pnl)
                                
                    update_results(name, cfg["tf"], net_pnl)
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
        self.basket_engine = ModuleCBasket(self.broker) 
        self.last_candle_times = {"1m": 0, "5m": 0, "15m": 0, "1h": 0, "4h": 0, "1d": 0}

    def get_last_closed_bar_time(self, tf_str):
        tf = self.broker.get_tf_constant(tf_str)
        rates = mt5.copy_rates_from_pos("EURUSD", tf, 0, 2) 
        if rates is None or len(rates) < 2: return 0
        return int(rates[0]["time"])

    def wait_for_new_candle(self):
        while True:
            time.sleep(2) 
            for tf in ["1m", "5m", "15m", "1h", "4h", "1d"]:
                current_time = self.get_last_closed_bar_time(tf)
                if self.last_candle_times[tf] == 0:
                    self.last_candle_times[tf] = current_time
                    continue
                if current_time > self.last_candle_times[tf]:
                    if tf != "1m": logging.info(f"New {tf.upper()} candle close detected. Checking for Entries.")
                    self.last_candle_times[tf] = current_time
                    return tf

    def run(self):
        mode_text = "Live 1-Minute Exit Monitoring" if LIVE_1M_EXITS else "Exits Only on Native Candle Close"
        logging.info(f"Starting StatArb Orchestrator... [{mode_text}]")
        
        while True:
            try:
                tf_triggered = self.wait_for_new_candle()
                
                # --- EXIT CLOCK ---
                if LIVE_1M_EXITS and tf_triggered == "1m":
                    self.pairs_engine.evaluate(tf_triggered, is_1m_check=True)
                    self.triads_engine.evaluate(tf_triggered, is_1m_check=True)
                    self.basket_engine.evaluate(tf_triggered, is_1m_check=True)
                
                # --- ENTRY / NATIVE TF CLOCK ---
                elif tf_triggered != "1m":
                    self.pairs_engine.evaluate(tf_triggered, is_1m_check=False)
                    self.triads_engine.evaluate(tf_triggered, is_1m_check=False)
                    self.basket_engine.evaluate(tf_triggered, is_1m_check=False)
                    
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