# Multi-Pair Spread Z-Score Real-Time Execution Engine v2

> **Category:** Statistical Arbitrage & Pairs Trading Bot  
> **Target Asset / Timeframe:** Forex Currency Pairs / Multi-Timeframe  
> **Execution Engine:** MetaTrader 5 (MT5) / Python API  

---

## 1. Strategy Overview
Refined statistical arbitrage live trading bot featuring dynamic hedge ratio updates, active spread slippage protection, and automated trade journaling.

## 2. Mathematical & Technical Foundation
Monitors multi-pair price streams in real-time on MetaTrader 5, calculating continuous Z-Score deviations with adaptive lookback windows.

## 3. Entry & Exit Rules
Mean reversion entry at +/- 2.0 Z-Score; exit at 0.0 Z-Score or +/- 3.5 SL.

## 4. Risk Management & Position Sizing
Spread guardrails aborting order entry if live bid-ask spread exceeds threshold.

## 5. File Architecture
stat_arb_bot.py.

---
*Security Note: All API keys, passwords, and sensitive credentials have been fully sanitized and externalized to environment variables (`MT5_LOGIN`, `MT5_PASSWORD`, `OPENROUTER_API_KEY`).*
