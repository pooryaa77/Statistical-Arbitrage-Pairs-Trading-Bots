# Multi-Pair Statistical Arbitrage Execution Engine v3

> **Category:** Statistical Arbitrage & Pairs Trading Bot  
> **Target Asset / Timeframe:** Forex Currency Pairs / Multi-Timeframe  
> **Execution Engine:** MetaTrader 5 (MT5) / Python API  

---

## 1. Strategy Overview
Modular production architecture decoupling the MT5 terminal connector from the statistical arbitrage strategy logic for high reliability.

## 2. Mathematical & Technical Foundation
mt5_connector.py handles robust session maintenance, symbol subscriptions, and order placement with automatic retry logic; stat_arb_bot_v2.py runs the core quantitative models.

## 3. Entry & Exit Rules
Simultaneous two-leg execution with fill verification on both legs.

## 4. Risk Management & Position Sizing
Automated atomic execution: if second leg fails to fill, first leg is immediately liquidated to avoid naked unhedged directional exposure.

## 5. File Architecture
mt5_connector.py (dedicated broker connector), stat_arb_bot_v2.py (stat-arb core logic).

---
*Security Note: All API keys, passwords, and sensitive credentials have been fully sanitized and externalized to environment variables (`MT5_LOGIN`, `MT5_PASSWORD`, `OPENROUTER_API_KEY`).*
