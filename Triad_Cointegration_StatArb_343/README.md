# Triad 3-Asset Synthetic Cointegration Arbitrage Engine (Module 343)

> **Category:** Statistical Arbitrage & Pairs Trading Bot  
> **Target Asset / Timeframe:** Forex Currency Triads / Daily & Multi-Timeframe  
> **Execution Engine:** MetaTrader 5 (MT5) / Python API  

---

## 1. Strategy Overview
Synthetic triangular statistical arbitrage engine modeling cointegration between 1 anomaly currency pair and 2 anchor currency pairs (e.g. JPY Triad: CADJPY vs EURJPY/AUDJPY).

## 2. Mathematical & Technical Foundation
Formulates a 3-way synthetic cointegration spread: Spread = Anomaly - (hr_ab * Anchor1) - (hr_ac * Anchor2). Calculates rolling Z-score across the synthetic basket.

## 3. Entry & Exit Rules
ENTRY: Basket entered when Z-score deviates by 2.0 standard deviations.
EXIT: Mean reversion at Z = 0.0 or structural stop at Z = 3.5.

## 4. Risk Management & Position Sizing
Multi-leg balanced lot sizing ensuring delta neutrality across the synthetic currency basket.

## 5. File Architecture
StatArb343.py.

---
*Security Note: All API keys, passwords, and sensitive credentials have been fully sanitized and externalized to environment variables (`MT5_LOGIN`, `MT5_PASSWORD`, `OPENROUTER_API_KEY`).*
