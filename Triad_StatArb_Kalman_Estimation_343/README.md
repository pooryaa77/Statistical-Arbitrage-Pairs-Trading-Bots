# Triad Statistical Arbitrage with Kalman State Estimation

> **Category:** Statistical Arbitrage & Pairs Trading Bot  
> **Target Asset / Timeframe:** Forex Currency Triads / Multi-Timeframe  
> **Execution Engine:** MetaTrader 5 (MT5) / Python API  

---

## 1. Strategy Overview
Triad statistical arbitrage engine utilizing Kalman filtering across all 3 asset legs to smooth noise and track dynamic multi-dimensional beta vectors.

## 2. Mathematical & Technical Foundation
Applies state-space filtering across the 3 currency legs to filter tick noise and dynamically estimate dual hedge ratios (hr_ab, hr_ac).

## 3. Entry & Exit Rules
Enters basket when filtered Z-score reaches statistical anomaly thresholds.

## 4. Risk Management & Position Sizing
Adaptive hedge ratios dynamically recalibrated on every bar.

## 5. File Architecture
StatArb343.py.

---
*Security Note: All API keys, passwords, and sensitive credentials have been fully sanitized and externalized to environment variables (`MT5_LOGIN`, `MT5_PASSWORD`, `OPENROUTER_API_KEY`).*
