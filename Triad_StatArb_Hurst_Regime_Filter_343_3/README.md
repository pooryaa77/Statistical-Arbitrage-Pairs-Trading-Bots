# Triad Statistical Arbitrage with Hurst Exponent Regime Filter (Module 343-3)

> **Category:** Statistical Arbitrage & Pairs Trading Bot  
> **Target Asset / Timeframe:** Forex Currency Triads / Multi-Timeframe  
> **Execution Engine:** MetaTrader 5 (MT5) / Python API  

---

## 1. Strategy Overview
Triad statistical arbitrage engine augmented with Hurst Exponent regime filtering to guarantee the synthetic spread is actively mean-reverting prior to order entry.

## 2. Mathematical & Technical Foundation
Calculates Hurst Exponent (H) on the synthetic 3-way spread. Trades are strictly conditioned on H < 0.45 (strong mean-reverting regime). If H >= 0.5 (random walk or trending spread), entries are blocked.

## 3. Entry & Exit Rules
ENTRY: Spread Z-score >= 2.0 AND Hurst Exponent < 0.45.
EXIT: Mean reversion at Z = 0.0.

## 4. Risk Management & Position Sizing
Hurst filtering eliminates entering diverging spreads during cointegration breakdowns.

## 5. File Architecture
StatArb343.py.

---
*Security Note: All API keys, passwords, and sensitive credentials have been fully sanitized and externalized to environment variables (`MT5_LOGIN`, `MT5_PASSWORD`, `OPENROUTER_API_KEY`).*
