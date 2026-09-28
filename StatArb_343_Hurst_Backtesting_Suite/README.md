# StatArb 343 Hurst Regime Filter Backtesting Suite

> **Category:** Statistical Arbitrage & Pairs Trading Bot  
> **Target Asset / Timeframe:** Forex Currency Triads / Historical Data  
> **Execution Engine:** MetaTrader 5 (MT5) / Python API  

---

## 1. Strategy Overview
Historical backtesting suite evaluating the performance enhancement of Hurst Exponent mean-reversion filtering on Triad arbitrage.

## 2. Mathematical & Technical Foundation
Compares triad performance with and without the Hurst Exponent regime filter, demonstrating significant reduction in maximum drawdown.

## 3. Entry & Exit Rules
Filtered entries on H < 0.45 regime validation.

## 4. Risk Management & Position Sizing
Sharpe ratio, profit factor, and drawdown metrics exported to CSV.

## 5. File Architecture
Backtester.py, StatArb343.py, backtest_trade_history.csv, statarb_results.csv.

---
*Security Note: All API keys, passwords, and sensitive credentials have been fully sanitized and externalized to environment variables (`MT5_LOGIN`, `MT5_PASSWORD`, `OPENROUTER_API_KEY`).*
