#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
stat_arb_bot_v2.py — Institutional Statistical Arbitrage Bot
Complete system with Kalman filters, regime detection, and multi-process architecture
"""

import os
import sys
import time
import json
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, List, Tuple, Any
from dataclasses import dataclass, asdict
from collections import deque
from multiprocessing import Process, Queue, Event
import queue
from mt5_connector import connect_mt5
import multiprocessing
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.tsa.stattools import coint, adfuller
from sklearn.linear_model import LinearRegression

import MetaTrader5 as mt5

# ============================================================================
# CONTROL PARAMETERS
# ============================================================================

# --- MT5 Connection ---
MT5_LOGIN = int(os.getenv("MT5_LOGIN", "0"))
MT5_PASSWORD = os.getenv("MT5_PASSWORD", "")
MT5_SERVER = "Alpari-MT5-Demo"

# --- Risk Management ---
ACCOUNT_RISK_PER_PAIR = 0.02  # 2% per pair
MAX_PORTFOLIO_RISK = 0.15     # 8% total
MAX_CONCURRENT_PAIRS = 6

# --- Pairs Trading (15M) ---
PAIRS_15M_ENABLED = {
    "NZDCAD/NZDCHF": True,
    "AUDCHF/AUDNZD": True,
    "USDSEK/USDZAR": True
}

PAIRS_15M_CONFIG = {
    "NZDCAD/NZDCHF": ("NZDCAD", "NZDCHF", 2.79),
    "AUDCHF/AUDNZD": ("AUDCHF", "AUDNZD", 0.315),
    "USDSEK/USDZAR": ("USDSEK", "USDZAR", 0.42)
}

PAIRS_15M_PARAMS = {
    "NZDCAD/NZDCHF": {
        "window": 100,
        "z_entry": 2.0,
        "z_exit": 0.0,
        "z_stop": 3.5,
        "max_spread_pips": 3.0
    },
    "AUDCHF/AUDNZD": {
        "window": 100,
        "z_entry": 2.0,
        "z_exit": 0.0,
        "z_stop": 3.5,
        "max_spread_pips": 3.0
    },
    "USDSEK/USDZAR": {
        "window": 100,
        "z_entry": 2.0,
        "z_exit": 0.0,
        "z_stop": 3.5,
        "max_spread_pips": 3.0
    }
}

# --- Pairs Trading (1H) ---
PAIRS_1H_ENABLED = {
    "CADJPY/NZDJPY": True,
    "USDDKK/USDNOK": True,
    "CADCHF/NZDCHF": True
}

PAIRS_1H_CONFIG = {
    "CADJPY/NZDJPY": ("CADJPY", "NZDJPY", 1.03),
    "USDDKK/USDNOK": ("USDDKK", "USDNOK", 0.51),
    "CADCHF/NZDCHF": ("CADCHF", "NZDCHF", 1.038)
}

PAIRS_1H_PARAMS = {
    "CADJPY/NZDJPY": {
        "window": 30,
        "z_entry": 2.0,
        "z_exit": 0.0,
        "z_stop": 3.5,
        "max_spread_pips": 3.0
    },
    "USDDKK/USDNOK": {
        "window": 30,
        "z_entry": 2.0,
        "z_exit": 0.0,
        "z_stop": 3.5,
        "max_spread_pips": 3.0
    },
    "CADCHF/NZDCHF": {
        "window": 30,
        "z_entry": 2.0,
        "z_exit": 0.0,
        "z_stop": 3.5,
        "max_spread_pips": 3.0
    }
}

# --- Advanced Features ---
USE_KALMAN_HEDGE_RATIO = True
KALMAN_Q = 0.0001  # state noise
KALMAN_R = 0.1   # measurement noise

ENABLE_COINTEGRATION_CHECK = True
COINTEGRATION_PVALUE_THRESHOLD = 0.05
COINTEGRATION_CHECK_FREQUENCY = 20

ENABLE_HALF_LIFE_FILTER = True
MIN_HALF_LIFE = 5
MAX_HALF_LIFE = 60

ENABLE_CORRELATION_FILTER = False
MIN_CORRELATION = 0.5
CORRELATION_WINDOW = 50

ENABLE_SPREAD_STATIONARITY_CHECK = False
STATIONARITY_CHECK_FREQUENCY = 20
STATIONARITY_PVALUE_THRESHOLD = 0.05

ENABLE_SLIPPAGE_PROTECTION = False
MAX_SLIPPAGE_PIPS = 2.0
SLIPPAGE_LOOKBACK_BARS = 100

ENABLE_POSITION_SCALING = True
SCALING_LEVELS = {
    2.0: 0.5,
    2.5: 0.75,
    3.0: 1.0
}

ENABLE_EXECUTION_DELAY_GUARD = True
DELAY_GUARD_SIGMA_THRESHOLD = 2.0

ENABLE_MULTIPROCESS = True  # Set True for production

TRIADS_ENABLED = {
    "EURJPY_CADJPY_AUDJPY": True  # Example - add if you have this triad
}
# Triad configuration
TRIADS_CONFIG = {
    "EURJPY_CADJPY_AUDJPY": {
        "symbols": ["EURJPY", "CADJPY", "AUDJPY"],
        "hedge_threshold": 1,
        "exit_threshold": 0.005,
        "lot_size": 0.2
    }
}

# ============================================================================
# LOGGING SETUP
# ============================================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(processName)s] [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("stat_arb_bot.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# ============================================================================
# DATA STRUCTURES
# ============================================================================

@dataclass
class SpreadMetrics:
    spread: float
    z_score: float
    mean: float
    std: float
    half_life: float = 0.0
    correlation: float = 0.0
    cointegration_p: float = 0.0
    is_stationary: bool = True

@dataclass
class TradeLog:
    timestamp: str
    pair: str
    action: str
    signal: str
    z_score: float
    hedge_ratio: float
    spread: float
    half_life: float
    cointegration_p: float
    correlation: float
    position_size: float
    tickets: List[int]

# ============================================================================
# KALMAN FILTER HEDGE RATIO ESTIMATOR
# ============================================================================

class KalmanHedgeRatio:
    """
    Kalman Filter for dynamic hedge ratio estimation.
    State: beta_t = beta_{t-1} + w_t
    Observation: P_A = beta_t * P_B + v_t
    """
    
    def __init__(self, initial_beta: float = 1.0, Q: float = 0.0001, R: float = 0.001):
        self.beta = initial_beta
        self.P = 1.0
        self.Q = Q  # state noise
        self.R = R  # measurement noise
        
        logger.info(f"Kalman Filter initialized: β={self.beta:.4f}, Q={Q}, R={R}")
    
    def update(self, price_a: float, price_b: float) -> float:
        """
        Update hedge ratio with new price observation.
        Returns: updated beta
        """
        # Prediction step
        beta_pred = self.beta
        P_pred = self.P + self.Q
        
        # Observation
        y = price_a
        x = price_b
        
        # Kalman gain
        K = P_pred * x / (x * x * P_pred + self.R)
        
        # Update step
        self.beta = beta_pred + K * (y - beta_pred * x)
        self.P = (1 - K * x) * P_pred
        
        return float(self.beta)
    
    def get_beta(self) -> float:
        return float(self.beta)

# ============================================================================
# SPREAD CALCULATOR WITH ADVANCED METRICS
# ============================================================================

class SpreadCalculator:
    """
    Calculate spread and rolling statistics with advanced metrics:
    - Half-life of mean reversion
    - Correlation
    - Cointegration
    - Stationarity
    """
    
    def __init__(self, window: int = 30):
        self.window = window
        self.spreads = deque(maxlen=200)
        self.prices_a = deque(maxlen=200)
        self.prices_b = deque(maxlen=200)
        
        self.coint_check_counter = 0
        self.stationarity_check_counter = 0
        
        self.last_cointegration_p = 0.0
        self.last_is_stationary = True
    
    def calculate_spread(self, price_a: float, price_b: float, hedge_ratio: float) -> float:
        """Calculate spread: S = P_A - HR * P_B"""
        return price_a - (hedge_ratio * price_b)
    
    def update(self, spread: float, price_a: float, price_b: float) -> SpreadMetrics:
        """
        Update with new spread and calculate all metrics.
        """
        self.spreads.append(spread)
        self.prices_a.append(price_a)
        self.prices_b.append(price_b)
        
        if len(self.spreads) < 10:
            return SpreadMetrics(
                spread=spread,
                z_score=0.0,
                mean=0.0,
                std=1.0
            )
        
        # Rolling Z-score
        arr = np.array(list(self.spreads))
        n = min(self.window, len(arr))
        recent = arr[-n:]
        
        mean = np.mean(recent)
        std = np.std(recent)
        
        if std < 1e-8:
            std = 1e-8
        
        z_score = (spread - mean) / std
        
        # Half-life
        half_life = self._calculate_half_life() if ENABLE_HALF_LIFE_FILTER else 0.0
        
        # Correlation
        correlation = self._calculate_correlation() if ENABLE_CORRELATION_FILTER else 1.0
        
        # Cointegration
        cointegration_p = self._check_cointegration() if ENABLE_COINTEGRATION_CHECK else 0.0
        
        # Stationarity
        is_stationary = self._check_stationarity() if ENABLE_SPREAD_STATIONARITY_CHECK else True
        
        return SpreadMetrics(
            spread=spread,
            z_score=z_score,
            mean=mean,
            std=std,
            half_life=half_life,
            correlation=correlation,
            cointegration_p=cointegration_p,
            is_stationary=is_stationary
        )
    
    def _calculate_half_life(self) -> float:
        """
        Calculate half-life of mean reversion.
        Regression: ΔS_t = α + β*S_{t-1} + ε
        Half-life: HL = -ln(2) / β
        """
        try:
            if len(self.spreads) < 30:
                return 0.0
            
            spread_arr = np.array(list(self.spreads))
            lag = spread_arr[:-1]
            delta = spread_arr[1:] - lag
            
            # OLS regression
            beta = np.polyfit(lag, delta, 1)[0]
            
            if beta >= 0:
                return np.inf
            
            hl = -np.log(2) / beta
            return float(hl)
            
        except Exception as e:
            logger.debug(f"Half-life calculation failed: {e}")
            return 0.0
    
    def _calculate_correlation(self) -> float:
        """Calculate rolling correlation between assets"""
        try:
            if len(self.prices_a) < CORRELATION_WINDOW:
                return 1.0
            
            arr_a = np.array(list(self.prices_a)[-CORRELATION_WINDOW:])
            arr_b = np.array(list(self.prices_b)[-CORRELATION_WINDOW:])
            
            corr = np.corrcoef(arr_a, arr_b)[0, 1]
            return float(corr)
            
        except Exception as e:
            logger.debug(f"Correlation calculation failed: {e}")
            return 1.0
    
    def _check_cointegration(self) -> float:
        """
        Check cointegration using Engle-Granger test.
        Returns: p-value
        """
        self.coint_check_counter += 1
        
        if self.coint_check_counter < COINTEGRATION_CHECK_FREQUENCY:
            return self.last_cointegration_p
        
        self.coint_check_counter = 0
        
        try:
            if len(self.prices_a) < 30:
                return 0.0
            
            arr_a = np.array(list(self.prices_a))
            arr_b = np.array(list(self.prices_b))
            
            _, pvalue, _ = coint(arr_a, arr_b)
            
            self.last_cointegration_p = float(pvalue)
            return self.last_cointegration_p
            
        except Exception as e:
            logger.debug(f"Cointegration test failed: {e}")
            return self.last_cointegration_p
    
    def _check_stationarity(self) -> bool:
        """
        Check spread stationarity using Augmented Dickey-Fuller test.
        Returns: True if stationary
        """
        self.stationarity_check_counter += 1
        
        if self.stationarity_check_counter < STATIONARITY_CHECK_FREQUENCY:
            return self.last_is_stationary
        
        self.stationarity_check_counter = 0
        
        try:
            if len(self.spreads) < 30:
                return True
            
            spread_arr = np.array(list(self.spreads))
            
            _, pvalue, *_ = adfuller(spread_arr)
            
            self.last_is_stationary = (pvalue < STATIONARITY_PVALUE_THRESHOLD)
            return self.last_is_stationary
            
        except Exception as e:
            logger.debug(f"Stationarity test failed: {e}")
            return self.last_is_stationary

# ============================================================================
# SLIPPAGE PROTECTOR
# ============================================================================

class SlippageProtector:
    """
    Estimate expected slippage based on ATR and current spread.
    Reject trades if expected slippage exceeds threshold.
    """
    
    def __init__(self, lookback: int = 100):
        self.lookback = lookback
    
    def estimate_slippage(self, symbol: str, bars: pd.DataFrame, 
                         current_spread_pips: float) -> float:
        """
        Estimate expected slippage in pips.
        Slippage ≈ spread + 0.5 * ATR
        """
        try:
            if len(bars) < 20:
                return current_spread_pips
            
            # Calculate True Range
            high = bars['high'].values
            low = bars['low'].values
            close = bars['close'].values
            
            tr1 = high - low
            tr2 = np.abs(high - np.roll(close, 1))
            tr3 = np.abs(low - np.roll(close, 1))
            
            tr = np.maximum(tr1, np.maximum(tr2, tr3))
            
            # ATR
            n = min(self.lookback, len(tr))
            atr = np.mean(tr[-n:])
            
            # Convert to pips
            info = mt5.symbol_info(symbol)
            if info is None:
                return current_spread_pips
            
            atr_pips = atr / info.point / 10
            
            # Expected slippage
            expected_slippage = current_spread_pips + (0.5 * atr_pips)
            
            return expected_slippage
            
        except Exception as e:
            logger.error(f"Slippage estimation failed for {symbol}: {e}")
            return current_spread_pips
    
    def should_trade(self, symbol: str, bars: pd.DataFrame, 
                    current_spread_pips: float, max_slippage: float) -> bool:
        """Check if expected slippage is acceptable"""
        expected = self.estimate_slippage(symbol, bars, current_spread_pips)
        
        if expected > max_slippage:
            logger.warning(
                f"{symbol}: Expected slippage {expected:.2f} pips "
                f"exceeds threshold {max_slippage:.2f} pips"
            )
            return False
        
        return True

# ============================================================================
# MT5 MANAGER
# ============================================================================

class MT5Manager:
    """Handle all MT5 API interactions"""
    
    def __init__(self):
        self.initialized = False
    
    def initialize(self) -> bool:
        """Initialize MT5 connection"""
        if not mt5.initialize():
            logger.error("MT5 initialization failed")
            return False
        
        # Login
        if MT5_LOGIN and MT5_PASSWORD and MT5_SERVER:
            if not mt5.login(MT5_LOGIN, MT5_PASSWORD, MT5_SERVER):
                logger.error(f"MT5 login failed: {mt5.last_error()}")
                mt5.shutdown()
                return False
        
        account_info = mt5.account_info()
        if account_info is None:
            logger.error("Failed to get account info")
            mt5.shutdown()
            return False
        
        logger.info(f"MT5 connected: Account {account_info.login}, Balance {account_info.balance}")
        self.initialized = True
        return True
    
    def shutdown(self):
        """Shutdown MT5 connection"""
        mt5.shutdown()
        self.initialized = False
        logger.info("MT5 connection closed")
    
    def get_bars(self, symbol: str, timeframe: int, count: int) -> Optional[pd.DataFrame]:
        """Fetch OHLC bars"""
        try:
            rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, count)
            if rates is None or len(rates) == 0:
                return None
            
            df = pd.DataFrame(rates)
            df['time'] = pd.to_datetime(df['time'], unit='s')
            return df
            
        except Exception as e:
            logger.error(f"Failed to get bars for {symbol}: {e}")
            return None
    
    def get_tick(self, symbol: str):
        """Get latest tick"""
        return mt5.symbol_info_tick(symbol)
    
    def get_symbol_info(self, symbol: str):
        """Get symbol info"""
        return mt5.symbol_info(symbol)
    
    def get_account_balance(self) -> float:
        """Get account balance"""
        info = mt5.account_info()
        return info.balance if info else 0.0
    
    def calculate_lot_size(self, symbol: str, risk_amount: float, sl_pips: float) -> float:
        """
        Calculate lot size based on risk amount and SL distance.
        risk_amount: dollar amount to risk
        sl_pips: stop loss distance in pips
        """
        try:
            info = mt5.symbol_info(symbol)
            if info is None:
                return 0.01
            
            # Pip value per lot
            tick_value = info.trade_tick_value
            tick_size = info.trade_tick_size
            point = info.point
            
            # Pip value = tick_value * (point / tick_size) * 10
            pip_value_per_lot = tick_value * (point / tick_size) * 10
            
            # Lot size = risk_amount / (sl_pips * pip_value_per_lot)
            lot_size = risk_amount / (sl_pips * pip_value_per_lot)
            
            # Round to lot step
            lot_step = info.volume_step
            lot_size = round(lot_size / lot_step) * lot_step
            
            # Clamp to min/max
            lot_size = max(info.volume_min, min(lot_size, info.volume_max))
            
            return lot_size
            
        except Exception as e:
            logger.error(f"Lot size calculation failed for {symbol}: {e}")
            return 0.01
    
    def send_order(self, symbol: str, order_type: int, volume: float, 
                   comment: str = "") -> Optional[int]:
        """
        Send market order.
        Returns: ticket number or None
        """
        try:
            info = mt5.symbol_info(symbol)
            if info is None:
                logger.error(f"Symbol {symbol} not found")
                return None
            
            if not info.visible:
                if not mt5.symbol_select(symbol, True):
                    logger.error(f"Failed to select {symbol}")
                    return None
            
            # Get price
            tick = mt5.symbol_info_tick(symbol)
            if tick is None:
                logger.error(f"Failed to get tick for {symbol}")
                return None
            
            price = tick.ask if order_type == mt5.ORDER_TYPE_BUY else tick.bid
            
            # Prepare request
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": volume,
                "type": order_type,
                "price": price,
                "deviation": 20,
                "magic": 234000,
                "comment": comment,
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            # Send order
            result = mt5.order_send(request)
            
            if result is None:
                logger.error(f"Order send failed: {mt5.last_error()}")
                return None
            
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"Order failed: {result.retcode}, {result.comment}")
                return None
            
            logger.info(f"Order executed: {symbol} {volume} lots @ {price}, ticket={result.order}")
            return result.order
            
        except Exception as e:
            logger.error(f"Order execution failed: {e}")
            return None
    
    def close_position(self, ticket: int) -> bool:
        """Close position by ticket"""
        try:
            positions = mt5.positions_get(ticket=ticket)
            if positions is None or len(positions) == 0:
                logger.warning(f"Position {ticket} not found")
                return False
            
            position = positions[0]
            
            # Determine close order type
            close_type = mt5.ORDER_TYPE_SELL if position.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY
            
            # Get price
            tick = mt5.symbol_info_tick(position.symbol)
            if tick is None:
                return False
            
            price = tick.bid if close_type == mt5.ORDER_TYPE_SELL else tick.ask
            
            # Prepare request
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": position.symbol,
                "volume": position.volume,
                "type": close_type,
                "position": ticket,
                "price": price,
                "deviation": 20,
                "magic": 234000,
                "comment": "close",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            result = mt5.order_send(request)
            
            if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"Close failed for ticket {ticket}: {result.comment if result else 'None'}")
                return False
            
            logger.info(f"Position closed: ticket={ticket}")
            return True
            
        except Exception as e:
            logger.error(f"Close position failed: {e}")
            return False
    
    def get_current_spread_pips(self, symbol: str) -> float:
        """Get current bid-ask spread in pips"""
        try:
            tick = mt5.symbol_info_tick(symbol)
            info = mt5.symbol_info(symbol)
            
            if tick is None or info is None:
                return 999.0
            
            spread_pips = (tick.ask - tick.bid) / info.point / 10
            return spread_pips
            
        except Exception as e:
            logger.error(f"Failed to get spread for {symbol}: {e}")
            return 999.0

# ============================================================================
# CANDLE WATCHER
# ============================================================================

class CandleWatcher:
    """Track last candle close time for each symbol/timeframe"""
    
    def __init__(self):
        self.last_candle_times = {}
    
    def is_new_candle(self, symbol: str, timeframe: int) -> bool:
        """Check if a new candle has formed"""
        key = f"{symbol}_{timeframe}"
        
        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, 2)
        if rates is None or len(rates) < 2:
            return False
        
        current_time = rates[-1]['time']
        
        if key not in self.last_candle_times:
            self.last_candle_times[key] = current_time
            return True
        
        if current_time > self.last_candle_times[key]:
            self.last_candle_times[key] = current_time
            return True
        
        return False

# ============================================================================
# PAIRS TRADING STRATEGY
# ============================================================================

class PairsTradingStrategy:
    """
    Advanced Pairs Trading Strategy with:
    - Kalman Filter hedge ratio
    - Half-life filter
    - Correlation filter
    - Cointegration check
    - Spread stationarity check
    - Position scaling
    - Execution delay guard
    """
    
    def __init__(self, pair_name: str, symbol_a: str, symbol_b: str, 
                 params: Dict, mt5_manager: MT5Manager):
        self.pair_name = pair_name
        self.symbol_a = symbol_a
        self.symbol_b = symbol_b
        self.params = params
        self.mt5 = mt5_manager
        
        # Components
        self.kalman = KalmanHedgeRatio(
            initial_beta=1.0,
            Q=KALMAN_Q,
            R=KALMAN_R
        ) if USE_KALMAN_HEDGE_RATIO else None
        
        self.spread_calc = SpreadCalculator(window=params['window'])
        self.slippage_protector = SlippageProtector() if ENABLE_SLIPPAGE_PROTECTION else None
        
        # State
        self.position_open = False
        self.position_tickets = []
        self.entry_z = 0.0
        self.entry_time = None
        
        # OLS hedge ratio (fallback)
        self.ols_hedge_ratio = 1.0
        
        # Execution delay guard
        self.returns_a = deque(maxlen=100)
        self.returns_b = deque(maxlen=100)
        
        logger.info(f"Pairs strategy initialized: {pair_name}")
    
    def update_ols_hedge_ratio(self, bars_a: pd.DataFrame, bars_b: pd.DataFrame):
        """Update OLS hedge ratio as fallback"""
        try:
            if len(bars_a) < 30 or len(bars_b) < 30:
                return
            
            prices_a = bars_a['close'].values[-30:]
            prices_b = bars_b['close'].values[-30:]
            
            X = prices_b.reshape(-1, 1)
            y = prices_a
            
            model = LinearRegression()
            model.fit(X, y)
            
            self.ols_hedge_ratio = float(model.coef_[0])
            
        except Exception as e:
            logger.debug(f"OLS hedge ratio update failed: {e}")
    
    def get_hedge_ratio(self, price_a: float, price_b: float) -> float:
        """Get current hedge ratio"""
        if USE_KALMAN_HEDGE_RATIO and self.kalman:
            return self.kalman.update(price_a, price_b)
        else:
            return self.ols_hedge_ratio
    
    def check_execution_delay_guard(self, bars_a: pd.DataFrame, bars_b: pd.DataFrame) -> bool:
        """
        Check if recent price movement is too large.
        Skip trading if |return| > threshold * sigma
        """
        if not ENABLE_EXECUTION_DELAY_GUARD:
            return True
        
        try:
            if len(bars_a) < 2 or len(bars_b) < 2:
                return True
            
            # Calculate returns
            ret_a = (bars_a['close'].iloc[-1] / bars_a['close'].iloc[-2]) - 1.0
            ret_b = (bars_b['close'].iloc[-1] / bars_b['close'].iloc[-2]) - 1.0
            
            self.returns_a.append(ret_a)
            self.returns_b.append(ret_b)
            
            if len(self.returns_a) < 20:
                return True
            
            # Check if recent return exceeds threshold
            sigma_a = np.std(list(self.returns_a))
            sigma_b = np.std(list(self.returns_b))
            
            threshold_a = DELAY_GUARD_SIGMA_THRESHOLD * sigma_a
            threshold_b = DELAY_GUARD_SIGMA_THRESHOLD * sigma_b
            
            if abs(ret_a) > threshold_a or abs(ret_b) > threshold_b:
                logger.warning(
                    f"{self.pair_name}: Execution delay guard triggered. "
                    f"ret_a={ret_a:.4f}, ret_b={ret_b:.4f}"
                )
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Execution delay guard check failed: {e}")
            return True
    
    def calculate_position_size_multiplier(self, z_score: float) -> float:
        """
        Calculate position size multiplier based on Z-score.
        Higher Z-score = higher confidence = larger position
        """
        if not ENABLE_POSITION_SCALING:
            return 1.0
        
        abs_z = abs(z_score)
        
        # Find appropriate scaling level
        multiplier = 0.0
        for z_threshold in sorted(SCALING_LEVELS.keys()):
            if abs_z >= z_threshold:
                multiplier = SCALING_LEVELS[z_threshold]
        
        return multiplier if multiplier > 0 else 0.5
    
    def check_filters(self, metrics: SpreadMetrics) -> Tuple[bool, str]:
        """
        Check all filters. Returns (pass, reason)
        """
        # Half-life filter
        if ENABLE_HALF_LIFE_FILTER:
            if metrics.half_life < MIN_HALF_LIFE or metrics.half_life > MAX_HALF_LIFE:
                return False, f"Half-life {metrics.half_life:.1f} out of range [{MIN_HALF_LIFE}, {MAX_HALF_LIFE}]"
        
        # Correlation filter
        if ENABLE_CORRELATION_FILTER:
            if metrics.correlation < MIN_CORRELATION:
                return False, f"Correlation {metrics.correlation:.3f} < {MIN_CORRELATION}"
        
        # Cointegration filter
        if ENABLE_COINTEGRATION_CHECK:
            if metrics.cointegration_p > COINTEGRATION_PVALUE_THRESHOLD:
                return False, f"Cointegration p-value {metrics.cointegration_p:.3f} > {COINTEGRATION_PVALUE_THRESHOLD}"
        
        # Stationarity filter
        if ENABLE_SPREAD_STATIONARITY_CHECK:
            if not metrics.is_stationary:
                return False, "Spread is non-stationary"
        
        return True, "All filters passed"
    
    def execute_entry(self, signal: str, metrics: SpreadMetrics, 
                     bars_a: pd.DataFrame, bars_b: pd.DataFrame) -> bool:
        """
        Execute entry orders for both legs atomically.
        signal: 'LONG' (buy A, sell B) or 'SHORT' (sell A, buy B)
        """
        try:
            # Calculate position size
            balance = self.mt5.get_account_balance()
            risk_per_pair = balance * ACCOUNT_RISK_PER_PAIR
            
            # Position size multiplier based on Z-score
            size_multiplier = self.calculate_position_size_multiplier(metrics.z_score)
            risk_per_pair *= size_multiplier
            
            # Calculate lot sizes
            sl_pips = self.params['z_stop'] * metrics.std / self.mt5.get_symbol_info(self.symbol_a).point / 10
            
            lot_a = self.mt5.calculate_lot_size(self.symbol_a, risk_per_pair * 0.5, sl_pips)
            lot_b = self.mt5.calculate_lot_size(self.symbol_b, risk_per_pair * 0.5, sl_pips)
            
            # Determine order types
            if signal == 'LONG':
                type_a = mt5.ORDER_TYPE_BUY
                type_b = mt5.ORDER_TYPE_SELL
            else:  # SHORT
                type_a = mt5.ORDER_TYPE_SELL
                type_b = mt5.ORDER_TYPE_BUY
            
            # Execute orders (IOC for atomic execution)
            ticket_a = self.mt5.send_order(
                self.symbol_a, type_a, lot_a,
                comment=f"{self.pair_name}_{signal}_A"
            )
            
            if ticket_a is None:
                logger.error(f"{self.pair_name}: Failed to execute leg A")
                return False
            
            ticket_b = self.mt5.send_order(
                self.symbol_b, type_b, lot_b,
                comment=f"{self.pair_name}_{signal}_B"
            )
            
            if ticket_b is None:
                logger.error(f"{self.pair_name}: Failed to execute leg B, closing leg A")
                self.mt5.close_position(ticket_a)
                return False
            
            # Success
            self.position_open = True
            self.position_tickets = [ticket_a, ticket_b]
            self.entry_z = metrics.z_score
            self.entry_time = datetime.now(timezone.utc)
            
            # Log trade
            trade_log = TradeLog(
                timestamp=self.entry_time.isoformat(),
                pair=self.pair_name,
                action="ENTRY",
                signal=signal,
                z_score=metrics.z_score,
                hedge_ratio=self.get_hedge_ratio(bars_a['close'].iloc[-1], bars_b['close'].iloc[-1]),
                spread=metrics.spread,
                half_life=metrics.half_life,
                cointegration_p=metrics.cointegration_p,
                correlation=metrics.correlation,
                position_size=size_multiplier,
                tickets=self.position_tickets
            )
            
            self._log_trade(trade_log)
            
            logger.info(
                f"{self.pair_name} ENTRY {signal}: Z={metrics.z_score:.2f}, "
                f"HR={self.get_hedge_ratio(bars_a['close'].iloc[-1], bars_b['close'].iloc[-1]):.4f}, "
                f"HL={metrics.half_life:.1f}, Corr={metrics.correlation:.3f}, "
                f"Size={size_multiplier:.2f}x, Tickets={self.position_tickets}"
            )
            
            return True
            
        except Exception as e:
            logger.error(f"{self.pair_name}: Entry execution failed: {e}")
            return False
    
    def execute_exit(self, reason: str, metrics: SpreadMetrics) -> bool:
        """Close all positions"""
        try:
            success = True
            
            for ticket in self.position_tickets:
                if not self.mt5.close_position(ticket):
                    success = False
            
            # Log trade
            if self.entry_time:
                trade_log = TradeLog(
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    pair=self.pair_name,
                    action="EXIT",
                    signal=reason,
                    z_score=metrics.z_score,
                    hedge_ratio=0.0,
                    spread=metrics.spread,
                    half_life=metrics.half_life,
                    cointegration_p=metrics.cointegration_p,
                    correlation=metrics.correlation,
                    position_size=0.0,
                    tickets=self.position_tickets
                )
                
                self._log_trade(trade_log)
            
            logger.info(
                f"{self.pair_name} EXIT ({reason}): Z={metrics.z_score:.2f}, "
                f"Tickets={self.position_tickets}"
            )
            
            # Reset state
            self.position_open = False
            self.position_tickets = []
            self.entry_z = 0.0
            self.entry_time = None
            
            return success
            
        except Exception as e:
            logger.error(f"{self.pair_name}: Exit execution failed: {e}")
            return False
    
    def _log_trade(self, trade_log: TradeLog):
        """Write trade log to JSON file"""
        try:
            log_file = "trades.jsonl"
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(asdict(trade_log)) + '\n')
        except Exception as e:
            logger.error(f"Failed to write trade log: {e}")
    
    def on_tick(self, bars_a: pd.DataFrame, bars_b: pd.DataFrame):
        """
        Process new tick data.
        Called on every new candle.
        """
        try:
            if len(bars_a) < 50 or len(bars_b) < 50:
                return
            
            # Update OLS hedge ratio
            self.update_ols_hedge_ratio(bars_a, bars_b)
            
            # Get current prices
            price_a = bars_a['close'].iloc[-1]
            price_b = bars_b['close'].iloc[-1]
            
            # Get hedge ratio
            hedge_ratio = self.get_hedge_ratio(price_a, price_b)
            
            # Calculate spread
            spread = self.spread_calc.calculate_spread(price_a, price_b, hedge_ratio)
            
            # Update metrics
            metrics = self.spread_calc.update(spread, price_a, price_b)
            
            # Check execution delay guard
            if not self.check_execution_delay_guard(bars_a, bars_b):
                return
            
            # Check filters
            filters_pass, filter_reason = self.check_filters(metrics)
            
            if not filters_pass:
                logger.debug(f"{self.pair_name}: Filters failed: {filter_reason}")
                
                # If position open and filters fail, consider exit
                if self.position_open:
                    logger.warning(f"{self.pair_name}: Closing position due to filter failure")
                    self.execute_exit(f"FILTER_FAIL: {filter_reason}", metrics)
                
                return
            
            # Check slippage
            if ENABLE_SLIPPAGE_PROTECTION and self.slippage_protector:
                spread_a = self.mt5.get_current_spread_pips(self.symbol_a)
                spread_b = self.mt5.get_current_spread_pips(self.symbol_b)
                
                if not self.slippage_protector.should_trade(
                    self.symbol_a, bars_a, spread_a, MAX_SLIPPAGE_PIPS
                ):
                    return
                
                if not self.slippage_protector.should_trade(
                    self.symbol_b, bars_b, spread_b, MAX_SLIPPAGE_PIPS
                ):
                    return
            
            # Trading logic
            z = metrics.z_score
            z_entry = self.params['z_entry']
            z_exit = self.params['z_exit']
            z_stop = self.params['z_stop']
            
            if not self.position_open:
                # Entry signals
                if z >= z_entry:
                    # SHORT spread (sell A, buy B)
                    self.execute_entry('SHORT', metrics, bars_a, bars_b)
                
                elif z <= -z_entry:
                    # LONG spread (buy A, sell B)
                    self.execute_entry('LONG', metrics, bars_a, bars_b)
            
            else:
                # Exit signals
                # Mean reversion exit
                if abs(z) <= z_exit:
                    self.execute_exit('MEAN_REVERSION', metrics)
                
                # Stop loss
                elif abs(z) >= z_stop:
                    self.execute_exit('STOP_LOSS', metrics)
                
                # Reversal exit (Z-score crosses zero from entry side)
                elif (self.entry_z > 0 and z < 0) or (self.entry_z < 0 and z > 0):
                    self.execute_exit('REVERSAL', metrics)
            
        except Exception as e:
            logger.error(f"{self.pair_name}: Tick processing failed: {e}")

# ============================================================================
# PORTFOLIO RISK MANAGER
# ============================================================================

class PortfolioRiskManager:
    """
    Manage portfolio-level risk:
    - Total risk exposure
    - Number of concurrent pairs
    """
    
    def __init__(self):
        self.active_pairs = set()
    
    def can_open_position(self, pair_name: str) -> Tuple[bool, str]:
        """Check if new position can be opened"""
        # Check max concurrent pairs
        if len(self.active_pairs) >= MAX_CONCURRENT_PAIRS:
            return False, f"Max concurrent pairs ({MAX_CONCURRENT_PAIRS}) reached"
        
        # Check total portfolio risk
        # (Simplified: assume each pair uses ACCOUNT_RISK_PER_PAIR)
        total_risk = len(self.active_pairs) * ACCOUNT_RISK_PER_PAIR
        
        if total_risk + ACCOUNT_RISK_PER_PAIR > MAX_PORTFOLIO_RISK:
            return False, f"Portfolio risk limit ({MAX_PORTFOLIO_RISK*100}%) would be exceeded"
        
        return True, "OK"
    
    def register_position(self, pair_name: str):
        """Register new position"""
        self.active_pairs.add(pair_name)
        logger.info(f"Portfolio: {len(self.active_pairs)} active pairs")
    
    def unregister_position(self, pair_name: str):
        """Unregister closed position"""
        self.active_pairs.discard(pair_name)
        logger.info(f"Portfolio: {len(self.active_pairs)} active pairs")

# ============================================================================
# STRATEGY RUNNER (Single Process)
# ============================================================================

class StrategyRunner:
    """
    Run multiple pairs strategies in a single process.
    Monitors candles and triggers strategy updates.
    """
    
    def __init__(self, timeframe: int, pairs_config: Dict, pairs_params: Dict, 
                 pairs_enabled: Dict):
        self.timeframe = timeframe
        self.pairs_config = pairs_config
        self.pairs_params = pairs_params
        self.pairs_enabled = pairs_enabled
        
        self.mt5 = MT5Manager()
        self.candle_watcher = CandleWatcher()
        self.risk_manager = PortfolioRiskManager()
        
        self.strategies = {}
        
        # Timeframe name
        if timeframe == mt5.TIMEFRAME_M15:
            self.tf_name = "15M"
        elif timeframe == mt5.TIMEFRAME_H1:
            self.tf_name = "1H"
        else:
            self.tf_name = str(timeframe)
    
    def initialize(self) -> bool:
        """Initialize MT5 and strategies"""
        if not self.mt5.initialize():
            return False
        
        # Create strategies
        for pair_name, (symbol_a, symbol_b, _) in self.pairs_config.items():
            if not self.pairs_enabled.get(pair_name, False):
                continue
            
            params = self.pairs_params[pair_name]
            
            strategy = PairsTradingStrategy(
                pair_name=pair_name,
                symbol_a=symbol_a,
                symbol_b=symbol_b,
                params=params,
                mt5_manager=self.mt5
            )
            
            self.strategies[pair_name] = strategy
            
            logger.info(f"Strategy loaded: {pair_name} ({self.tf_name})")
        
        return True
    
    def run(self):
        """Main loop"""
        logger.info(f"Strategy runner started: {self.tf_name}, {len(self.strategies)} pairs")
        
        while True:
            try:
                for pair_name, strategy in self.strategies.items():
                    # Check for new candle
                    if not self.candle_watcher.is_new_candle(strategy.symbol_a, self.timeframe):
                        continue
                    
                    # Fetch bars
                    bars_a = self.mt5.get_bars(strategy.symbol_a, self.timeframe, 200)
                    bars_b = self.mt5.get_bars(strategy.symbol_b, self.timeframe, 200)
                    
                    if bars_a is None or bars_b is None:
                        logger.warning(f"{pair_name}: Failed to fetch bars")
                        continue
                    
                    # Check portfolio risk before entry
                    if not strategy.position_open:
                        can_open, reason = self.risk_manager.can_open_position(pair_name)
                        if not can_open:
                            logger.debug(f"{pair_name}: Cannot open position: {reason}")
                            continue
                    
                    # Process tick
                    was_open = strategy.position_open
                    strategy.on_tick(bars_a, bars_b)
                    
                    # Update risk manager
                    if not was_open and strategy.position_open:
                        self.risk_manager.register_position(pair_name)
                    elif was_open and not strategy.position_open:
                        self.risk_manager.unregister_position(pair_name)
                
                # Sleep
                time.sleep(1)
                
            except KeyboardInterrupt:
                logger.info("Shutdown signal received")
                break
            
            except Exception as e:
                logger.error(f"Runner loop error: {e}")
                time.sleep(5)
        
        self.shutdown()
    
    def shutdown(self):
        """Cleanup"""
        logger.info("Shutting down strategy runner")
        self.mt5.shutdown()

# ============================================================================
# MULTI-PROCESS COORDINATOR
# ============================================================================

def run_15m_process():
    """Process for 15M timeframe"""
    runner = StrategyRunner(
        timeframe=mt5.TIMEFRAME_M15,
        pairs_config=PAIRS_15M_CONFIG,
        pairs_params=PAIRS_15M_PARAMS,
        pairs_enabled=PAIRS_15M_ENABLED
    )
    
    if runner.initialize():
        runner.run()

def run_1h_process():
    """Process for 1H timeframe"""
    runner = StrategyRunner(
        timeframe=mt5.TIMEFRAME_H1,
        pairs_config=PAIRS_1H_CONFIG,
        pairs_params=PAIRS_1H_PARAMS,
        pairs_enabled=PAIRS_1H_ENABLED
    )
    
    if runner.initialize():
        runner.run()


# ============================================================================
# TRIAD STRATEGY (3-Asset Triangular Arbitrage)
# ============================================================================

class TriadStrategy:
    """
    Triangular arbitrage strategy for 3-asset cycles.
    Example: EUR/USD, GBP/USD, EUR/GBP
    
    Detects mispricing in triangular relationships:
    EUR/USD * GBP/USD^-1 should equal EUR/GBP
    
    Features:
    - Real-time triangular spread calculation
    - Transaction cost modeling
    - Atomic 3-leg execution
    - Latency-aware entry (only trade if spread > threshold)
    """
    
    def __init__(self, triad_name: str, symbols: Tuple[str, str, str], 
                 params: Dict, mt5_manager: MT5Manager):
        self.triad_name = triad_name
        self.symbol_1, self.symbol_2, self.symbol_3 = symbols
        self.params = params
        self.mt5 = mt5_manager
        
        self.position_open = False
        self.position_tickets = []
        self.entry_time = None
        
        # Spread history for filtering
        self.spread_history = deque(maxlen=100)
        
        logger.info(f"Triad strategy initialized: {triad_name}")
    
    def calculate_triangular_spread(self, price_1: float, price_2: float, 
                                   price_3: float) -> float:
        """
        Calculate triangular arbitrage spread.
        
        Theoretical relationship:
        price_1 / price_2 = price_3
        
        Spread = (price_1 / price_2) - price_3
        
        Positive spread: price_3 is undervalued (buy 3, sell 1, buy 2)
        Negative spread: price_3 is overvalued (sell 3, buy 1, sell 2)
        """
        try:
            synthetic_price = price_1 / price_2
            spread = synthetic_price - price_3
            
            # Normalize to basis points
            spread_bps = (spread / price_3) * 10000
            
            return spread_bps
            
        except Exception as e:
            logger.error(f"Triangular spread calculation failed: {e}")
            return 0.0
    
    def estimate_transaction_costs(self) -> float:
        """
        Estimate total transaction costs for round-trip trade.
        Returns cost in basis points.
        """
        try:
            # Get spreads
            spread_1 = self.mt5.get_current_spread_pips(self.symbol_1)
            spread_2 = self.mt5.get_current_spread_pips(self.symbol_2)
            spread_3 = self.mt5.get_current_spread_pips(self.symbol_3)
            
            # Get point values
            point_1 = self.mt5.get_symbol_info(self.symbol_1).point
            point_2 = self.mt5.get_symbol_info(self.symbol_2).point
            point_3 = self.mt5.get_symbol_info(self.symbol_3).point
            
            # Convert to basis points (approximate)
            cost_1 = spread_1 * 10 * point_1 * 10000
            cost_2 = spread_2 * 10 * point_2 * 10000
            cost_3 = spread_3 * 10 * point_3 * 10000
            
            total_cost = cost_1 + cost_2 + cost_3
            
            return total_cost
            
        except Exception as e:
            logger.error(f"Transaction cost estimation failed: {e}")
            return 999.0  # High value to prevent trading
    
    def execute_entry(self, signal: str, spread_bps: float, 
                     prices: Tuple[float, float, float]) -> bool:
        """
        Execute 3-leg entry atomically.
        
        signal: 'LONG' (buy 3, sell 1, buy 2) or 'SHORT' (sell 3, buy 1, sell 2)
        """
        try:
            # Calculate position size
            balance = self.mt5.get_account_balance()
            risk_per_leg = balance * ACCOUNT_RISK_PER_PAIR / 3.0
            
            # Calculate lot sizes (simplified: equal risk per leg)
            sl_pips = 20  # Fixed SL for triad
            
            lot_1 = self.mt5.calculate_lot_size(self.symbol_1, risk_per_leg, sl_pips)
            lot_2 = self.mt5.calculate_lot_size(self.symbol_2, risk_per_leg, sl_pips)
            lot_3 = self.mt5.calculate_lot_size(self.symbol_3, risk_per_leg, sl_pips)
            
            # Determine order types
            if signal == 'LONG':
                type_1 = mt5.ORDER_TYPE_SELL
                type_2 = mt5.ORDER_TYPE_BUY
                type_3 = mt5.ORDER_TYPE_BUY
            else:  # SHORT
                type_1 = mt5.ORDER_TYPE_BUY
                type_2 = mt5.ORDER_TYPE_SELL
                type_3 = mt5.ORDER_TYPE_SELL
            
            # Execute orders sequentially with rollback
            tickets = []
            
            ticket_1 = self.mt5.send_order(
                self.symbol_1, type_1, lot_1,
                comment=f"{self.triad_name}_{signal}_1"
            )
            
            if ticket_1 is None:
                logger.error(f"{self.triad_name}: Failed to execute leg 1")
                return False
            
            tickets.append(ticket_1)
            
            ticket_2 = self.mt5.send_order(
                self.symbol_2, type_2, lot_2,
                comment=f"{self.triad_name}_{signal}_2"
            )
            
            if ticket_2 is None:
                logger.error(f"{self.triad_name}: Failed to execute leg 2, rolling back")
                self.mt5.close_position(ticket_1)
                return False
            
            tickets.append(ticket_2)
            
            ticket_3 = self.mt5.send_order(
                self.symbol_3, type_3, lot_3,
                comment=f"{self.triad_name}_{signal}_3"
            )
            
            if ticket_3 is None:
                logger.error(f"{self.triad_name}: Failed to execute leg 3, rolling back")
                self.mt5.close_position(ticket_1)
                self.mt5.close_position(ticket_2)
                return False
            
            tickets.append(ticket_3)
            
            # Success
            self.position_open = True
            self.position_tickets = tickets
            self.entry_time = datetime.now(timezone.utc)
            
            logger.info(
                f"{self.triad_name} ENTRY {signal}: Spread={spread_bps:.2f}bps, "
                f"Tickets={tickets}"
            )
            
            return True
            
        except Exception as e:
            logger.error(f"{self.triad_name}: Entry execution failed: {e}")
            return False
    
    def execute_exit(self, reason: str) -> bool:
        """Close all 3 legs"""
        try:
            success = True
            
            for ticket in self.position_tickets:
                if not self.mt5.close_position(ticket):
                    success = False
            
            logger.info(
                f"{self.triad_name} EXIT ({reason}): Tickets={self.position_tickets}"
            )
            
            # Reset state
            self.position_open = False
            self.position_tickets = []
            self.entry_time = None
            
            return success
            
        except Exception as e:
            logger.error(f"{self.triad_name}: Exit execution failed: {e}")
            return False
    
    def on_tick(self):
        """Process new tick data"""
        try:
            # Get current prices
            price_1 = self.mt5.get_current_price(self.symbol_1)
            price_2 = self.mt5.get_current_price(self.symbol_2)
            price_3 = self.mt5.get_current_price(self.symbol_3)
            
            if price_1 is None or price_2 is None or price_3 is None:
                return
            
            # Calculate spread
            spread_bps = self.calculate_triangular_spread(price_1, price_2, price_3)
            self.spread_history.append(spread_bps)
            
            # Estimate transaction costs
            tx_cost = self.estimate_transaction_costs()
            
            # Entry threshold (must exceed transaction costs + profit margin)
            entry_threshold = self.params['entry_threshold_bps']
            effective_threshold = max(entry_threshold, tx_cost * 1.5)
            
            if not self.position_open:
                # Entry signals
                if spread_bps >= effective_threshold:
                    # LONG signal (buy 3, sell 1, buy 2)
                    self.execute_entry('LONG', spread_bps, (price_1, price_2, price_3))
                
                elif spread_bps <= -effective_threshold:
                    # SHORT signal (sell 3, buy 1, sell 2)
                    self.execute_entry('SHORT', spread_bps, (price_1, price_2, price_3))
            
            else:
                # Exit signals
                exit_threshold = self.params['exit_threshold_bps']
                
                # Mean reversion exit
                if abs(spread_bps) <= exit_threshold:
                    self.execute_exit('MEAN_REVERSION')
                
                # Time-based exit (prevent holding too long)
                elif self.entry_time:
                    hold_time = (datetime.now(timezone.utc) - self.entry_time).total_seconds()
                    max_hold = self.params.get('max_hold_seconds', 300)
                    
                    if hold_time > max_hold:
                        self.execute_exit('TIME_LIMIT')
            
        except Exception as e:
            logger.error(f"{self.triad_name}: Tick processing failed: {e}")

# ============================================================================
# TRIAD RUNNER
# ============================================================================

class TriadRunner:
    """Run triad strategies"""
    
    def __init__(self, triads_config: Dict, triads_params: Dict, triads_enabled: Dict):
        self.triads_config = triads_config
        self.triads_params = triads_params
        self.triads_enabled = triads_enabled
        
        self.mt5 = MT5Manager()
        self.strategies = {}
    
    def initialize(self) -> bool:
        """Initialize MT5 and strategies"""
        if not self.mt5.initialize():
            return False
        
        # Create strategies
        for triad_name, symbols in self.triads_config.items():
            if not self.triads_enabled.get(triad_name, False):
                continue
            
            params = self.triads_params[triad_name]
            
            strategy = TriadStrategy(
                triad_name=triad_name,
                symbols=symbols,
                params=params,
                mt5_manager=self.mt5
            )
            
            self.strategies[triad_name] = strategy
            
            logger.info(f"Triad strategy loaded: {triad_name}")
        
        return True
    
    def run(self):
        """Main loop"""
        logger.info(f"Triad runner started: {len(self.strategies)} triads")
        
        while True:
            try:
                for strategy in self.strategies.values():
                    strategy.on_tick()
                
                # Sleep (triads need faster polling)
                time.sleep(0.5)
                
            except KeyboardInterrupt:
                logger.info("Shutdown signal received")
                break
            
            except Exception as e:
                logger.error(f"Triad runner loop error: {e}")
                time.sleep(5)
        
        self.shutdown()
    
    def shutdown(self):
        """Cleanup"""
        logger.info("Shutting down triad runner")
        self.mt5.shutdown()

def run_triad_process():
    """Process for triad strategies"""
    runner = TriadRunner(
        triads_config=TRIADS_CONFIG,
        triads_params=TRIADS_PARAMS,
        triads_enabled=TRIADS_ENABLED
    )
    
    if runner.initialize():
        runner.run()

# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

def main():
    """
    Main entry point.
    Spawns separate processes for:
    - 15M pairs
    - 1H pairs
    - Triads
    """
        # Connect to MT5 first
    required_symbols = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "NZDUSD", 
                       "USDCHF", "USDCAD", "EURGBP", "EURJPY"]
    
    try:
        mt5_conn = connect_mt5(symbols=required_symbols)
    except RuntimeError as e:
        logger.error(f"Failed to connect to MT5: {e}")
        return
    
    logger.info("=" * 80)
    logger.info("Statistical Arbitrage Execution Bot v2.0")
    logger.info("=" * 80)
    logger.info(f"Max Portfolio Risk: {MAX_PORTFOLIO_RISK*100}%")
    logger.info(f"Max Concurrent Pairs: {MAX_CONCURRENT_PAIRS}")
    logger.info(f"Kalman Filter: {'ENABLED' if USE_KALMAN_HEDGE_RATIO else 'DISABLED'}")
    logger.info(f"Slippage Protection: {'ENABLED' if ENABLE_SLIPPAGE_PROTECTION else 'DISABLED'}")
    logger.info(f"Position Scaling: {'ENABLED' if ENABLE_POSITION_SCALING else 'DISABLED'}")
    logger.info("=" * 80)
    
    processes = []
    
    # Start 15M process
    if any(PAIRS_15M_ENABLED.values()):
        p_15m = multiprocessing.Process(target=run_15m_process, name="15M_Pairs")
        p_15m.start()
        processes.append(p_15m)
        logger.info("Started 15M pairs process")
    
    # Start 1H process
    if any(PAIRS_1H_ENABLED.values()):
        p_1h = multiprocessing.Process(target=run_1h_process, name="1H_Pairs")
        p_1h.start()
        processes.append(p_1h)
        logger.info("Started 1H pairs process")
    
    # Start triad process
    if any(TRIADS_ENABLED.values()):
        p_triad = multiprocessing.Process(target=run_triad_process, name="Triads")
        p_triad.start()
        processes.append(p_triad)
        logger.info("Started triad process")
    
    if not processes:
        logger.error("No strategies enabled. Exiting.")
        return
    
    logger.info(f"All processes started. Running {len(processes)} strategy groups.")
    
    # Monitor processes
    try:
        for p in processes:
            p.join()
    except KeyboardInterrupt:
        logger.info("Shutdown signal received. Terminating processes...")
        for p in processes:
            p.terminate()
            p.join(timeout=5)
        logger.info("All processes terminated.")
    finally:
        mt5_conn.disconnect()
        logger.info("MT5 disconnected.")


if __name__ == "__main__":
    main()
