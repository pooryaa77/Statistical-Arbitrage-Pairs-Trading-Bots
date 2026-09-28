# Pairs Trading Adaptive Kalman Spread Engine

> **Category:** Statistical Arbitrage & Pairs Trading Bot  
> **Target Asset / Timeframe:** Forex Currency Pairs / Multi-Timeframe  
> **Execution Engine:** MetaTrader 5 (MT5) / Python API  

---

## 1. Strategy Overview
Dedicated 2-asset pairs trading engine using Kalman Filter state tracking to generate real-time synthetic spreads and Z-score triggers.

## 2. Mathematical & Technical Foundation
Online Kalman Filter tracks measurement and process noise to isolate the stationary residual spread between pair legs.

## 3. Entry & Exit Rules
Z-score mean reversion execution on MT5.

## 4. Risk Management & Position Sizing
Hedge ratio delta-neutral position sizing.

## 5. File Architecture
StatArb342.py.

---
*Security Note: All API keys, passwords, and sensitive credentials have been fully sanitized and externalized to environment variables (`MT5_LOGIN`, `MT5_PASSWORD`, `OPENROUTER_API_KEY`).*
