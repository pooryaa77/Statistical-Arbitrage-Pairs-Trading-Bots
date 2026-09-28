# Triad Statistical Arbitrage Simulation & Forward-Test Engine (Module 343-4)

> **Category:** Statistical Arbitrage & Pairs Trading Bot  
> **Target Asset / Timeframe:** Forex Currency Triads / Live Forward Simulation  
> **Execution Engine:** MetaTrader 5 (MT5) / Python API  

---

## 1. Strategy Overview
Triad statistical arbitrage forward-testing framework configured with live order placement disabled for paper trading and real-time execution validation.

## 2. Mathematical & Technical Foundation
Simulates multi-leg triad executions in real-time, logging synthetic spreads, theoretical fills, spread costs, and theoretical PnL without risking capital.

## 3. Entry & Exit Rules
Simulated Z-score entry and exit logging.

## 4. Risk Management & Position Sizing
Used for live out-of-sample forward-testing of triad cointegration models.

## 5. File Architecture
StatArb343.py.

---
*Security Note: All API keys, passwords, and sensitive credentials have been fully sanitized and externalized to environment variables (`MT5_LOGIN`, `MT5_PASSWORD`, `OPENROUTER_API_KEY`).*
