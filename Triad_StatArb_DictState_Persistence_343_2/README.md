# Triad Statistical Arbitrage with Dictionary State Persistence (Module 343-2)

> **Category:** Statistical Arbitrage & Pairs Trading Bot  
> **Target Asset / Timeframe:** Forex Currency Triads / Multi-Timeframe  
> **Execution Engine:** MetaTrader 5 (MT5) / Python API  

---

## 1. Strategy Overview
Triad statistical arbitrage engine utilizing dictionary-based persistent state management to track multi-leg trade lifecycles across terminal restarts.

## 2. Mathematical & Technical Foundation
Maintains persistent state dictionaries mapping multi-ticket triad positions across MT5 restarts, tracking individual leg fills, PnL, and trailing exits.

## 3. Entry & Exit Rules
Triad entry on 3-asset Z-score deviation; atomic multi-ticket closing on mean reversion.

## 4. Risk Management & Position Sizing
Comprehensive position recovery avoiding orphaned leg exposure.

## 5. File Architecture
StatArb343.py.

---
*Security Note: All API keys, passwords, and sensitive credentials have been fully sanitized and externalized to environment variables (`MT5_LOGIN`, `MT5_PASSWORD`, `OPENROUTER_API_KEY`).*
