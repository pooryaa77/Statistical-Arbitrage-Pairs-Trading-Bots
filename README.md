# Quantitative Statistical Arbitrage & Multi-Asset Pairs Trading Systems

[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12-3776AB.svg?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![MetaTrader 5](https://img.shields.io/badge/Platform-MetaTrader%205-FF8000.svg?style=flat&logo=metatrader&logoColor=white)](https://www.metatrader5.com/)
[![Strategy](https://img.shields.io/badge/Strategy-Statistical%20Arbitrage-blueviolet.svg?style=flat)](https://en.wikipedia.org/wiki/Statistical_arbitrage)
[![Math](https://img.shields.io/badge/Mathematics-Kalman%20%7C%20Cointegration%20%7C%20Hurst-brightgreen.svg?style=flat)](https://en.wikipedia.org/wiki/Cointegration)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> **Enterprise-grade quantitative statistical arbitrage suite executing market-neutral 2-asset pairs trading and 3-asset synthetic triad cointegration with online Kalman Filter dynamic hedge ratio estimation, Hurst Exponent mean-reversion filtering, and automated MetaTrader 5 multi-leg execution.**

---

## 📌 Executive Summary

Statistical Arbitrage (StatArb) is a market-neutral quantitative trading strategy that exploits temporary pricing dislocations between historically correlated and cointegrated financial assets. 

This repository contains a comprehensive suite of production-tested statistical arbitrage engines and event-driven historical backtesters developed for global foreign exchange (Forex) pairs and synthetic cross-rate currency triads. The systems dynamically track equilibrium spreads, filter out regime shifts using fractal mathematics, and execute synchronized multi-ticket orders via the MetaTrader 5 API.

---

## 🏛️ Quantitative & Mathematical Foundations

```mermaid
flowchart TD
    subgraph Market_Feeds ["Live Tick & Candle Ingestion"]
        M1["Leg 1 Price Feed (e.g. CADJPY)"]
        M2["Leg 2 Price Feed (e.g. EURJPY)"]
        M3["Leg 3 Price Feed (e.g. AUDJPY)"]
    end

    subgraph Quantitative_Core ["Quantitative Modeling & Estimation Engine"]
        KF["Adaptive Kalman Filter (Dynamic Beta Estimation)"]
        SYN["Synthetic Spread Construction"]
        HE["Hurst Exponent Regime Filter (H < 0.45)"]
        ZS["Rolling Z-Score Normalization"]
    end

    subgraph Decision_Engine ["Statistical Decision Engine"]
        G1{"Hurst Filter: H < 0.45?"}
        G2{"|Z-Score| >= 2.0?"}
        G3{"Z-Score == 0.0 (TP) or |Z| >= 3.5 (SL)?"}
    end

    subgraph Order_Execution ["Multi-Leg Execution Engine"]
        LS["Delta-Neutral Lot Sizing Engine"]
        SF["Spread & Slippage Guardrail Filter"]
        MT["Atomic MetaTrader 5 Multi-Ticket Dispatcher"]
        DS["Dictionary State Persistence Engine (JSON)"]
    end

    M1 --> KF
    M2 --> KF
    M3 --> SYN
    KF --> SYN
    SYN --> HE
    SYN --> ZS

    HE --> G1
    ZS --> G2
    ZS --> G3

    G1 -->|Yes: Mean-Reverting| G2
    G1 -->|No: Trending/Random Walk| BL[Block Trade]
    G2 -->|Yes: Statistical Anomaly| LS
    G3 -->|Yes: Mean Reversion / Stop| MT

    LS --> SF
    SF --> MT
    MT <--> DS
```

### 1. Cointegration & Stationarity Testing
Assets that are non-stationary in price levels ($I(1)$) can form a stationary linear combination ($I(0)$). The Engle-Granger two-step method tests for cointegration by evaluating the residuals of the spread:
$$\text{Spread}_t = Y_t - \beta X_t$$
When the residuals pass the Augmented Dickey-Fuller (ADF) test, the spread exhibits stationary mean-reverting properties.

### 2. Adaptive Kalman Filter Dynamic Hedge Ratio ($\beta_t$)
Rather than relying on static historical regression (OLS) which lags real-time market shifts, **Module 342** implements a recursive **Adaptive Kalman Filter** state-space model:
- **Observation Equation:**
  $$y_t = \beta_t x_t + \epsilon_t, \quad \epsilon_t \sim \mathcal{N}(0, R_t)$$
- **State Transition Equation:**
  $$\beta_t = \beta_{t-1} + \eta_t, \quad \eta_t \sim \mathcal{N}(0, Q_t)$$
The Kalman Filter continuously adapts the hedge ratio $\beta_t$ on every new bar, ensuring true continuous dollar neutrality.

### 3. Triad 3-Asset Synthetic Arbitrage (Module 343)
Standard pairs trading is susceptible to unilateral currency shocks. **Module 343** expands pairs trading into **3-asset synthetic triads** (1 anomaly currency pair vs. 2 anchor currency pairs):
$$\text{Spread}_t = \text{Leg}_A - (\beta_{AB} \cdot \text{Leg}_B) - (\beta_{AC} \cdot \text{Leg}_C)$$
*Example:* In the **JPY Triad**, `CADJPY` (anomaly) is hedged against `EURJPY` ($\beta_{AB} = 0.54$) and `AUDJPY` ($\beta_{AC} = 0.728$), capturing isolated multi-currency synthetic pricing dislocations.

### 4. Hurst Exponent ($H$) Regime Gate
To prevent entering trades during structural cointegration breakdowns (where the spread diverges permanently), **Module 343-3** computes the **Hurst Exponent**:
- **$H < 0.5$ (Anti-Persistent / Mean-Reverting):** Spread displays strong tendency to revert to equilibrium. Trading is permitted ($H < 0.45$).
- **$H \approx 0.5$ (Random Walk / Brownian Motion):** Spread has no memory; trading is paused.
- **$H > 0.5$ (Persistent / Trending):** Spread is trending away; trading is strictly forbidden.

### 5. Rolling Z-Score Execution Logic
The raw synthetic spread is normalized into a dimensionless Z-Score over a rolling lookback window ($\mu, \sigma$):
$$Z_t = \frac{\text{Spread}_t - \mu_{\text{lookback}}}{\sigma_{\text{lookback}}}$$
- **Entry Threshold ($|Z_t| \ge 2.0$):** 
  - If $Z_t \le -2.0$: Buy Leg 1, Sell Leg 2 (and Leg 3 for triads).
  - If $Z_t \ge +2.0$: Sell Leg 1, Buy Leg 2 (and Leg 3 for triads).
- **Take Profit ($Z_t = 0.0$):** Spread returns to equilibrium mean (full profit realization).
- **Stop Loss ($|Z_t| \ge 3.5$):** Structural regime breakdown; immediate emergency liquidation.

---

## 📂 Repository Directory Catalog

This repository is organized into 16 production modules comprising live execution engines, triad coordinators, and event-driven backtesting suites:

| Directory | Architecture / Module | Mathematical Core | Target Timeframes / Assets |
| :--- | :--- | :--- | :--- |
| **`MultiPair_Cointegration_ZScore_StatArb_v1/`** | Multi-Pair StatArb Bot v1 | Cointegration, Rolling Z-Score | 15M, 1H / Forex Pairs |
| **`MultiPair_Spread_ZScore_LiveTrader_v2/`** | Multi-Pair Real-Time Engine v2 | Dynamic Spreads, Slippage Guard | Multi-TF / Forex Pairs |
| **`MultiPair_StatArb_Execution_Engine_v3/`** | Decoupled Modular Engine v3 | Dedicated MT5 Connector | Multi-TF / Forex Pairs |
| **`MultiTimeframe_Pairs_and_Triads_StatArb_Suite/`** | Master Multi-Timeframe Suite | 2-Asset & 3-Asset Synthetic Triads | 1M, 5M, 15M, 1H, 4H, 1D |
| **`Kalman_Filter_Dynamic_HedgeRatio_StatArb_342/`** | Module 342 Pairs Engine | Online Kalman Filter ($\beta_t$) | Forex Pairs (CADJPY/NZDJPY) |
| **`Pairs_Trading_Kalman_Spread_Engine/`** | Standalone Kalman Pairs Trader | Adaptive Kalman State Space | Forex Pairs |
| **`Triad_Cointegration_StatArb_343/`** | Module 343 Triad Arbitrage | 3-Way Synthetic Cointegration | Daily & 1H / Currency Triads |
| **`Triad_StatArb_DictState_Persistence_343_2/`** | Module 343-2 Persistent State | Dictionary Multi-Leg State | JPY / USD / CHF Triads |
| **`Triad_StatArb_Hurst_Regime_Filter_343_3/`** | Module 343-3 Regime-Gated | Hurst Exponent ($H < 0.45$) Gate | Currency Triads |
| **`Triad_StatArb_Simulation_ForwardTest_343_4/`** | Module 343-4 Forward Simulator | Paper Trading / Live Simulation | Real-Time Forward Testing |
| **`Triad_StatArb_Kalman_Estimation_343/`** | 3-Leg Kalman Triad Engine | Multi-Dimensional Kalman Vector | Currency Triads |
| **`StatArb_342_Kalman_Historical_Backtester/`** | Backtesting Suite for 342 | Event-Driven Kalman Backtest | Historical Tick & Bar Data |
| **`StatArb_343_Triad_Historical_Backtester/`** | Backtesting Suite for 343 | Event-Driven Triad Backtest | Historical Multi-Asset Data |
| **`StatArb_343_v2_Backtesting_Suite/`** | Backtesting Suite for 343-2 | State Restoration Simulator | Historical Data |
| **`StatArb_343_Hurst_Backtesting_Suite/`** | Backtesting Suite for 343-3 | Hurst Filter Comparative Analysis | Historical Data |
| **`StatArb_343_v4_Backtesting_Suite/`** | Backtesting Suite for 343-4 | Long-Term Multi-Year Backtest | Historical Data |

*Each folder contains its own self-contained [`strategy_explanation.txt`](./Triad_StatArb_Hurst_Regime_Filter_343_3/strategy_explanation.txt) and [`README.md`](./Triad_StatArb_Hurst_Regime_Filter_343_3/README.md) detailing parameter schemas and script functions.*

---

## 🛡️ Risk Management & Execution Guardrails

- **Atomic Multi-Leg Execution:** When entering a pairs or triad trade, all legs are submitted with millisecond synchronization. If any leg fails to execute, existing fills are immediately closed to prevent unhedged directional exposure.
- **Maximum Bid-Ask Spread Filter:** Live spreads are validated against `MAX_SPREAD_PIPS` (default: 6.0 pips). Entries are aborted during illiquid roll-over periods or high-impact economic news releases.
- **Max Lot Size Caps:** Hard limits (`MAX_LOTS = 5.0`) prevent runaway compounding or oversized orders.
- **Persistent State Serialization:** Active positions and entry tickets are recorded in persistent JSON and dictionary state files, enabling instantaneous position recovery following unexpected terminal disconnects.
- **Sanitized Secrets:** No account credentials or broker passwords exist in the source code; all values are resolved at runtime via environment variables.

---

## 🚀 Getting Started

### 1. Prerequisites
- Python 3.10, 3.11, or 3.12
- MetaTrader 5 Terminal (Desktop installed on Windows)
- Supported MetaTrader 5 Broker Account (Demo or Live)

### 2. Installation

Clone the repository and install required packages:
```bash
git clone https://github.com/pooryaa77/Statistical-Arbitrage-Pairs-Trading-Bots.git
cd Statistical-Arbitrage-Pairs-Trading-Bots
pip install -r requirements.txt
```

### 3. Environment Configuration

Copy the template configuration file:
```bash
cp .env.example .env
```

Edit `.env` with your MT5 broker credentials:
```ini
MT5_LOGIN=your_account_number
MT5_PASSWORD=your_account_password
MT5_SERVER=your_broker_server
MT5_PATH=C:\Program Files\MetaTrader 5\terminal64.exe

MAGIC_NUMBER=2026343
MAX_LOTS=5.0
MAX_SPREAD_PIPS=6.0
Z_ENTRY=2.0
Z_TP=0.0
Z_SL=3.5
LOOKBACK_WINDOW=30
```

### 4. Running a Live Bot or Backtester

To launch the flagship **Triad Statistical Arbitrage Bot with Hurst Regime Filter**:
```bash
cd Triad_StatArb_Hurst_Regime_Filter_343_3
python StatArb343.py
```

To run the **Adaptive Kalman Filter Pairs Trading Bot**:
```bash
cd Kalman_Filter_Dynamic_HedgeRatio_StatArb_342
python StatArb342.py
```

To run an **Event-Driven Historical Backtest**:
```bash
cd StatArb_343_Triad_Historical_Backtester
python Backtester.py
```

---

## 🛠️ Technology Stack

- **Execution Platform:** MetaTrader 5 Python API
- **Time Series & Mathematical Modeling:** NumPy, Pandas, SciPy, Statsmodels
- **State-Space Filtering:** PyKalman (Adaptive Kalman Filters)
- **Data Visualization & Export:** Matplotlib, OpenPyXL (Excel Trade Logging)
- **Environment Management:** Python-Dotenv

---

## 📄 License & Disclaimer

Distributed under the **MIT License**. See `LICENSE` for more information.

> [!WARNING]
> **Disclaimer:** This software is designed for quantitative research, backtesting, and portfolio demonstration. Statistical arbitrage and multi-leg derivative trading carry inherent market risks, including model risk, execution slippage, and cointegration breakdown risk. Thorough paper-trading and demo validation are strongly advised before deploying live capital.
