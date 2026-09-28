import os
import csv
import json
import time
import logging
import warnings
import subprocess
import platform
import numpy as np
import pandas as pd
import MetaTrader5 as mt5
from datetime import datetime

# Suppress Pandas FutureWarnings to keep the terminal clean
warnings.simplefilter(action='ignore', category=FutureWarning)

# =============================================================================
# 1. CONTROL PARAMETERS & CONFIGURATION HEAD
# =============================================================================

MT5_PATH = r"C:\MetaTrader 5_A\terminal64.exe"
MT5_LOGIN = int(os.getenv("MT5_LOGIN", "0"))         
MT5_PASSWORD = os.getenv("MT5_PASSWORD", "")     
MT5_SERVER = "Alpari-MT5-Demo" 

MAGIC_NUMBER = 0
MAX_LOTS = 0.05           
MAX_SPREAD_PIPS = 3.0    

# --- The Goldilocks Entry Zone ---
Z_ENTRY = 2.0            
Z_ENTRY_MAX = 2.5        
Z_TP = 0.0               
Z_SL = 3.5               

# --- NEW: v3.07 Machine Learning & Dynamic Algorithms ---
USE_DYNAMIC_HEDGE_RATIO = True  # Uses a 2D Kalman Filter to continuously adapt Hedge Ratios
DYNAMIC_ENGINE = "KALMAN"       # Options: "TF_DICT" | "KALMAN" | "HURST"

# --- Emergency Account Protections (Kill Switches) ---
USE_HARD_CASH_SL = True
HARD_CASH_SL_USD = -40.00       # Kills trade if physical cash hits this drawdown

USE_TIME_STOP = False
MAX_HOLD_HOURS = 24             # Kills trade if held longer than 24 hours

# --- Dynamic Timeframe Lookbacks ---
TF_LOOKBACK = {
    "5m": 288,   
    "15m": 96,   
    "1h": 120,   
    "4h": 90,    
    "1d": 30     
}

# --- Portfolio Exposure Limits ---
MAX_1H_OPEN_PAIRS = 6

LIVE_1M_EXITS = False
SL_MODE = 2
STD_MULTIPLIER = 1.5     
ATR_MULTIPLIER = 3.0     
ATR_PERIOD = 14          
TRAIL_STEP_PIPS = 2.0    

# --- Time Decay Protections ---
USE_MIN_PNL_GATE = False
MIN_PNL_GATE_USD = 0.50
USE_ANCHORED_MEAN = True

# --- CSV Journal & Memory Paths ---
JOURNAL_PATH = "statarb_journal_master.csv"
RESULTS_PATH = "statarb_results.csv"
MEMORY_PATH = "statarb_memory.json"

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
# 2. STATE RECOVERY & LOGGING SETUP
# =============================================================================
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s', handlers=[logging.FileHandler("statarb_execution.log"), logging.StreamHandler()])

GLOBAL_MEMORY = {}

def load_memory():
    global GLOBAL_MEMORY
    if os.path.exists(MEMORY_PATH):
        try:
            with open(MEMORY_PATH, 'r') as f:
                GLOBAL_MEMORY = json.load(f)
            logging.info("State Recovery: Memory loaded successfully. Resuming active trades.")
        except Exception as e:
            logging.error(f"State Recovery Error: {e}")
            GLOBAL_MEMORY = {}

def save_memory():
    try:
        with open(MEMORY_PATH, 'w') as f:
            json.dump(GLOBAL_MEMORY, f, indent=4)
    except Exception as e:
        logging.error(f"Error saving memory to JSON: {e}")

def init_journals():
    columns_journal = ["Ticket", "Pair_Name", "Timeframe", "Symbol", "Type", "Volume", "Entry_Time", "Entry_Z_Score", "Spread_Pips", "Entry_Reason", "Exit_Time", "Exit_Z_Score", "Exit_Reason", "PnL"]
    columns_results = ["Pair_Name", "Timeframe", "Total_Trades", "Wins", "Losses", "Win_Rate_%", "Total_PnL"]
    
    if not os.path.exists(JOURNAL_PATH): pd.DataFrame(columns=columns_journal).to_csv(JOURNAL_PATH, index=False)
    for tf in ["1m", "5m", "15m", "1h", "4h", "1d"]:
        tf_path = f"statarb_journal_{tf}.csv"
        if not os.path.exists(tf_path): pd.DataFrame(columns=columns_journal).to_csv(tf_path, index=False)
    if not os.path.exists(RESULTS_PATH): pd.DataFrame(columns=columns_results).to_csv(RESULTS_PATH, index=False)

def log_trade_open(ticket, pair_name, tf, symbol, trade_type, vol, z_score, spread, reason):
    entry_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    new_row = pd.DataFrame([{
        "Ticket": str(ticket), "Pair_Name": pair_name, "Timeframe": tf, "Symbol": symbol,
        "Type": trade_type, "Volume": str(vol), "Entry_Time": entry_time,
        "Entry_Z_Score": str(round(z_score, 2)), "Spread_Pips": str(round(spread, 2)),
        "Entry_Reason": reason, "Exit_Time": "", "Exit_Z_Score": "", "Exit_Reason": "", "PnL": ""
    }])
    new_row.to_csv(JOURNAL_PATH, mode='a', header=False, index=False)
    new_row.to_csv(f"statarb_journal_{tf}.csv", mode='a', header=False, index=False)

def log_trade_close(ticket, tf, exit_z_score, exit_reason, pnl):
    exit_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    for path in [JOURNAL_PATH, f"statarb_journal_{tf}.csv"]:
        if os.path.exists(path):
            df = pd.read_csv(path, dtype=str)
            idx = df.index[df['Ticket'] == str(ticket)].tolist()
            if idx:
                df.loc[idx[0], 'Exit_Time'] = exit_time
                df.loc[idx[0], 'Exit_Z_Score'] = str(round(exit_z_score, 2))
                df.loc[idx[0], 'Exit_Reason'] = exit_reason
                df.loc[idx[0], 'PnL'] = str(round(pnl, 2))
                df.to_csv(path, index=False)

def update_results(pair_name, tf, net_pnl):
    columns_results = ["Pair_Name", "Timeframe", "Total_Trades", "Wins", "Losses", "Win_Rate_%", "Total_PnL"]
    
    if os.path.exists(RESULTS_PATH):
        try: df = pd.read_csv(RESULTS_PATH)
        except pd.errors.EmptyDataError: df = pd.DataFrame(columns=columns_results)
    else: df = pd.DataFrame(columns=columns_results)
    
    if not df.empty and pair_name in df['Pair_Name'].values:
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
        df.loc[len(df)] = {
            "Pair_Name": pair_name, "Timeframe": tf, "Total_Trades": 1,
            "Wins": wins, "Losses": losses, "Win_Rate_%": win_rate, "Total_PnL": round(net_pnl, 2)
        }
    df.to_csv(RESULTS_PATH, index=False)

init_journals()

# =============================================================================
# 3. BROKER API WRAPPER (MT5)
# =============================================================================
class MT5Broker:
    def __init__(self, path=MT5_PATH, login=MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER):
        self.path = path; self.login = login; self.password = password; self.server = server

    def connect(self, attempts=4, wait_sec=2.5, allow_fallback=True):
        if self.path and os.path.exists(self.path):
            try: subprocess.Popen([self.path, "/portable"], close_fds=(platform.system() != "Windows")); time.sleep(1.0) 
            except Exception as e: logging.warning(f"Failed to auto-start MT5 process: {e}")
        
        for i in range(attempts):
            ok = mt5.initialize(path=self.path, login=int(self.login), password=self.password, server=self.server)
            if ok and mt5.account_info():
                logging.info(f"MT5 Connected: login={mt5.account_info().login}")
                return True
            time.sleep(wait_sec)
        raise RuntimeError("mt5.initialize failed.")

    def get_tf_constant(self, tf_str):
        mapping = {"1m": mt5.TIMEFRAME_M1, "5m": mt5.TIMEFRAME_M5, "15m": mt5.TIMEFRAME_M15, "1h": mt5.TIMEFRAME_H1, "4h": mt5.TIMEFRAME_H4, "1d": mt5.TIMEFRAME_D1}
        return mapping.get(tf_str.lower(), mt5.TIMEFRAME_M15)

    def get_ohlc_rates(self, symbol, tf_str, window=35, live=False):
        tf = self.get_tf_constant(tf_str)
        start_idx = 0 if live else 1
        rates = mt5.copy_rates_from_pos(symbol, tf, start_idx, window) 
        return rates if rates is not None and len(rates) > 0 else None

    def check_max_spread(self, symbol):
        tick, info = mt5.symbol_info_tick(symbol), mt5.symbol_info(symbol)
        if not tick or not info: return False, 0
        spread_pips = (tick.ask - tick.bid) / (info.point * 10) 
        return spread_pips <= MAX_SPREAD_PIPS, spread_pips

    def _get_filling_mode(self, symbol):
        info = mt5.symbol_info(symbol)
        if not info: return mt5.ORDER_FILLING_IOC
        if info.filling_mode == 1: return mt5.ORDER_FILLING_FOK
        elif info.filling_mode == 2: return mt5.ORDER_FILLING_IOC
        else: return mt5.ORDER_FILLING_IOC

    def calc_dollar_neutral_volumes(self, leg1, leg2, risk_pct, sl_price_distance, hedge_ratio):
        acc, info1, info2 = mt5.account_info(), mt5.symbol_info(leg1), mt5.symbol_info(leg2)
        if not acc or not info1 or not info2 or sl_price_distance <= 0: return 0.01, 0.01, 0

        risk_money = float(acc.balance) * (risk_pct / 100.0)
        loss_1lot_leg1 = (sl_price_distance / info1.trade_tick_size) * info1.trade_tick_value
        
        if loss_1lot_leg1 <= 0: vol_1 = info1.volume_min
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
        vol_2 = max(info2.volume_min, min(info2.volume_min + steps_2 * info2.volume_step, MAX_LOTS, info2.volume_max))

        return round(vol_1, 2), round(vol_2, 2), sl_price_distance

    def calc_basket_volumes(self, anomaly, anchors, risk_pct, sl_price_distance):
        acc, infoA = mt5.account_info(), mt5.symbol_info(anomaly)
        if not acc or not infoA or sl_price_distance <= 0: return 0.01, [0.01] * len(anchors)

        risk_money = float(acc.balance) * (risk_pct / 100.0)
        loss_1lot_A = (sl_price_distance / infoA.trade_tick_size) * infoA.trade_tick_value
        
        if loss_1lot_A <= 0: vol_A = infoA.volume_min
        else:
            raw_vol_A = risk_money / loss_1lot_A
            steps_A = int((raw_vol_A - infoA.volume_min) / infoA.volume_step)
            vol_A = infoA.volume_min + steps_A * infoA.volume_step
            
        vol_A = max(infoA.volume_min, min(vol_A, MAX_LOTS, infoA.volume_max))
        target_dollar_per_anchor = ((vol_A / infoA.trade_tick_size) * infoA.trade_tick_value) / len(anchors)

        anchor_vols = []
        for anc in anchors:
            info_anc = mt5.symbol_info(anc)
            if not info_anc: 
                anchor_vols.append(0.01)
                continue
            val_1lot_anc = (1.0 / info_anc.trade_tick_size) * info_anc.trade_tick_value
            if val_1lot_anc > 0:
                raw_vol_anc = target_dollar_per_anchor / val_1lot_anc
            else:
                raw_vol_anc = info_anc.volume_min
                
            steps_anc = int((raw_vol_anc - info_anc.volume_min) / info_anc.volume_step)
            v_anc = max(info_anc.volume_min, min(info_anc.volume_min + steps_anc * info_anc.volume_step, MAX_LOTS, info_anc.volume_max))
            anchor_vols.append(round(v_anc, 2))

        return round(vol_A, 2), anchor_vols

    def execute_market_order_with_sl(self, symbol, side, volume, sl_distance, comment=""):
        info, tick = mt5.symbol_info(symbol), mt5.symbol_info_tick(symbol)
        if not info or not tick: return None
        
        price = tick.ask if side == "long" else tick.bid
        
        if sl_distance > 0:
            sl_price = round(price - sl_distance if side == "long" else price + sl_distance, info.digits)
        else:
            sl_price = 0.0
            
        req = {
            "action": mt5.TRADE_ACTION_DEAL, "symbol": symbol, "volume": float(volume),
            "type": mt5.ORDER_TYPE_BUY if side == "long" else mt5.ORDER_TYPE_SELL, 
            "price": price, "sl": sl_price, "deviation": 20, "magic": MAGIC_NUMBER, 
            "comment": comment, "type_filling": self._get_filling_mode(symbol),
        }
        res = mt5.order_send(req)
        if res and res.retcode == mt5.TRADE_RETCODE_DONE:
            logging.info(f"Execution Success: {side.upper()} {volume} lots of {symbol} (SL: {sl_price})")
            return res.order
        
        logging.error(f"Execution Failed for {symbol}: Retcode {res.retcode if res else 'None'}, Error: {mt5.last_error()}")
        return None

    def modify_trailing_sl(self, ticket, current_price, atr_distance, info):
        pos = mt5.positions_get(ticket=ticket)
        if not pos: return False
        
        p = pos[0]
        step_points = TRAIL_STEP_PIPS * 10 * info.point
        
        if p.type == mt5.POSITION_TYPE_BUY:
            new_sl = current_price - atr_distance
            if new_sl > p.sl + step_points and new_sl < current_price:
                req = {"action": mt5.TRADE_ACTION_SLTP, "position": ticket, "sl": round(new_sl, info.digits), "magic": MAGIC_NUMBER}
                if mt5.order_send(req).retcode == mt5.TRADE_RETCODE_DONE: return True
        elif p.type == mt5.POSITION_TYPE_SELL:
            new_sl = current_price + atr_distance
            if (p.sl == 0.0 or new_sl < p.sl - step_points) and new_sl > current_price:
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
        return (True, p.profit) if res and res.retcode == mt5.TRADE_RETCODE_DONE else (False, 0.0)

# =============================================================================
# 4. MATH ENGINE & STRATEGY MODULES
# =============================================================================
class MathEngine:
    @staticmethod
    def calculate_hurst(ts):
        if len(ts) < 20: return 0.5
        lags = range(2, min(20, len(ts)//2))
        tau = [np.std(np.subtract(ts[lag:], ts[:-lag])) for lag in lags]
        poly = np.polyfit(np.log(lags), np.log(tau), 1)
        return poly[0] * 2.0

    @staticmethod
    def calculate_kalman_mean(spread):
        Q, R = 1e-5, 1e-3
        xhat, P = spread.iloc[0], 1.0
        for z in spread:
            Pminus = P + Q
            K = Pminus / (Pminus + R)
            xhat = xhat + K * (z - xhat)
            P = (1 - K) * Pminus
        return xhat

    @staticmethod
    def calculate_kalman_hedge_ratio(price_A, price_B):
        """ Applies a 2D Kalman Filter to continuously compute dynamic Beta (Hedge Ratio) """
        Q, R = 1e-5, 1e-3
        theta = np.zeros(2) # [beta, alpha]
        P = np.zeros((2, 2))
        for i in range(len(price_A)):
            F = np.array([price_B.iloc[i], 1.0])
            y = price_A.iloc[i]
            
            P = P + np.eye(2) * Q
            yhat = F.dot(theta)
            e = y - yhat
            
            S = F.dot(P).dot(F.T) + R
            K = P.dot(F.T) / S
            
            theta = theta + K * e
            P = P - np.outer(K, F).dot(P)
            
        return round(theta[0], 4)

    @staticmethod
    def calculate_zscore(price_A, price_B, hedge_ratio, base_lw, engine):
        spread = price_A - (hedge_ratio * price_B)
        current_spread = spread.iloc[-1]
        
        if engine == "KALMAN":
            mean = MathEngine.calculate_kalman_mean(spread)
            std = spread.rolling(window=base_lw).std().iloc[-1]
        elif engine == "HURST":
            h = MathEngine.calculate_hurst(spread.values)
            dynamic_lw = int(base_lw * (h / 0.5))
            dynamic_lw = max(10, min(dynamic_lw, 300))
            mean = spread.rolling(window=dynamic_lw).mean().iloc[-1]
            std = spread.rolling(window=dynamic_lw).std().iloc[-1]
        else: 
            mean = spread.rolling(window=base_lw).mean().iloc[-1]
            std = spread.rolling(window=base_lw).std().iloc[-1]

        if std == 0:
            return 0, current_spread, std, mean
            
        return (current_spread - mean) / std, current_spread, std, mean

    @staticmethod
    def calculate_atr(rates, window):
        df = pd.DataFrame(rates)
        if len(df) < window: return 0.0
        df['prev_close'] = df['close'].shift(1)
        df['tr1'] = df['high'] - df['low']
        df['tr2'] = abs(df['high'] - df['prev_close'])
        df['tr3'] = abs(df['low'] - df['prev_close'])
        return df[['tr1', 'tr2', 'tr3']].max(axis=1).rolling(window=window).mean().iloc[-1]

class ModuleAPairs:
    def __init__(self, broker: MT5Broker):
        self.broker = broker
        if "PAIRS" not in GLOBAL_MEMORY:
            GLOBAL_MEMORY["PAIRS"] = {}
        self.state = GLOBAL_MEMORY["PAIRS"]

    def evaluate(self, tf_triggered, is_1m_check=False):
        active_1h_pairs = sum(1 for name, st in self.state.items() if PAIRS_CONFIG.get(name, {}).get("tf") == "1h" and st["status"] not in ["flat", "cooldown"])

        for name, cfg in PAIRS_CONFIG.items():
            if not cfg["active"]: continue
            if name not in self.state: self.state[name] = {"status": "flat", "tickets": []}
            status = self.state[name]["status"]

            eval_entry = (status == "flat" and not is_1m_check and cfg["tf"] == tf_triggered)
            eval_exit = (status in ["short_spread", "long_spread"] and is_1m_check) if LIVE_1M_EXITS else (status in ["short_spread", "long_spread"] and not is_1m_check and cfg["tf"] == tf_triggered)
            
            if not eval_entry and not eval_exit and status != "cooldown": continue

            if eval_entry and cfg["tf"] == "1h" and active_1h_pairs >= MAX_1H_OPEN_PAIRS:
                continue 

            lookback = TF_LOOKBACK.get(cfg["tf"], 30)

            rates_A = self.broker.get_ohlc_rates(cfg["leg1"], cfg["tf"], lookback + max(ATR_PERIOD, 100), live=is_1m_check)
            rates_B = self.broker.get_ohlc_rates(cfg["leg2"], cfg["tf"], lookback + max(ATR_PERIOD, 100), live=is_1m_check)
            if rates_A is None or rates_B is None: continue
            
            pA, pB = pd.Series([r['close'] for r in rates_A]), pd.Series([r['close'] for r in rates_B])
            
            # --- Dynamic Hedge Ratio Engine ---
            current_hr = cfg["hedge_ratio"]
            if USE_DYNAMIC_HEDGE_RATIO:
                current_hr = MathEngine.calculate_kalman_hedge_ratio(pA, pB)

            z_score, spread_val, std, mean = MathEngine.calculate_zscore(pA, pB, current_hr, lookback, DYNAMIC_ENGINE)

            # --- Cooldown Check ---
            if status == "cooldown":
                if abs(z_score) < (Z_ENTRY / 2.0):  
                    logging.info(f"[{name}] Cooldown cleared. Spread has normalized.")
                    self.state[name] = {"status": "flat", "tickets": []}
                    save_memory()
                continue

            if status in ["short_spread", "long_spread"] and USE_ANCHORED_MEAN:
                anc_mean = self.state[name].get("anc_mean", mean)
                anc_std = self.state[name].get("anc_std", std)
                anc_hr = self.state[name].get("anc_hr", current_hr)
                
                # Recalculate with Anchored Hedge Ratio to match physical volumes held
                spread_val_anc = pA.iloc[-1] - (anc_hr * pB.iloc[-1])
                z_score = (spread_val_anc - anc_mean) / anc_std if anc_std != 0 else 0
                current_hr = anc_hr # Keep it anchored for exit evaluation

            if eval_entry:
                if USE_DYNAMIC_HEDGE_RATIO:
                    logging.info(f"[Scanner] {name} ({cfg['tf']}) | Z: {z_score:.2f} | Dyn_HR: {current_hr:.4f}")
                else:
                    logging.info(f"[Scanner] {name} ({cfg['tf']}) | Z-Score: {z_score:.2f}")

                valid_short = Z_ENTRY <= z_score <= Z_ENTRY_MAX
                valid_long  = -Z_ENTRY_MAX <= z_score <= -Z_ENTRY

                if valid_short or valid_long:
                    ok_A, sprd_A = self.broker.check_max_spread(cfg["leg1"])
                    ok_B, sprd_B = self.broker.check_max_spread(cfg["leg2"])
                    if not (ok_A and ok_B): 
                        logging.warning(f"[{name}] Entry Blocked: Spread too wide (Leg1: {sprd_A:.1f}, Leg2: {sprd_B:.1f} / Max: {MAX_SPREAD_PIPS})")
                        continue
                    
                    sl_dist_A = STD_MULTIPLIER * std if SL_MODE == 1 else ATR_MULTIPLIER * MathEngine.calculate_atr(rates_A[-30:], ATR_PERIOD)
                    
                    # Volume Sizer uses the Dynamic HR, perfectly neutralizing the dollars
                    vol_A, vol_B, _ = self.broker.calc_dollar_neutral_volumes(cfg["leg1"], cfg["leg2"], cfg["risk_pct"], sl_dist_A, current_hr)
                    
                    broker_sl_A = 0.0 if SL_MODE == 2 else sl_dist_A
                    broker_sl_B = ATR_MULTIPLIER * MathEngine.calculate_atr(rates_B[-30:], ATR_PERIOD) if SL_MODE in [3, 4] else broker_sl_A
                    reason = f"Entry (Z={round(z_score,2)})"

                    if valid_short: 
                        tA = self.broker.execute_market_order_with_sl(cfg["leg1"], "short", vol_A, broker_sl_A, f"ShortSprd_{name}")
                        tB = self.broker.execute_market_order_with_sl(cfg["leg2"], "long", vol_B, broker_sl_B, f"ShortSprd_{name}") 
                        if tA and tB:
                            self.state[name] = {"status": "short_spread", "tickets": [int(tA), int(tB)], "leg1_sym": cfg["leg1"], "leg2_sym": cfg["leg2"], "anc_mean": float(mean), "anc_std": float(std), "anc_hr": float(current_hr)}
                            save_memory()
                            log_trade_open(tA, name, cfg["tf"], cfg["leg1"], "Short", vol_A, z_score, sprd_A, reason)
                            log_trade_open(tB, name, cfg["tf"], cfg["leg2"], "Long", vol_B, z_score, sprd_B, reason)
                            if cfg["tf"] == "1h": active_1h_pairs += 1
                    elif valid_long: 
                        tA = self.broker.execute_market_order_with_sl(cfg["leg1"], "long", vol_A, broker_sl_A, f"LongSprd_{name}")
                        tB = self.broker.execute_market_order_with_sl(cfg["leg2"], "short", vol_B, broker_sl_B, f"LongSprd_{name}")
                        if tA and tB:
                            self.state[name] = {"status": "long_spread", "tickets": [int(tA), int(tB)], "leg1_sym": cfg["leg1"], "leg2_sym": cfg["leg2"], "anc_mean": float(mean), "anc_std": float(std), "anc_hr": float(current_hr)}
                            save_memory()
                            log_trade_open(tA, name, cfg["tf"], cfg["leg1"], "Long", vol_A, z_score, sprd_A, reason)
                            log_trade_open(tB, name, cfg["tf"], cfg["leg2"], "Short", vol_B, z_score, sprd_B, reason)
                            if cfg["tf"] == "1h": active_1h_pairs += 1

            if eval_exit:
                open_positions = mt5.positions_get()
                if open_positions is None and mt5.last_error()[0] != 1: continue 
                open_tickets = [p.ticket for p in open_positions] if open_positions else []
                
                hard_sl_hit = any(t not in open_tickets for t in self.state[name]["tickets"])
                time_sl_hit = False
                cash_sl_hit = False

                live_pnl = 0.0
                max_open_time = 0
                
                if not hard_sl_hit:
                    for t in self.state[name]["tickets"]:
                        pos = mt5.positions_get(ticket=t)
                        if pos: 
                            live_pnl += pos[0].profit
                            if pos[0].time > 0:
                                trade_age_hours = (time.time() - pos[0].time) / 3600.0
                                if trade_age_hours > max_open_time:
                                    max_open_time = trade_age_hours

                    if USE_HARD_CASH_SL and live_pnl <= HARD_CASH_SL_USD:
                        cash_sl_hit = True
                    if USE_TIME_STOP and max_open_time >= MAX_HOLD_HOURS:
                        time_sl_hit = True

                if SL_MODE == 4 and not hard_sl_hit:
                    symA, symB = self.state[name]["leg1_sym"], self.state[name]["leg2_sym"]
                    tA, tB = mt5.symbol_info_tick(symA), mt5.symbol_info_tick(symB)
                    iA, iB = mt5.symbol_info(symA), mt5.symbol_info(symB)
                    if tA and tB and iA and iB:
                        self.broker.modify_trailing_sl(self.state[name]["tickets"][0], tA.bid if status == "long_spread" else tA.ask, MathEngine.calculate_atr(rates_A[-30:], ATR_PERIOD) * ATR_MULTIPLIER, iA)
                        self.broker.modify_trailing_sl(self.state[name]["tickets"][1], tB.ask if status == "long_spread" else tB.bid, MathEngine.calculate_atr(rates_B[-30:], ATR_PERIOD) * ATR_MULTIPLIER, iB)

                tp_hit = (status == "long_spread" and z_score >= Z_TP) or (status == "short_spread" and z_score <= Z_TP)
                z_sl_hit = z_score >= Z_SL or z_score <= -Z_SL
                
                if tp_hit and USE_MIN_PNL_GATE and live_pnl < MIN_PNL_GATE_USD:
                    tp_hit = False

                if tp_hit or z_sl_hit or hard_sl_hit or cash_sl_hit or time_sl_hit:
                    if tp_hit: reason = "TP Hit"
                    elif z_sl_hit: reason = "Z-Score SL Hit"
                    elif cash_sl_hit: reason = "Hard Cash SL Hit"
                    elif time_sl_hit: reason = "Time Stop Hit"
                    else: reason = "Hard Price SL Hit"
                    
                    logging.info(f"[{reason}] Closing Pair {name}. Live Z-Score: {z_score:.2f}, PnL: ${live_pnl:.2f}")
                    
                    net_pnl = 0.0
                    for ticket in self.state[name]["tickets"]:
                        if ticket in open_tickets or tp_hit or z_sl_hit or cash_sl_hit or time_sl_hit:
                            success, pnl = self.broker.close_position_by_ticket(ticket)
                            if success or hard_sl_hit:
                                if hard_sl_hit and not success: 
                                    deals = mt5.history_deals_get(position=ticket)
                                    pnl = deals[-1].profit if deals else 0.0
                                net_pnl += pnl
                                log_trade_close(ticket, cfg["tf"], z_score, reason, pnl)
                                
                    update_results(name, cfg["tf"], net_pnl)
                    
                    if z_sl_hit or hard_sl_hit or cash_sl_hit or time_sl_hit:
                        self.state[name] = {"status": "cooldown", "tickets": []}
                    else:
                        self.state[name] = {"status": "flat", "tickets": []}
                    save_memory()

class ModuleBTriads:
    def __init__(self, broker: MT5Broker):
        self.broker = broker
        if "TRIADS" not in GLOBAL_MEMORY:
            GLOBAL_MEMORY["TRIADS"] = {}
        self.state = GLOBAL_MEMORY["TRIADS"]

    def evaluate(self, tf_triggered, is_1m_check=False):
        for name, cfg in TRIADS_CONFIG.items():
            if not cfg["active"]: continue
            if name not in self.state: self.state[name] = {"status": "flat", "tickets": []}
            status = self.state[name]["status"]

            eval_entry = (status == "flat" and not is_1m_check and cfg["tf"] == tf_triggered)
            eval_exit = (status in ["short_anomaly", "long_anomaly"] and is_1m_check) if LIVE_1M_EXITS else (status in ["short_anomaly", "long_anomaly"] and not is_1m_check and cfg["tf"] == tf_triggered)
            if not eval_entry and not eval_exit and status != "cooldown": continue

            lookback = TF_LOOKBACK.get(cfg["tf"], 30)

            rA = self.broker.get_ohlc_rates(cfg["anomaly"], cfg["tf"], lookback + max(ATR_PERIOD, 100), live=is_1m_check)
            rB = self.broker.get_ohlc_rates(cfg["anchor1"], cfg["tf"], lookback + max(ATR_PERIOD, 100), live=is_1m_check)
            rC = self.broker.get_ohlc_rates(cfg["anchor2"], cfg["tf"], lookback + max(ATR_PERIOD, 100), live=is_1m_check)

            if rA is None or rB is None or rC is None: continue
            pA, pB, pC = pd.Series([r['close'] for r in rA]), pd.Series([r['close'] for r in rB]), pd.Series([r['close'] for r in rC])

            # --- Dynamic Hedge Ratios for Triads ---
            hr_AB = MathEngine.calculate_kalman_hedge_ratio(pA, pB) if USE_DYNAMIC_HEDGE_RATIO else 1.0
            hr_AC = MathEngine.calculate_kalman_hedge_ratio(pA, pC) if USE_DYNAMIC_HEDGE_RATIO else 1.0
            hr_BC = MathEngine.calculate_kalman_hedge_ratio(pB, pC) if USE_DYNAMIC_HEDGE_RATIO else 1.0

            z_AB, sp_AB, sd_AB, mn_AB = MathEngine.calculate_zscore(pA, pB, hr_AB, lookback, DYNAMIC_ENGINE)
            z_AC, sp_AC, sd_AC, mn_AC = MathEngine.calculate_zscore(pA, pC, hr_AC, lookback, DYNAMIC_ENGINE)
            z_BC, sp_BC, sd_BC, mn_BC = MathEngine.calculate_zscore(pB, pC, hr_BC, lookback, DYNAMIC_ENGINE)

            # --- Cooldown Check ---
            if status == "cooldown":
                if abs(z_AB) < (Z_ENTRY / 2.0) and abs(z_AC) < (Z_ENTRY / 2.0):
                    logging.info(f"[{name}] Cooldown cleared.")
                    self.state[name] = {"status": "flat", "tickets": []}
                    save_memory()
                continue

            if status in ["short_anomaly", "long_anomaly"] and USE_ANCHORED_MEAN:
                hr_AB = self.state[name].get("anc_hr_AB", hr_AB)
                hr_AC = self.state[name].get("anc_hr_AC", hr_AC)
                hr_BC = self.state[name].get("anc_hr_BC", hr_BC)
                
                sp_AB = pA.iloc[-1] - (hr_AB * pB.iloc[-1])
                sp_AC = pA.iloc[-1] - (hr_AC * pC.iloc[-1])
                sp_BC = pB.iloc[-1] - (hr_BC * pC.iloc[-1])
                
                z_AB = (sp_AB - self.state[name]["anc_mn_AB"]) / self.state[name]["anc_sd_AB"] if self.state[name]["anc_sd_AB"] else 0
                z_AC = (sp_AC - self.state[name]["anc_mn_AC"]) / self.state[name]["anc_sd_AC"] if self.state[name]["anc_sd_AC"] else 0
                z_BC = (sp_BC - self.state[name]["anc_mn_BC"]) / self.state[name]["anc_sd_BC"] if self.state[name]["anc_sd_BC"] else 0

            if eval_entry:
                logging.info(f"[Scanner] {name} ({cfg['tf']}) | Z_AB: {z_AB:.2f} | Z_AC: {z_AC:.2f} | Z_BC: {z_BC:.2f}")

                anomaly_short = (Z_ENTRY <= z_AB <= Z_ENTRY_MAX) and (Z_ENTRY <= z_AC <= Z_ENTRY_MAX) and (-0.5 <= z_BC <= 0.5)
                anomaly_buy = (-Z_ENTRY_MAX <= z_AB <= -Z_ENTRY) and (-Z_ENTRY_MAX <= z_AC <= -Z_ENTRY) and (-0.5 <= z_BC <= 0.5)

                if anomaly_short or anomaly_buy:
                    checks = [self.broker.check_max_spread(s) for s in [cfg["anomaly"], cfg["anchor1"], cfg["anchor2"]]]
                    if not all(c[0] for c in checks): 
                        logging.warning(f"[{name}] Entry Blocked: Spreads exceeded MAX limits.")
                        continue
                    
                    sl_dist_A = STD_MULTIPLIER * max(sd_AB, sd_AC) if SL_MODE == 1 else ATR_MULTIPLIER * MathEngine.calculate_atr(rA[-30:], ATR_PERIOD)
                    
                    # Target the specific dynamic HR for each anchor pair
                    vol_A, vol_B, _ = self.broker.calc_dollar_neutral_volumes(cfg["anomaly"], cfg["anchor1"], cfg["risk_pct"], sl_dist_A, hr_AB)
                    _, vol_C, _ = self.broker.calc_dollar_neutral_volumes(cfg["anomaly"], cfg["anchor2"], cfg["risk_pct"], sl_dist_A, hr_AC)

                    broker_sl = 0.0 if SL_MODE == 2 else sl_dist_A
                    reason = "Triad Entry"

                    if anomaly_short:
                        tA = self.broker.execute_market_order_with_sl(cfg["anomaly"], "short", vol_A, broker_sl, f"TrdShort_{name}")
                        tB = self.broker.execute_market_order_with_sl(cfg["anchor1"], "long", vol_B, broker_sl, f"TrdShort_{name}")
                        tC = self.broker.execute_market_order_with_sl(cfg["anchor2"], "long", vol_C, broker_sl, f"TrdShort_{name}")
                        if tA and tB and tC:
                            self.state[name] = {
                                "status": "short_anomaly", "tickets": [int(tA), int(tB), int(tC)], 
                                "anc_mn_AB": float(mn_AB), "anc_sd_AB": float(sd_AB), "anc_hr_AB": float(hr_AB),
                                "anc_mn_AC": float(mn_AC), "anc_sd_AC": float(sd_AC), "anc_hr_AC": float(hr_AC),
                                "anc_mn_BC": float(mn_BC), "anc_sd_BC": float(sd_BC), "anc_hr_BC": float(hr_BC)
                            }
                            save_memory()
                            log_trade_open(tA, name, cfg["tf"], cfg["anomaly"], "Short", vol_A, z_AB, checks[0][1], reason)
                            log_trade_open(tB, name, cfg["tf"], cfg["anchor1"], "Long", vol_B, z_AB, checks[1][1], reason)
                            log_trade_open(tC, name, cfg["tf"], cfg["anchor2"], "Long", vol_C, z_AC, checks[2][1], reason)
                    elif anomaly_buy:
                        tA = self.broker.execute_market_order_with_sl(cfg["anomaly"], "long", vol_A, broker_sl, f"TrdBuy_{name}")
                        tB = self.broker.execute_market_order_with_sl(cfg["anchor1"], "short", vol_B, broker_sl, f"TrdBuy_{name}")
                        tC = self.broker.execute_market_order_with_sl(cfg["anchor2"], "short", vol_C, broker_sl, f"TrdBuy_{name}")
                        if tA and tB and tC:
                            self.state[name] = {
                                "status": "long_anomaly", "tickets": [int(tA), int(tB), int(tC)], 
                                "anc_mn_AB": float(mn_AB), "anc_sd_AB": float(sd_AB), "anc_hr_AB": float(hr_AB),
                                "anc_mn_AC": float(mn_AC), "anc_sd_AC": float(sd_AC), "anc_hr_AC": float(hr_AC),
                                "anc_mn_BC": float(mn_BC), "anc_sd_BC": float(sd_BC), "anc_hr_BC": float(hr_BC)
                            }
                            save_memory()
                            log_trade_open(tA, name, cfg["tf"], cfg["anomaly"], "Long", vol_A, z_AB, checks[0][1], reason)
                            log_trade_open(tB, name, cfg["tf"], cfg["anchor1"], "Short", vol_B, z_AB, checks[1][1], reason)
                            log_trade_open(tC, name, cfg["tf"], cfg["anchor2"], "Short", vol_C, z_AC, checks[2][1], reason)

            if eval_exit:
                open_positions = mt5.positions_get()
                if open_positions is None and mt5.last_error()[0] != 1: continue 
                open_tickets = [p.ticket for p in open_positions] if open_positions else []
                
                hard_sl_hit = any(t not in open_tickets for t in self.state[name]["tickets"])
                time_sl_hit = False
                cash_sl_hit = False

                live_pnl = 0.0
                max_open_time = 0
                
                if not hard_sl_hit:
                    for t in self.state[name]["tickets"]:
                        pos = mt5.positions_get(ticket=t)
                        if pos: 
                            live_pnl += pos[0].profit
                            if pos[0].time > 0:
                                trade_age_hours = (time.time() - pos[0].time) / 3600.0
                                if trade_age_hours > max_open_time:
                                    max_open_time = trade_age_hours

                    if USE_HARD_CASH_SL and live_pnl <= HARD_CASH_SL_USD:
                        cash_sl_hit = True
                    if USE_TIME_STOP and max_open_time >= MAX_HOLD_HOURS:
                        time_sl_hit = True

                tp_hit = (status == "long_anomaly" and z_AB >= Z_TP and z_AC >= Z_TP) or (status == "short_anomaly" and z_AB <= Z_TP and z_AC <= Z_TP)
                sl_hit = (z_AB >= Z_SL or z_AB <= -Z_SL) or (z_AC >= Z_SL or z_AC <= -Z_SL)

                if tp_hit and USE_MIN_PNL_GATE and live_pnl < MIN_PNL_GATE_USD: tp_hit = False

                if tp_hit or sl_hit or hard_sl_hit or cash_sl_hit or time_sl_hit:
                    if tp_hit: reason = "TP Hit"
                    elif sl_hit: reason = "Z-Score SL Hit"
                    elif cash_sl_hit: reason = "Hard Cash SL Hit"
                    elif time_sl_hit: reason = "Time Stop Hit"
                    else: reason = "Hard Price SL Hit"
                    
                    logging.info(f"[{reason}] Closing Triad {name}. PnL: ${live_pnl:.2f}")
                    
                    net_pnl = 0.0
                    for ticket in self.state[name]["tickets"]:
                        if ticket in open_tickets or tp_hit or sl_hit or cash_sl_hit or time_sl_hit:
                            success, pnl = self.broker.close_position_by_ticket(ticket)
                            if success or hard_sl_hit:
                                if hard_sl_hit and not success: 
                                    deals = mt5.history_deals_get(position=ticket)
                                    pnl = deals[-1].profit if deals else 0.0
                                net_pnl += pnl
                                log_trade_close(ticket, cfg["tf"], z_AB, reason, pnl)
                    
                    update_results(name, cfg["tf"], net_pnl)
                    
                    if sl_hit or hard_sl_hit or cash_sl_hit or time_sl_hit:
                        self.state[name] = {"status": "cooldown", "tickets": []}
                    else:
                        self.state[name] = {"status": "flat", "tickets": []}
                    save_memory()

class ModuleCBasket:
    def __init__(self, broker: MT5Broker):
        self.broker = broker
        if "BASKETS" not in GLOBAL_MEMORY:
            GLOBAL_MEMORY["BASKETS"] = {}
        self.state = GLOBAL_MEMORY["BASKETS"]

    def evaluate(self, tf_triggered, is_1m_check=False):
        for name, cfg in BASKET_CONFIG.items():
            if not cfg["active"]: continue
            if name not in self.state: self.state[name] = {"status": "flat", "tickets": []}
            status = self.state[name]["status"]

            eval_entry = (status == "flat" and not is_1m_check and cfg["tf"] == tf_triggered)
            eval_exit = (status in ["short_anomaly", "long_anomaly"] and is_1m_check) if LIVE_1M_EXITS else (status in ["short_anomaly", "long_anomaly"] and not is_1m_check and cfg["tf"] == tf_triggered)
            if not eval_entry and not eval_exit and status != "cooldown": continue

            lookback = TF_LOOKBACK.get(cfg["tf"], 30)

            use_live = is_1m_check 
            rA = self.broker.get_ohlc_rates(cfg["anomaly"], cfg["tf"], lookback + max(ATR_PERIOD, 100), live=use_live)
            rB = self.broker.get_ohlc_rates(cfg["anchors"][0], cfg["tf"], lookback + max(ATR_PERIOD, 100), live=use_live)
            rC = self.broker.get_ohlc_rates(cfg["anchors"][1], cfg["tf"], lookback + max(ATR_PERIOD, 100), live=use_live)
            rD = self.broker.get_ohlc_rates(cfg["anchors"][2], cfg["tf"], lookback + max(ATR_PERIOD, 100), live=use_live)

            if rA is None or rB is None or rC is None or rD is None: continue
            
            pA, pB, pC, pD = pd.Series([r['close'] for r in rA]), pd.Series([r['close'] for r in rB]), pd.Series([r['close'] for r in rC]), pd.Series([r['close'] for r in rD])

            # Use 1.0 logic for Basket anchors to avoid massive complex vector calculations live
            z_AB, sp_AB, sd_AB, mn_AB = MathEngine.calculate_zscore(pA, pB, 1.0, lookback, DYNAMIC_ENGINE)
            z_AC, sp_AC, sd_AC, mn_AC = MathEngine.calculate_zscore(pA, pC, 1.0, lookback, DYNAMIC_ENGINE)
            z_AD, sp_AD, sd_AD, mn_AD = MathEngine.calculate_zscore(pA, pD, 1.0, lookback, DYNAMIC_ENGINE)
            z_BC, sp_BC, sd_BC, mn_BC = MathEngine.calculate_zscore(pB, pC, 1.0, lookback, DYNAMIC_ENGINE)
            z_BD, sp_BD, sd_BD, mn_BD = MathEngine.calculate_zscore(pB, pD, 1.0, lookback, DYNAMIC_ENGINE)
            z_CD, sp_CD, sd_CD, mn_CD = MathEngine.calculate_zscore(pC, pD, 1.0, lookback, DYNAMIC_ENGINE)

            anomaly_z_scores = [z_AB, z_AC, z_AD]
            anchor_z_scores = [z_BC, z_BD, z_CD]

            # --- Cooldown Check ---
            if status == "cooldown":
                if all(abs(z) < (Z_ENTRY / 2.0) for z in anomaly_z_scores):
                    logging.info(f"[{name}] Cooldown cleared.")
                    self.state[name] = {"status": "flat", "tickets": []}
                    save_memory()
                continue

            if status in ["short_anomaly", "long_anomaly"] and USE_ANCHORED_MEAN:
                z_AB = (sp_AB - self.state[name]["anc_mn_AB"]) / self.state[name]["anc_sd_AB"] if self.state[name]["anc_sd_AB"] else 0
                z_AC = (sp_AC - self.state[name]["anc_mn_AC"]) / self.state[name]["anc_sd_AC"] if self.state[name]["anc_sd_AC"] else 0
                z_AD = (sp_AD - self.state[name]["anc_mn_AD"]) / self.state[name]["anc_sd_AD"] if self.state[name]["anc_sd_AD"] else 0
                z_BC = (sp_BC - self.state[name]["anc_mn_BC"]) / self.state[name]["anc_sd_BC"] if self.state[name]["anc_sd_BC"] else 0
                z_BD = (sp_BD - self.state[name]["anc_mn_BD"]) / self.state[name]["anc_sd_BD"] if self.state[name]["anc_sd_BD"] else 0
                z_CD = (sp_CD - self.state[name]["anc_mn_CD"]) / self.state[name]["anc_sd_CD"] if self.state[name]["anc_sd_CD"] else 0
                anomaly_z_scores = [z_AB, z_AC, z_AD]

            if eval_entry:
                logging.info(f"[Scanner] {name} ({cfg['tf']}) | Z_AB: {z_AB:.2f} | Z_AC: {z_AC:.2f} | Z_AD: {z_AD:.2f}")

                anomaly_short = all(Z_ENTRY <= z <= Z_ENTRY_MAX for z in anomaly_z_scores) and all(-0.5 <= z <= 0.5 for z in anchor_z_scores)
                anomaly_buy = all(-Z_ENTRY_MAX <= z <= -Z_ENTRY for z in anomaly_z_scores) and all(-0.5 <= z <= 0.5 for z in anchor_z_scores)

                if anomaly_short or anomaly_buy:
                    checks = [self.broker.check_max_spread(s) for s in [cfg["anomaly"]] + cfg["anchors"]]
                    if not all(c[0] for c in checks): 
                        logging.warning(f"[{name}] Entry Blocked: Spreads exceeded MAX limits.")
                        continue
                    
                    sl_dist_A = STD_MULTIPLIER * max([sd_AB, sd_AC, sd_AD]) if SL_MODE == 1 else ATR_MULTIPLIER * MathEngine.calculate_atr(rA[-30:], ATR_PERIOD)
                    vol_A, anchor_vols = self.broker.calc_basket_volumes(cfg["anomaly"], cfg["anchors"], cfg["risk_pct"], sl_dist_A)
                    broker_sl = 0.0 if SL_MODE == 2 else sl_dist_A

                    st_dict = {"status": "short_anomaly" if anomaly_short else "long_anomaly", "tickets": []}

                    if anomaly_short:
                        tA = self.broker.execute_market_order_with_sl(cfg["anomaly"], "short", vol_A, broker_sl, f"BskShort_{name}")
                        t_anchors = [self.broker.execute_market_order_with_sl(cfg["anchors"][i], "long", anchor_vols[i], broker_sl, f"BskShort_{name}") for i in range(3)]
                        if tA and all(t_anchors):
                            st_dict["tickets"] = [int(tA)] + [int(t) for t in t_anchors]
                            st_dict.update({
                               "anc_mn_AB": float(mn_AB), "anc_sd_AB": float(sd_AB), "anc_mn_AC": float(mn_AC), "anc_sd_AC": float(sd_AC), "anc_mn_AD": float(mn_AD), "anc_sd_AD": float(sd_AD),
                               "anc_mn_BC": float(mn_BC), "anc_sd_BC": float(sd_BC), "anc_mn_BD": float(mn_BD), "anc_sd_BD": float(sd_BD), "anc_mn_CD": float(mn_CD), "anc_sd_CD": float(sd_CD)
                            })
                            self.state[name] = st_dict
                            save_memory()
                            log_trade_open(tA, name, cfg["tf"], cfg["anomaly"], "Short", vol_A, z_AB, checks[0][1], "Basket Entry")
                            for i, t in enumerate(t_anchors): log_trade_open(t, name, cfg["tf"], cfg["anchors"][i], "Long", anchor_vols[i], anomaly_z_scores[i], checks[i+1][1], "Basket Entry")
                                
                    elif anomaly_buy:
                        tA = self.broker.execute_market_order_with_sl(cfg["anomaly"], "long", vol_A, broker_sl, f"BskBuy_{name}")
                        t_anchors = [self.broker.execute_market_order_with_sl(cfg["anchors"][i], "short", anchor_vols[i], broker_sl, f"BskBuy_{name}") for i in range(3)]
                        if tA and all(t_anchors):
                            st_dict["tickets"] = [int(tA)] + [int(t) for t in t_anchors]
                            st_dict.update({
                               "anc_mn_AB": float(mn_AB), "anc_sd_AB": float(sd_AB), "anc_mn_AC": float(mn_AC), "anc_sd_AC": float(sd_AC), "anc_mn_AD": float(mn_AD), "anc_sd_AD": float(sd_AD),
                               "anc_mn_BC": float(mn_BC), "anc_sd_BC": float(sd_BC), "anc_mn_BD": float(mn_BD), "anc_sd_BD": float(sd_BD), "anc_mn_CD": float(mn_CD), "anc_sd_CD": float(sd_CD)
                            })
                            self.state[name] = st_dict
                            save_memory()
                            log_trade_open(tA, name, cfg["tf"], cfg["anomaly"], "Long", vol_A, z_AB, checks[0][1], "Basket Entry")
                            for i, t in enumerate(t_anchors): log_trade_open(t, name, cfg["tf"], cfg["anchors"][i], "Short", anchor_vols[i], anomaly_z_scores[i], checks[i+1][1], "Basket Entry")

            if eval_exit:
                open_positions = mt5.positions_get()
                if open_positions is None and mt5.last_error()[0] != 1: continue 
                open_tickets = [p.ticket for p in open_positions] if open_positions else []
                
                hard_sl_hit = any(t not in open_tickets for t in self.state[name]["tickets"])
                time_sl_hit = False
                cash_sl_hit = False

                live_pnl = 0.0
                max_open_time = 0
                
                if not hard_sl_hit:
                    for t in self.state[name]["tickets"]:
                        pos = mt5.positions_get(ticket=t)
                        if pos: 
                            live_pnl += pos[0].profit
                            if pos[0].time > 0:
                                trade_age_hours = (time.time() - pos[0].time) / 3600.0
                                if trade_age_hours > max_open_time:
                                    max_open_time = trade_age_hours

                    if USE_HARD_CASH_SL and live_pnl <= HARD_CASH_SL_USD:
                        cash_sl_hit = True
                    if USE_TIME_STOP and max_open_time >= MAX_HOLD_HOURS:
                        time_sl_hit = True

                tp_hit = (status == "long_anomaly" and all(z >= Z_TP for z in anomaly_z_scores)) or (status == "short_anomaly" and all(z <= Z_TP for z in anomaly_z_scores))
                sl_hit = any(z >= Z_SL or z <= -Z_SL for z in anomaly_z_scores)

                if tp_hit and USE_MIN_PNL_GATE and live_pnl < MIN_PNL_GATE_USD: tp_hit = False

                if tp_hit or sl_hit or hard_sl_hit or cash_sl_hit or time_sl_hit:
                    if tp_hit: reason = "TP Hit"
                    elif sl_hit: reason = "Z-Score SL Hit"
                    elif cash_sl_hit: reason = "Hard Cash SL Hit"
                    elif time_sl_hit: reason = "Time Stop Hit"
                    else: reason = "Hard Price SL Hit"
                    
                    logging.info(f"[{reason}] Closing Basket {name}. PnL: ${live_pnl:.2f}")
                    
                    net_pnl = 0.0
                    for ticket in self.state[name]["tickets"]:
                        if ticket in open_tickets or tp_hit or sl_hit or cash_sl_hit or time_sl_hit:
                            success, pnl = self.broker.close_position_by_ticket(ticket)
                            if success or hard_sl_hit:
                                if hard_sl_hit and not success: 
                                    deals = mt5.history_deals_get(position=ticket)
                                    pnl = deals[-1].profit if deals else 0.0
                                net_pnl += pnl
                                log_trade_close(ticket, cfg["tf"], z_AB, reason, pnl)
                                
                    update_results(name, cfg["tf"], net_pnl)
                    
                    if sl_hit or hard_sl_hit or cash_sl_hit or time_sl_hit:
                        self.state[name] = {"status": "cooldown", "tickets": []}
                    else:
                        self.state[name] = {"status": "flat", "tickets": []}
                    save_memory()

# =============================================================================
# 5. MAIN ORCHESTRATOR LOOP
# =============================================================================
class Orchestrator:
    def __init__(self):
        load_memory()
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
        logging.info(f"Starting StatArb Orchestrator... [{mode_text}] | Engine: {DYNAMIC_ENGINE}")
        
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