# StatArb 342 (Kalman Pairs) Historical Backtesting Suite

> **Category:** Statistical Arbitrage & Pairs Trading Bot  
> **Target Asset / Timeframe:** Forex Currency Pairs / Historical Data  
> **Execution Engine:** MetaTrader 5 (MT5) / Python API  

---

## 1. Strategy Overview
Event-driven backtesting engine for the 2-asset Kalman Filter dynamic hedge ratio pairs trading strategy (Module 342).

## 2. Mathematical & Technical Foundation
Simulates historical bar-by-bar execution, Kalman filter state updates, spread calculation, Z-score triggers, and transaction costs.

## 3. Entry & Exit Rules
Historical trade execution simulation with full trade history logging to backtest_trade_history.csv.

## 4. Risk Management & Position Sizing
Generates multi-timeframe journal CSVs (1M, 5M, 15M, 1H, 4H, 1D, master) and statarb_results.csv.

## 5. File Architecture
Backtester.py, StatArb342.py, statarb_memory.json, backtest_trade_history.csv, statarb_results.csv.

---
*Security Note: All API keys, passwords, and sensitive credentials have been fully sanitized and externalized to environment variables (`MT5_LOGIN`, `MT5_PASSWORD`, `OPENROUTER_API_KEY`).*
