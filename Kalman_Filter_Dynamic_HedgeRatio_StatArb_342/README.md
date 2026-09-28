# Pairs Trading Adaptive Kalman Filter Dynamic Hedge Ratio Engine (Module 342)

> **Category:** Statistical Arbitrage & Pairs Trading Bot  
> **Target Asset / Timeframe:** Forex Currency Pairs / Multi-Timeframe  
> **Execution Engine:** MetaTrader 5 (MT5) / Python API  

---

## 1. Strategy Overview
Advanced pairs trading bot utilizing an online Adaptive Kalman Filter to dynamically estimate the time-varying hedge ratio (beta) between cointegrated pairs.

## 2. Mathematical & Technical Foundation
Instead of static historical beta, the Kalman Filter updates the hedge ratio beta_t on every new bar via state-space recursions: beta_t = beta_{t-1} + K_t * (y_t - x_t * beta_{t-1}). Generates the true stationary spread.

## 3. Entry & Exit Rules
ENTRY: Z-Score of dynamic Kalman spread reaches +/- 2.0.
EXIT: Reversion to mean (Z = 0.0).

## 4. Risk Management & Position Sizing
Dynamic hedge ratio continuously adjusts leg sizing to preserve true dollar neutrality.

## 5. File Architecture
StatArb342.py.

---
*Security Note: All API keys, passwords, and sensitive credentials have been fully sanitized and externalized to environment variables (`MT5_LOGIN`, `MT5_PASSWORD`, `OPENROUTER_API_KEY`).*
