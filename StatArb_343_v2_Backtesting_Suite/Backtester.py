import os
import glob
import pandas as pd
import numpy as np
import logging
from datetime import datetime

# Import your existing strategy modules from your script
# Ensure your main script is named StatArb343.py
import StatArb343
from StatArb343 import ModuleAPairs, ModuleBTriads, ModuleCBasket
from StatArb343 import PAIRS_CONFIG, TRIADS_CONFIG, BASKET_CONFIG

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')

# =============================================================================
# 1. SMART CSV & EXCEL DATA FEED MANAGER
# =============================================================================
class CSVDataFeed:
    def __init__(self, base_path):
        self.base_path = base_path
        self.data = {}
        # 1m is removed. Mapped strictly to your requested timeframes.
        self.tf_folder_map = {
            "5m": ["5min", "5m"],
            "15m": ["15min", "15m"],
            "1h": ["1h"],
            "4h": ["4h"],
            "1d": ["1d"]
        }

    def load_symbol(self, symbol, tf):
        if tf not in self.data:
            self.data[tf] = {}
        
        if symbol in self.data[tf]:
            return True # Already loaded
            
        possible_folders = self.tf_folder_map.get(tf, [tf])
        file_loaded = False
        
        for folder in possible_folders:
            folder_path = os.path.join(self.base_path, folder)
            if not os.path.exists(folder_path):
                continue
            
            search_csv = glob.glob(os.path.join(folder_path, f"{symbol}_*.csv"))
            search_xlsx = glob.glob(os.path.join(folder_path, f"{symbol}_*.xlsx"))
            
            if not search_csv and not search_xlsx:
                search_csv = glob.glob(os.path.join(folder_path, f"{symbol}.csv"))
                search_xlsx = glob.glob(os.path.join(folder_path, f"{symbol}.xlsx"))

            files = search_csv + search_xlsx
            
            if files:
                file_path = files[0] 
                
                try:
                    if file_path.endswith('.csv'):
                        df = pd.read_csv(file_path, sep=None, engine='python')
                    else:
                        df = pd.read_excel(file_path)

                    df.columns = [str(c).strip().lower() for c in df.columns]

                    if '<date>' in df.columns and '<time>' in df.columns:
                        df['time'] = df['<date>'].astype(str) + ' ' + df['<time>'].astype(str)
                        df.rename(columns={'<open>': 'open', '<high>': 'high', '<low>': 'low', '<close>': 'close'}, inplace=True)
                    elif 'date' in df.columns and 'time' in df.columns:
                        df['time'] = df['date'].astype(str) + ' ' + df['time'].astype(str)
                    elif 'datetime' in df.columns:
                        df.rename(columns={'datetime': 'time'}, inplace=True)

                    if 'time' in df.columns:
                        df['time'] = pd.to_datetime(df['time'], errors='coerce')
                        df.dropna(subset=['time'], inplace=True) 
                        df.set_index('time', inplace=True)

                    df.sort_index(inplace=True)
                    
                    # Remove duplicate indices if MT5 exported overlapping ticks
                    df = df[~df.index.duplicated(keep='last')]
                    
                    self.data[tf][symbol] = df
                    logging.info(f"Loaded {symbol} [{tf}] from {os.path.basename(file_path)} - {len(df)} rows.")
                    file_loaded = True
                    break
                    
                except Exception as e:
                    logging.error(f"Error parsing file {file_path}: {e}")
        
        if not file_loaded:
            logging.error(f"CRITICAL: Could not find data for {symbol} on timeframe {tf} in {self.base_path}")
            
        return file_loaded

    def get_historical_rates(self, symbol, tf, current_time, window):
        if tf not in self.data or symbol not in self.data[tf]:
            if not self.load_symbol(symbol, tf):
                return None
                
        df = self.data[tf][symbol]
        past_data = df.loc[:current_time]
        
        if len(past_data) < window:
            return None
            
        sliced_df = past_data.iloc[-window:].copy()
        sliced_df.reset_index(inplace=True)
        return sliced_df.to_dict('records')

# =============================================================================
# 2. MOCK BROKER (REPLACES MT5Broker)
# =============================================================================
class CSVBroker:
    def __init__(self, data_feed: CSVDataFeed, starting_balance=10000.0):
        self.feed = data_feed
        self.balance = starting_balance
        self.equity = starting_balance
        self.open_positions = {}  
        self.trade_history = []
        self.ticket_counter = 1000
        self.current_time = None 
        self.active_tf = None # Track which timeframe is currently simulating

    def connect(self):
        return True

    def get_ohlc_rates(self, symbol, tf_str, window=35, live=False):
        return self.feed.get_historical_rates(symbol, tf_str, self.current_time, window)

    def check_max_spread(self, symbol):
        return True, 1.0 

    def calc_dollar_neutral_volumes(self, leg1, leg2, risk_pct, sl_price_distance, hedge_ratio):
        vol_1 = 0.1 
        vol_2 = vol_1 * hedge_ratio
        return round(vol_1, 2), round(vol_2, 2), sl_price_distance

    def calc_basket_volumes(self, anomaly, anchors, risk_pct, sl_price_distance):
        vol_A = 0.1
        anchor_vols = [round((vol_A / len(anchors)), 2) for _ in anchors]
        return vol_A, anchor_vols

    def execute_market_order_with_sl(self, symbol, side, volume, sl_distance, comment=""):
        rates = self.feed.get_historical_rates(symbol, self.active_tf, self.current_time, 1)
        if not rates: return None
        
        price = rates[-1]['close'] 
        sl_price = price - sl_distance if side == "long" else price + sl_distance
        
        ticket = self.ticket_counter
        self.ticket_counter += 1
        
        self.open_positions[ticket] = {
            "ticket": ticket, "symbol": symbol, "timeframe": self.active_tf, "type": side, "volume": volume, 
            "open_price": price, "open_time": self.current_time, "sl": sl_price,
            "profit": 0.0 
        }
        return ticket

    def close_position_by_ticket(self, ticket):
        if ticket not in self.open_positions: return False, 0.0
        
        pos = self.open_positions[ticket]
        rates = self.feed.get_historical_rates(pos["symbol"], self.active_tf, self.current_time, 1)
        if not rates: return False, 0.0
        
        close_price = rates[-1]['close']
        
        price_diff = close_price - pos["open_price"] if pos["type"] == "long" else pos["open_price"] - close_price
        pnl = price_diff * pos["volume"] * 100000 
        
        self.balance += pnl
        
        self.trade_history.append({
            "Ticket": ticket, 
            "Symbol": pos["symbol"], 
            "Timeframe": pos["timeframe"],
            "Type": pos["type"].upper(),
            "Volume": pos["volume"],
            "Open_Time": pos["open_time"],
            "Open_Price": pos["open_price"],
            "Close_Time": self.current_time,
            "Close_Price": close_price,
            "PnL": round(pnl, 2)
        })
        
        del self.open_positions[ticket]
        return True, pnl

    def modify_trailing_sl(self, ticket, current_price, atr_distance, info):
        return True

    def mock_positions_get(self, ticket=None):
        if ticket:
            return [self._convert_to_mock_pos(self.open_positions[ticket])] if ticket in self.open_positions else ()
        return [self._convert_to_mock_pos(p) for p in self.open_positions.values()]

    def _convert_to_mock_pos(self, pos_dict):
        class MockPos:
            def __init__(self, d):
                self.ticket = d["ticket"]
                self.symbol = d["symbol"]
                self.type = 0 if d["type"] == "long" else 1 
                self.volume = d["volume"]
                self.price_open = d["open_price"]
                self.sl = d["sl"]
                self.time = d["open_time"].timestamp()
                self.profit = 0.0 
        return MockPos(pos_dict)

# =============================================================================
# 3. BACKTEST ORCHESTRATOR (SEPARATE TIMEFRAME EXECUTION)
# =============================================================================
class BacktesterOrchestrator:
    def __init__(self, data_path):
        self.feed = CSVDataFeed(data_path)
        self.broker = CSVBroker(self.feed)
        
        # Override Strategy settings for the backtest
        StatArb343.mt5.positions_get = self.broker.mock_positions_get
        StatArb343.mt5.last_error = lambda: (1, "Success")
        StatArb343.LIVE_1M_EXITS = False 

        # DYNAMIC FIX: Disable your script's live logging so it doesn't crash from open Excel files
        # and doesn't pollute your actual trading logs with simulated trades.
        StatArb343.log_trade_open = lambda *args, **kwargs: None
        StatArb343.log_trade_close = lambda *args, **kwargs: None
        StatArb343.update_results = lambda *args, **kwargs: None
        StatArb343.save_memory = lambda *args, **kwargs: None

    def run(self):
        timeframes = ["5m", "15m", "1h", "4h", "1d"]
        
        for tf in timeframes:
            logging.info(f"\n{'='*50}\nPREPARING BACKTEST FOR: {tf.upper()}\n{'='*50}")
            self._run_single_timeframe(tf)
            
        # At the very end, save all backtest trades to a dedicated safe CSV file
        if self.broker.trade_history:
            df_results = pd.DataFrame(self.broker.trade_history)
            df_results.to_csv("backtest_trade_history.csv", index=False)
            logging.info(f"\n{'='*50}\nSUCCESS: All backtest trades saved safely to 'backtest_trade_history.csv'\n{'='*50}")

    def _run_single_timeframe(self, tf):
        symbols_needed = set()
        
        # Gather required symbols for this specific timeframe
        for name, cfg in PAIRS_CONFIG.items():
            if cfg["active"] and cfg["tf"] == tf:
                symbols_needed.update([cfg["leg1"], cfg["leg2"]])
                
        for name, cfg in TRIADS_CONFIG.items():
            if cfg["active"] and cfg["tf"] == tf:
                symbols_needed.update([cfg["anomaly"], cfg["anchor1"], cfg["anchor2"]])
                
        for name, cfg in BASKET_CONFIG.items():
            if cfg["active"] and cfg["tf"] == tf:
                symbols_needed.update([cfg["anomaly"]] + cfg["anchors"])

        if not symbols_needed:
            logging.info(f"No active strategy configurations found for {tf}. Skipping.")
            return

        master_timeline = None
        
        for sym in symbols_needed:
            if self.feed.load_symbol(sym, tf):
                sym_index = self.feed.data[tf][sym].index
                if master_timeline is None:
                    master_timeline = sym_index
                else:
                    master_timeline = master_timeline.intersection(sym_index)
            else:
                logging.error(f"Aborting {tf} simulation. Missing required data for {sym}.")
                return

        if master_timeline is None or len(master_timeline) == 0:
            logging.warning(f"Could not build a valid overlapping timeline for {tf}. Skipping.")
            return
            
        master_timeline = master_timeline.sort_values()
        
        logging.info(f"[{tf}] Timeline built successfully.")
        logging.info(f"[{tf}] Date Range: {master_timeline[0]} to {master_timeline[-1]}")
        logging.info(f"[{tf}] Total Candles: {len(master_timeline)}")

        # --- ISOLATE THE ENVIRONMENT FOR THIS TIMEFRAME ---
        self.broker.active_tf = tf
        self.broker.balance = 10000.0
        self.broker.open_positions.clear()
        
        # Wipe the strategy's global memory so previous timeframe states don't leak over
        StatArb343.GLOBAL_MEMORY.clear() 
        StatArb343.GLOBAL_MEMORY["PAIRS"] = {}
        StatArb343.GLOBAL_MEMORY["TRIADS"] = {}
        StatArb343.GLOBAL_MEMORY["BASKETS"] = {}
        
        pairs_engine = ModuleAPairs(self.broker)
        triads_engine = ModuleBTriads(self.broker)
        basket_engine = ModuleCBasket(self.broker) 

        # --- EXECUTE THE SIMULATION LOOP ---
        for i, current_time in enumerate(master_timeline):
            self.broker.current_time = current_time
            
            if i > 0 and i % 5000 == 0:
                logging.info(f"[{tf}] Processing... Date: {current_time} | Current Balance: ${self.broker.balance:.2f}")

            # Evaluate strategy logic on native candle close
            pairs_engine.evaluate(tf, is_1m_check=False)
            triads_engine.evaluate(tf, is_1m_check=False)
            basket_engine.evaluate(tf, is_1m_check=False)

        # Close any lingering open positions at the end of the simulation
        open_tickets = list(self.broker.open_positions.keys())
        for t in open_tickets:
            self.broker.close_position_by_ticket(t)

        logging.info(f"[{tf}] --- SIMULATION COMPLETE ---")
        logging.info(f"[{tf}] Final Balance: ${self.broker.balance:.2f}")

if __name__ == "__main__":
    # Your specific directory path
    DATA_PATH = r"C:\Users\poori\OneDrive\Desktop\data\MT5\MT5_Data"
    
    backtester = BacktesterOrchestrator(DATA_PATH)
    backtester.run()