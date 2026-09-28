#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
stat_arb_bot.py — Statistical Arbitrage Execution Bot
Dual-Engine Strategy: 2-Asset Pairs + 3-Asset Triad Anomaly Isolation
"""

import os
import sys
import time
import json
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, List, Tuple
from dataclasses import dataclass
from collections import deque

import numpy as np
import pandas as pd
from scipy import stats

import MetaTrader5 as mt5
from mt5_bootstrap import mt5_bootstrap

# ============================================================================
# CONTROL PARAMETERS — EDIT HERE
# ============================================================================

# --- Broker Configuration ---
MT5_PATH = r"C:\MT5_D\terminal64.exe"
MT5_LOGIN = "100301460"
MT5_PASSWORD = os.getenv("MT5_PASSWORD", "")
MT5_SERVER = "MetaQuotes-Demo"

MAGIC_NUMBER = 202501
MAX_SPREAD_PIPS = 3.0
DEVIATION_POINTS = 20

# --- 2-Asset Pairs Strategy (15M/1H) ---
PAIRS_15M_ENABLED = {
    "NZDCAD_NZDCHF": True,
    "AUDCHF_AUDNZD": True,
    "USDSEK_USDZAR": True,
}

PAIRS_1H_ENABLED = {
    "CADJPY_NZDJPY": True,
    "USDDKK_USDNOK": True,
    "CADCHF_NZDCHF": True,
}

# Pair configurations: {pair_name: (symbol_a, symbol_b, hedge_ratio)}
PAIRS_CONFIG = {
    # 15M pairs
    "NZDCAD_NZDCHF": ("NZDCAD", "NZDCHF", 1.0),
    "AUDCHF_AUDNZD": ("AUDCHF", "AUDNZD", 1.0),
    "USDSEK_USDZAR": ("USDSEK", "USDZAR", 1.0),
    # 1H pairs
    "CADJPY_NZDJPY": ("CADJPY", "NZDJPY", 1.0),
    "USDDKK_USDNOK": ("USDDKK", "USDNOK", 1.0),
    "CADCHF_NZDCHF": ("CADCHF", "NZDCHF", 1.0),
}

# Pair-specific parameters
PAIRS_PARAMS = {
    "NZDCAD_NZDCHF": {
        "z_entry": 2.0,
        "z_exit": 0.0,
        "z_stop": 3.5,
        "window": 30,
        "risk_pct": 2.0,  # 2% risk for this pair
    },
    "AUDCHF_AUDNZD": {
        "z_entry": 2.0,
        "z_exit": 0.0,
        "z_stop": 3.5,
        "window": 30,
        "risk_pct": 1.0,
    },
    "USDSEK_USDZAR": {
        "z_entry": 2.0,
        "z_exit": 0.0,
        "z_stop": 3.5,
        "window": 30,
        "risk_pct": 1.0,
    },
    "CADJPY_NZDJPY": {
        "z_entry": 2.0,
        "z_exit": 0.0,
        "z_stop": 3.5,
        "window": 30,
        "risk_pct": 1.0,
    },
    "USDDKK_USDNOK": {
        "z_entry": 2.0,
        "z_exit": 0.0,
        "z_stop": 3.5,
        "window": 30,
        "risk_pct": 1.0,
    },
    "CADCHF_NZDCHF": {
        "z_entry": 2.0,
        "z_exit": 0.0,
        "z_stop": 3.5,
        "window": 30,
        "risk_pct": 1.0,
    },
}

# --- 3-Asset Triad Strategy (1D) ---
TRIAD_ENABLED = True

TRIAD_CONFIG = {
    "anomaly_asset": "CADJPY",
    "anchor_1": "EURJPY",
    "anchor_2": "AUDJPY",
    "hedge_ratio_ab": 1.0,  # CADJPY vs EURJPY
    "hedge_ratio_ac": 1.0,  # CADJPY vs AUDJPY
}

TRIAD_PARAMS = {
    "z_entry": 2.0,
    "z_exit": 0.0,
    "z_stop": 3.5,
    "z_anchor_range": 0.5,  # B-C must be within [-0.5, 0.5]
    "window": 30,
    "risk_pct": 1.0,
}

# --- Logging ---
LOG_FILE = "stat_arb_bot.log"
LOG_LEVEL = logging.INFO

# ============================================================================
# LOGGING SETUP
# ============================================================================

logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# ============================================================================
# DATA STRUCTURES
# ============================================================================

@dataclass
class SpreadMetrics:
    """Rolling spread statistics"""
    current_spread: float
    z_score: float
    mean: float
    std: float
    timestamp: datetime

@dataclass
class Position:
    """Open position tracking"""
    ticket: int
    symbol: str
    side: str  # "long" or "short"
    volume: float
    open_price: float
    sl: float
    tp: float
    open_time: datetime

# ============================================================================
# MT5 UTILITIES
# ============================================================================

class MT5Manager:
    """Handles all MT5 operations"""
    
    def __init__(self):
        self.initialized = False
        
    def initialize(self) -> bool:
        """Initialize MT5 connection"""
        try:
            mt5_bootstrap(
                symbol="EURUSD",  # dummy for bootstrap
                force_path=MT5_PATH,
                allow_fallback_attach=True
            )
            self.initialized = True
            logger.info("MT5 initialized successfully")
            return True
        except Exception as e:
            logger.error(f"MT5 initialization failed: {e}")
            return False
    
    def shutdown(self):
        """Shutdown MT5 connection"""
        if self.initialized:
            mt5.shutdown()
            logger.info("MT5 shutdown")
    
    def get_symbol_info(self, symbol: str):
        """Get symbol information"""
        info = mt5.symbol_info(symbol)
        if info is None:
            logger.warning(f"Symbol {symbol} not found, attempting to enable...")
            if mt5.symbol_select(symbol, True):
                info = mt5.symbol_info(symbol)
        return info
    
    def get_tick(self, symbol: str):
        """Get current tick"""
        return mt5.symbol_info_tick(symbol)
    
    def check_spread(self, symbol: str, max_pips: float) -> bool:
        """Check if spread is acceptable"""
        info = self.get_symbol_info(symbol)
        tick = self.get_tick(symbol)
        
        if info is None or tick is None:
            logger.error(f"Cannot check spread for {symbol}")
            return False
        
        spread_pips = (tick.ask - tick.bid) / info.point / 10
        
        if spread_pips > max_pips:
            logger.warning(f"{symbol} spread too wide: {spread_pips:.2f} pips > {max_pips}")
            return False
        
        return True
    
    def get_bars(self, symbol: str, timeframe: int, count: int) -> Optional[pd.DataFrame]:
        """Get historical bars"""
        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, count)
        
        if rates is None or len(rates) == 0:
            logger.error(f"Failed to get bars for {symbol}")
            return None
        
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        return df
    
    def calculate_lot_size(self, symbol: str, side: str, entry_price: float, 
                          sl_price: float, risk_pct: float) -> float:
        """Calculate position size based on risk percentage"""
        try:
            acc = mt5.account_info()
            info = self.get_symbol_info(symbol)
            
            if acc is None or info is None:
                logger.error(f"Cannot calculate lot size for {symbol}")
                return info.volume_min if info else 0.01
            
            balance = float(acc.balance)
            risk_money = balance * (risk_pct / 100.0)
            
            order_type = mt5.ORDER_TYPE_BUY if side == "long" else mt5.ORDER_TYPE_SELL
            
            # Calculate P&L for 1 lot
            profit_1lot = mt5.order_calc_profit(
                order_type, symbol, 1.0, entry_price, sl_price
            )
            
            if profit_1lot is None:
                logger.error(f"Cannot calculate profit for {symbol}")
                return info.volume_min
            
            loss_1lot = abs(float(profit_1lot))
            
            if loss_1lot <= 0:
                return info.volume_min
            
            # Calculate required volume
            raw_volume = risk_money / loss_1lot
            
            # Normalize volume
            volume = self._normalize_volume(symbol, raw_volume)
            
            logger.info(f"{symbol}: Risk={risk_pct}%, Money=${risk_money:.2f}, Volume={volume:.2f}")
            
            return volume
            
        except Exception as e:
            logger.error(f"Error calculating lot size: {e}")
            info = self.get_symbol_info(symbol)
            return info.volume_min if info else 0.01
    
    def _normalize_volume(self, symbol: str, volume: float) -> float:
        """Normalize volume to broker requirements"""
        info = self.get_symbol_info(symbol)
        if info is None:
            return max(0.01, volume)
        
        vol_min = float(info.volume_min)
        vol_max = float(info.volume_max)
        vol_step = float(info.volume_step)
        
        if volume < vol_min:
            return vol_min
        
        if volume > vol_max:
            return vol_max
        
        # Round to step
        steps = int((volume - vol_min) / vol_step)
        normalized = vol_min + steps * vol_step
        
        return round(normalized, 2)
    
    def open_position(self, symbol: str, side: str, volume: float, 
                     sl: float = 0.0, tp: float = 0.0, 
                     comment: str = "") -> Optional[int]:
        """Open a market position"""
        try:
            info = self.get_symbol_info(symbol)
            tick = self.get_tick(symbol)
            
            if info is None or tick is None:
                logger.error(f"Cannot open position for {symbol}")
                return None
            
            price = tick.ask if side == "long" else tick.bid
            order_type = mt5.ORDER_TYPE_BUY if side == "long" else mt5.ORDER_TYPE_SELL
            
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": float(volume),
                "type": order_type,
                "price": price,
                "sl": round(float(sl), info.digits) if sl else 0.0,
                "tp": round(float(tp), info.digits) if tp else 0.0,
                "deviation": DEVIATION_POINTS,
                "magic": MAGIC_NUMBER,
                "comment": comment,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            result = mt5.order_send(request)
            
            if result is None:
                logger.error(f"order_send returned None: {mt5.last_error()}")
                return None
            
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"Order failed: {result.retcode} - {result.comment}")
                return None
            
            logger.info(f"Opened {side} {volume} {symbol} @ {price}, ticket={result.order}")
            return result.order
            
        except Exception as e:
            logger.error(f"Error opening position: {e}")
            return None
    
    def close_position(self, ticket: int, symbol: str, side: str, volume: float) -> bool:
        """Close a position"""
        try:
            tick = self.get_tick(symbol)
            if tick is None:
                logger.error(f"Cannot get tick to close {ticket}")
                return False
            
            price = tick.bid if side == "long" else tick.ask
            order_type = mt5.ORDER_TYPE_SELL if side == "long" else mt5.ORDER_TYPE_BUY
            
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": float(volume),
                "type": order_type,
                "position": ticket,
                "price": price,
                "deviation": DEVIATION_POINTS,
                "magic": MAGIC_NUMBER,
                "comment": f"close_{ticket}",
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            result = mt5.order_send(request)
            
            if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"Failed to close {ticket}: {result.comment if result else mt5.last_error()}")
                return False
            
            logger.info(f"Closed position {ticket}")
            return True
            
        except Exception as e:
            logger.error(f"Error closing position: {e}")
            return False
    
    def get_positions(self, symbol: Optional[str] = None) -> List[Position]:
        """Get open positions"""
        try:
            if symbol:
                positions = mt5.positions_get(symbol=symbol)
            else:
                positions = mt5.positions_get()
            
            if positions is None:
                return []
            
            result = []
            for pos in positions:
                if pos.magic != MAGIC_NUMBER:
                    continue
                
                side = "long" if pos.type == mt5.POSITION_TYPE_BUY else "short"
                
                result.append(Position(
                    ticket=pos.ticket,
                    symbol=pos.symbol,
                    side=side,
                    volume=float(pos.volume),
                    open_price=float(pos.price_open),
                    sl=float(pos.sl),
                    tp=float(pos.tp),
                    open_time=datetime.fromtimestamp(pos.time, tz=timezone.utc)
                ))
            
            return result
            
        except Exception as e:
            logger.error(f"Error getting positions: {e}")
            return []

# ============================================================================
# SPREAD CALCULATOR
# ============================================================================

class SpreadCalculator:
    """Calculate rolling spread metrics"""
    
    def __init__(self, window: int = 30):
        self.window = window
        self.spread_history = deque(maxlen=window)
    
    def calculate_spread(self, price_a: float, price_b: float, hedge_ratio: float) -> float:
        """Calculate spread: A - (hedge_ratio * B)"""
        return price_a - (hedge_ratio * price_b)
    
    def update(self, spread: float) -> SpreadMetrics:
        """Update rolling window and calculate Z-score"""
        self.spread_history.append(spread)
        
        if len(self.spread_history) < 2:
            return SpreadMetrics(
                current_spread=spread,
                z_score=0.0,
                mean=spread,
                std=0.0,
                timestamp=datetime.now(timezone.utc)
            )
        
        arr = np.array(self.spread_history)
        mean = np.mean(arr)
        std = np.std(arr, ddof=1)
        
        z_score = (spread - mean) / std if std > 0 else 0.0
        
        return SpreadMetrics(
            current_spread=spread,
            z_score=z_score,
            mean=mean,
            std=std,
            timestamp=datetime.now(timezone.utc)
        )
    
    def reset(self):
        """Reset history"""
        self.spread_history.clear()

# ============================================================================
# 2-ASSET PAIRS STRATEGY
# ============================================================================

class PairsStrategy:
    """2-Asset Pairs Trading Strategy"""
    
    def __init__(self, pair_name: str, symbol_a: str, symbol_b: str, 
                 hedge_ratio: float, params: dict, mt5_mgr: MT5Manager):
        self.pair_name = pair_name
        self.symbol_a = symbol_a
        self.symbol_b = symbol_b
        self.hedge_ratio = hedge_ratio
        self.params = params
        self.mt5 = mt5_mgr
        
        self.calculator = SpreadCalculator(window=params["window"])
        self.position_open = False
        self.position_side = None  # "long_spread" or "short_spread"
        self.tickets = []  # [ticket_a, ticket_b]
        
        logger.info(f"Initialized PairsStrategy: {pair_name} ({symbol_a}/{symbol_b}, HR={hedge_ratio})")
    
    def update(self, price_a: float, price_b: float) -> SpreadMetrics:
        """Update spread metrics"""
        spread = self.calculator.calculate_spread(price_a, price_b, self.hedge_ratio)
        metrics = self.calculator.update(spread)
        
        logger.debug(f"{self.pair_name}: Spread={spread:.5f}, Z={metrics.z_score:.2f}")
        
        return metrics
    
    def check_entry(self, metrics: SpreadMetrics) -> Optional[str]:
        """Check for entry signal"""
        if self.position_open:
            return None
        
        z = metrics.z_score
        z_entry = self.params["z_entry"]
        
        if z >= z_entry:
            return "short_spread"  # Sell A, Buy B
        elif z <= -z_entry:
            return "long_spread"   # Buy A, Sell B
        
        return None
    
    def check_exit(self, metrics: SpreadMetrics) -> bool:
        """Check for exit signal (TP)"""
        if not self.position_open:
            return False
        
        z = metrics.z_score
        z_exit = self.params["z_exit"]
        
        # Mean reversion: Z crosses back to 0
        if self.position_side == "short_spread" and z <= z_exit:
            return True
        elif self.position_side == "long_spread" and z >= z_exit:
            return True
        
        return False
    
    def check_stop(self, metrics: SpreadMetrics) -> bool:
        """Check for stop loss (regime break)"""
        if not self.position_open:
            return False
        
        z = metrics.z_score
        z_stop = self.params["z_stop"]
        
        if abs(z) >= z_stop:
            logger.warning(f"{self.pair_name}: Regime break detected, Z={z:.2f}")
            return True
        
        return False
    
    def execute_entry(self, signal: str) -> bool:
        """Execute entry trade"""
        try:
            # Check spreads
            if not self.mt5.check_spread(self.symbol_a, MAX_SPREAD_PIPS):
                logger.warning(f"{self.pair_name}: Spread too wide on {self.symbol_a}")
                return False
            
            if not self.mt5.check_spread(self.symbol_b, MAX_SPREAD_PIPS):
                logger.warning(f"{self.pair_name}: Spread too wide on {self.symbol_b}")
                return False
            
            # Get current prices
            tick_a = self.mt5.get_tick(self.symbol_a)
            tick_b = self.mt5.get_tick(self.symbol_b)
            
            if tick_a is None or tick_b is None:
                logger.error(f"{self.pair_name}: Cannot get ticks")
                return False
            
            risk_pct = self.params["risk_pct"]
            
            if signal == "short_spread":
                # Sell A, Buy B
                price_a = tick_a.bid
                price_b = tick_b.ask
                
                # Calculate SL (simplified: use fixed percentage)
                sl_a = price_a * 1.02  # 2% above entry
                sl_b = price_b * 0.98  # 2% below entry
                
                vol_a = self.mt5.calculate_lot_size(self.symbol_a, "short", price_a, sl_a, risk_pct)
                vol_b = self.mt5.calculate_lot_size(self.symbol_b, "long", price_b, sl_b, risk_pct * self.hedge_ratio)
                
                ticket_a = self.mt5.open_position(
                    self.symbol_a, "short", vol_a, sl=sl_a, 
                    comment=f"pairs_{self.pair_name}_short_A"
                )
                
                ticket_b = self.mt5.open_position(
                    self.symbol_b, "long", vol_b * self.hedge_ratio, sl=sl_b,
                    comment=f"pairs_{self.pair_name}_long_B"
                )
                
            else:  # long_spread
                # Buy A, Sell B
                price_a = tick_a.ask
                price_b = tick_b.bid
                
                sl_a = price_a * 0.98
                sl_b = price_b * 1.02
                
                vol_a = self.mt5.calculate_lot_size(self.symbol_a, "long", price_a, sl_a, risk_pct)
                vol_b = self.mt5.calculate_lot_size(self.symbol_b, "short", price_b, sl_b, risk_pct * self.hedge_ratio)
                
                ticket_a = self.mt5.open_position(
                    self.symbol_a, "long", vol_a, sl=sl_a,
                    comment=f"pairs_{self.pair_name}_long_A"
                )
                
                ticket_b = self.mt5.open_position(
                    self.symbol_b, "short", vol_b * self.hedge_ratio, sl=sl_b,
                    comment=f"pairs_{self.pair_name}_short_B"
                )
            
            if ticket_a and ticket_b:
                self.position_open = True
                self.position_side = signal
                self.tickets = [ticket_a, ticket_b]
                logger.info(f"{self.pair_name}: Entered {signal}, tickets={self.tickets}")
                return True
            else:
                logger.error(f"{self.pair_name}: Failed to open both legs")
                # Close any opened position
                if ticket_a:
                    self.mt5.close_position(ticket_a, self.symbol_a, 
                                          "short" if signal == "short_spread" else "long", vol_a)
                if ticket_b:
                    self.mt5.close_position(ticket_b, self.symbol_b,
                                          "long" if signal == "short_spread" else "short", vol_b)
                return False
                
        except Exception as e:
            logger.error(f"{self.pair_name}: Entry execution error: {e}")
            return False
    
    def execute_exit(self, reason: str = "TP") -> bool:
        """Execute exit trade"""
        try:
            if not self.position_open:
                return False
            
            # Get current positions
            positions = self.mt5.get_positions()
            
            success = True
            for ticket in self.tickets:
                pos = next((p for p in positions if p.ticket == ticket), None)
                if pos:
                    ok = self.mt5.close_position(pos.ticket, pos.symbol, pos.side, pos.volume)
                    if not ok:
                        success = False
            
            if success:
                logger.info(f"{self.pair_name}: Exited {self.position_side}, reason={reason}")
                self.position_open = False
                self.position_side = None
                self.tickets = []
            
            return success
            
        except Exception as e:
            logger.error(f"{self.pair_name}: Exit execution error: {e}")
            return False

# ============================================================================
# 3-ASSET TRIAD STRATEGY
# ============================================================================

class TriadStrategy:
    """3-Asset Triad Anomaly Isolation Strategy"""
    
    def __init__(self, config: dict, params: dict, mt5_mgr: MT5Manager):
        self.asset_a = config["anomaly_asset"]
        self.asset_b = config["anchor_1"]
        self.asset_c = config["anchor_2"]
        self.hr_ab = config["hedge_ratio_ab"]
        self.hr_ac = config["hedge_ratio_ac"]
        self.params = params
        self.mt5 = mt5_mgr
        
        self.calc_ab = SpreadCalculator(window=params["window"])
        self.calc_ac = SpreadCalculator(window=params["window"])
        self.calc_bc = SpreadCalculator(window=params["window"])
        
        self.position_open = False
        self.position_side = None  # "long_anomaly" or "short_anomaly"
        self.tickets = []  # [ticket_a, ticket_b, ticket_c]
        
        logger.info(f"Initialized TriadStrategy: {self.asset_a}/{self.asset_b}/{self.asset_c}")
    
    def update(self, price_a: float, price_b: float, price_c: float) -> Tuple[SpreadMetrics, SpreadMetrics, SpreadMetrics]:
        """Update all three spreads"""
        spread_ab = self.calc_ab.calculate_spread(price_a, price_b, self.hr_ab)
        spread_ac = self.calc_ac.calculate_spread(price_a, price_c, self.hr_ac)
        spread_bc = self.calc_bc.calculate_spread(price_b, price_c, 1.0)
        
        metrics_ab = self.calc_ab.update(spread_ab)
        metrics_ac = self.calc_ac.update(spread_ac)
        metrics_bc = self.calc_bc.update(spread_bc)
        
        
        logger.debug(
            f"Triad ZScores | AB={metrics_ab.z_score:.2f} "
            f"AC={metrics_ac.z_score:.2f} "
            f"BC={metrics_bc.z_score:.2f}"
        )

        return metrics_ab, metrics_ac, metrics_bc

    def check_entry(self, ab: SpreadMetrics, ac: SpreadMetrics, bc: SpreadMetrics):
        if self.position_open:
            return None

        z_entry = self.params["z_entry"]
        anchor = self.params["z_anchor_range"]

        if (
            ab.z_score >= z_entry
            and ac.z_score >= z_entry
            and -anchor <= bc.z_score <= anchor
        ):
            return "short_anomaly"

        if (
            ab.z_score <= -z_entry
            and ac.z_score <= -z_entry
            and -anchor <= bc.z_score <= anchor
        ):
            return "long_anomaly"

        return None

    def check_exit(self, ab: SpreadMetrics, ac: SpreadMetrics):
        if not self.position_open:
            return False

        z_exit = self.params["z_exit"]

        if self.position_side == "short_anomaly":
            if ab.z_score <= z_exit and ac.z_score <= z_exit:
                return True

        if self.position_side == "long_anomaly":
            if ab.z_score >= z_exit and ac.z_score >= z_exit:
                return True

        return False

    def check_stop(self, ab: SpreadMetrics, ac: SpreadMetrics):
        z_stop = self.params["z_stop"]

        if abs(ab.z_score) >= z_stop or abs(ac.z_score) >= z_stop:
            return True

        return False

    def execute_entry(self, signal):

        if not (
            self.mt5.check_spread(self.asset_a, MAX_SPREAD_PIPS)
            and self.mt5.check_spread(self.asset_b, MAX_SPREAD_PIPS)
            and self.mt5.check_spread(self.asset_c, MAX_SPREAD_PIPS)
        ):
            return False

        tick_a = self.mt5.get_tick(self.asset_a)
        tick_b = self.mt5.get_tick(self.asset_b)
        tick_c = self.mt5.get_tick(self.asset_c)

        if not tick_a or not tick_b or not tick_c:
            return False

        risk = self.params["risk_pct"]

        if signal == "short_anomaly":

            price_a = tick_a.bid
            price_b = tick_b.ask
            price_c = tick_c.ask

            sl_a = price_a * 1.02
            sl_b = price_b * 0.98
            sl_c = price_c * 0.98

            vol_a = self.mt5.calculate_lot_size(self.asset_a, "short", price_a, sl_a, risk)
            vol_b = self.mt5.calculate_lot_size(self.asset_b, "long", price_b, sl_b, risk)
            vol_c = self.mt5.calculate_lot_size(self.asset_c, "long", price_c, sl_c, risk)

            t1 = self.mt5.open_position(self.asset_a, "short", vol_a, sl_a, comment="triad_A")
            t2 = self.mt5.open_position(self.asset_b, "long", vol_b * self.hr_ab, sl_b, comment="triad_B")
            t3 = self.mt5.open_position(self.asset_c, "long", vol_c * self.hr_ac, sl_c, comment="triad_C")

        else:

            price_a = tick_a.ask
            price_b = tick_b.bid
            price_c = tick_c.bid

            sl_a = price_a * 0.98
            sl_b = price_b * 1.02
            sl_c = price_c * 1.02

            vol_a = self.mt5.calculate_lot_size(self.asset_a, "long", price_a, sl_a, risk)
            vol_b = self.mt5.calculate_lot_size(self.asset_b, "short", price_b, sl_b, risk)
            vol_c = self.mt5.calculate_lot_size(self.asset_c, "short", price_c, sl_c, risk)

            t1 = self.mt5.open_position(self.asset_a, "long", vol_a, sl_a, comment="triad_A")
            t2 = self.mt5.open_position(self.asset_b, "short", vol_b * self.hr_ab, sl_b, comment="triad_B")
            t3 = self.mt5.open_position(self.asset_c, "short", vol_c * self.hr_ac, sl_c, comment="triad_C")

        if t1 and t2 and t3:
            self.position_open = True
            self.position_side = signal
            self.tickets = [t1, t2, t3]
            logger.info(f"Triad entered {signal}")
            return True

        return False

    def execute_exit(self, reason="TP"):

        positions = self.mt5.get_positions()
        ok = True

        for t in self.tickets:
            pos = next((p for p in positions if p.ticket == t), None)
            if pos:
                if not self.mt5.close_position(pos.ticket, pos.symbol, pos.side, pos.volume):
                    ok = False

        if ok:
            logger.info(f"Triad exit reason={reason}")
            self.position_open = False
            self.tickets = []

        return ok


# ============================================================================
# CANDLE CLOSE DETECTOR
# ============================================================================

class CandleWatcher:

    def __init__(self):
        self.last_times = {}

    def is_new_candle(self, symbol, timeframe):

        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, 2)
        if rates is None or len(rates) < 2:
            return False

        last = rates[-1]["time"]
        key = f"{symbol}_{timeframe}"

        if key not in self.last_times:
            self.last_times[key] = last
            return False

        if last != self.last_times[key]:
            self.last_times[key] = last
            return True

        return False


# ============================================================================
# MAIN BOT ENGINE
# ============================================================================

class StatArbBot:

    def __init__(self):

        self.mt5 = MT5Manager()
        self.watcher = CandleWatcher()

        self.pairs = []
        self.triad = None

    def initialize(self):

        if not self.mt5.initialize():
            sys.exit(1)

        for name, enabled in PAIRS_15M_ENABLED.items():
            if enabled:
                a, b, hr = PAIRS_CONFIG[name]
                strat = PairsStrategy(name, a, b, hr, PAIRS_PARAMS[name], self.mt5)
                self.pairs.append((strat, mt5.TIMEFRAME_M15))

        for name, enabled in PAIRS_1H_ENABLED.items():
            if enabled:
                a, b, hr = PAIRS_CONFIG[name]
                strat = PairsStrategy(name, a, b, hr, PAIRS_PARAMS[name], self.mt5)
                self.pairs.append((strat, mt5.TIMEFRAME_H1))

        if TRIAD_ENABLED:
            self.triad = TriadStrategy(TRIAD_CONFIG, TRIAD_PARAMS, self.mt5)

        logger.info("Bot initialized")

    def process_pairs(self, strat, timeframe):

        if not self.watcher.is_new_candle(strat.symbol_a, timeframe):
            return

        bars_a = self.mt5.get_bars(strat.symbol_a, timeframe, 50)
        bars_b = self.mt5.get_bars(strat.symbol_b, timeframe, 50)

        if bars_a is None or bars_b is None:
            return

        price_a = bars_a["close"].iloc[-1]
        price_b = bars_b["close"].iloc[-1]

        metrics = strat.update(price_a, price_b)

        if strat.check_stop(metrics):
            strat.execute_exit("STOP")
            return

        if strat.check_exit(metrics):
            strat.execute_exit("TP")
            return

        sig = strat.check_entry(metrics)
        if sig:
            strat.execute_entry(sig)

    def process_triad(self):

        if not self.triad:
            return

        tf = mt5.TIMEFRAME_D1

        if not self.watcher.is_new_candle(self.triad.asset_a, tf):
            return

        a = self.mt5.get_bars(self.triad.asset_a, tf, 50)
        b = self.mt5.get_bars(self.triad.asset_b, tf, 50)
        c = self.mt5.get_bars(self.triad.asset_c, tf, 50)

        if a is None or b is None or c is None:
            return

        pa = a["close"].iloc[-1]
        pb = b["close"].iloc[-1]
        pc = c["close"].iloc[-1]

        ab, ac, bc = self.triad.update(pa, pb, pc)

        if self.triad.check_stop(ab, ac):
            self.triad.execute_exit("STOP")
            return

        if self.triad.check_exit(ab, ac):
            self.triad.execute_exit("TP")
            return

        sig = self.triad.check_entry(ab, ac, bc)
        if sig:
            self.triad.execute_entry(sig)

    def run(self):

        self.initialize()

        logger.info("StatArb Bot running")

        try:
            while True:

                for strat, tf in self.pairs:
                    self.process_pairs(strat, tf)

                self.process_triad()

                time.sleep(2)

        except KeyboardInterrupt:
            logger.info("Bot stopped by user")

        finally:
            self.mt5.shutdown()


# ============================================================================
# ENTRY POINT
# ============================================================================

if __name__ == "__main__":

    bot = StatArbBot()
    bot.run()
