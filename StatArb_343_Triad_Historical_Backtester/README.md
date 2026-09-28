# StatArb 343 (Triad Cointegration) Historical Backtesting Suite

> **Category:** Statistical Arbitrage & Pairs Trading Bot  
> **Target Asset / Timeframe:** Forex Currency Triads / Historical Data  
> **Execution Engine:** MetaTrader 5 (MT5) / Python API  

---

## 1. Strategy Overview
Event-driven backtesting engine for the 3-asset synthetic cointegration Triad arbitrage strategy (Module 343).

## 2. Mathematical & Technical Foundation
Replays historical data across 3 cointegrated assets, computing 3-way synthetic spreads, Z-scores, and simulated multi-ticket fills.

## 3. Entry & Exit Rules
Simulates 3-leg entries and exits with slippage modeling.

## 4. Risk Management & Position Sizing
Full trade history exported to backtest_trade_history.csv and master journal.

## 5. File Architecture
Backtester.py, StatArb343.py, backtest_trade_history.csv, statarb_results.csv.

---
*Security Note: All API keys, passwords, and sensitive credentials have been fully sanitized and externalized to environment variables (`MT5_LOGIN`, `MT5_PASSWORD`, `OPENROUTER_API_KEY`).*
