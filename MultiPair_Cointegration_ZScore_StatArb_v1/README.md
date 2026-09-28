# Multi-Pair Cointegration & Z-Score Statistical Arbitrage Bot v1

> **Category:** Statistical Arbitrage & Pairs Trading Bot  
> **Target Asset / Timeframe:** Forex Currency Pairs / 15M & 1H Timeframes  
> **Execution Engine:** MetaTrader 5 (MT5) / Python API  

---

## 1. Strategy Overview
Baseline multi-pair statistical arbitrage trading engine executing mean-reversion trades across cointegrated currency pairs (e.g. CADJPY/NZDJPY, USDDKK/USDNOK, CADCHF/NZDCHF).

## 2. Mathematical & Technical Foundation
Calculates rolling spread: Spread = Leg1 - (hedge_ratio * Leg2). Computes rolling lookback mean and standard deviation to generate normalized Z-Score: Z = (Spread - mean) / stddev.

## 3. Entry & Exit Rules
ENTRY: |Z| >= 2.0 (Long Leg1 & Short Leg2 when Z <= -2.0; Short Leg1 & Long Leg2 when Z >= 2.0).
TAKE PROFIT: Z = 0.0 (full reversion to equilibrium mean).
STOP LOSS: |Z| >= 3.5 (structural cointegration breakdown).

## 4. Risk Management & Position Sizing
Equalized dollar risk per leg, maximum spread filter (6 pips), and max lot cap per trade.

## 5. File Architecture
StatArb.py, StatArb2.py, StatArb3.py.

---
*Security Note: All API keys, passwords, and sensitive credentials have been fully sanitized and externalized to environment variables (`MT5_LOGIN`, `MT5_PASSWORD`, `OPENROUTER_API_KEY`).*
