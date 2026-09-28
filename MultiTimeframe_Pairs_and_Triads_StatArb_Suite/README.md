# Multi-Timeframe Pairs & Triads Statistical Arbitrage Master Suite

> **Category:** Statistical Arbitrage & Pairs Trading Bot  
> **Target Asset / Timeframe:** Multi-Asset Currency Pairs & Triads / 1M, 5M, 15M, 1H, 4H, 1D  
> **Execution Engine:** MetaTrader 5 (MT5) / Python API  

---

## 1. Strategy Overview
Comprehensive quantitative statistical arbitrage master suite featuring simultaneous execution of 2-asset pair trading (Module A) and 3-asset synthetic triad trading (Module B) across multiple timeframes.

## 2. Mathematical & Technical Foundation
Module A monitors 8 cointegrated currency pairs across 5M, 15M, and 1H candles with calibrated hedge ratios.
Module B monitors synthetic 3-currency triads on daily candles with multi-dimensional cointegration vectors.
Includes progressive code revisions (StatArb.py, StatArb2.py, StatArb3.py, StatArb32.py, StatArb33.py, StatArb34.py, StatArb341.py) documenting algorithmic evolution.

## 3. Entry & Exit Rules
ENTRY: 2-asset or 3-asset Z-Score reaches +/- 2.0.
EXIT: Z-Score reverts to 0.0 (mean reversion) or touches +/- 3.5 SL.

## 4. Risk Management & Position Sizing
Multi-timeframe journaling across 1m, 5m, 15m, 1h, 4h, 1d, and master CSVs; persistent memory engine in statarb_memory.json.

## 5. File Architecture
StatArb.py through StatArb341.py (strategy evolution scripts), multi-timeframe journal CSVs, statarb_memory.json.

---
*Security Note: All API keys, passwords, and sensitive credentials have been fully sanitized and externalized to environment variables (`MT5_LOGIN`, `MT5_PASSWORD`, `OPENROUTER_API_KEY`).*
