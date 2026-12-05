# Automated Corporate Credit Risk, FO–GL Reconciliation & Control Engine

[![Live Tableau Dashboard](https://img.shields.io/badge/Tableau_Public-Live_Interactive_Risk_Pack-E97627?style=for-the-badge&logo=tableau&logoColor=white)](https://public.tableau.com/app/profile/prasoon.verma7092/viz/CorporateCreditExposureControlEngine/ExecutiveCreditControlSummary)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Pandas & NumPy](https://img.shields.io/badge/Pandas_%7C_NumPy-Data_%26_Risk_Pipeline-150458?style=for-the-badge)

An end-to-end **Middle Office Risk Reporting, Data Quality, and Credit Control pipeline** built in Python and visualized in Tableau Public. The system ingests corporate financial filings, enforces accounting integrity checks, sizes risk-tiered credit limits via Altman $Z''$-Score modeling, reconciles Front Office (FO) vs. General Ledger (GL) exposures, and exports an ERM-aligned Star Schema with automated executive commentary.

**[Launch Live Interactive Risk Pack on Tableau Public](https://public.tableau.com/app/profile/prasoon.verma7092/viz/CorporateCreditExposureControlEngine/ExecutiveCreditControlSummary)**

---

## Architecture & End-to-End Automation

```text
  Raw Corporate Financials (5,000 filings -> 3,575 unique facility-quarters)
                                    │
                                    ▼
  ┌───────────────────────────────────────────────────────────────────┐
  │ STAGE 1: Data Quality & Accounting Controls (stage1_dq_controls)  │
  │ • Deduplicates (Company_ID, Date) keys & audits accounting rules  │
  │ • Flags Current > Total Liabilities, Net Income > Revenue, etc.   │
  │ • Output: clean_financials.csv & dq_exception_log.csv (2,835)     │
  └─────────────────────────────────┬─────────────────────────────────┘
                                    │
                                    ▼
  ┌───────────────────────────────────────────────────────────────────┐
  │ STAGE 2: Credit Scoring & Limit Engine (stage2_credit_engine)     │
  │ • Computes Non-Manufacturing Altman Z''-Score & 0–100 Risk Score  │
  │ • Maps AAA–CCC ratings, Watchlist status & $144.32B limits        │
  │ • Automatically applies 50% limit haircut to QUARANTINED records  │
  └─────────────────────────────────┬─────────────────────────────────┘
                                    │
                                    ▼
  ┌───────────────────────────────────────────────────────────────────┐
  │ STAGE 3: FO vs. GL Recon & Limit Controls (stage3_recon_controls) │
  │ • Reconciles FO vs. GL books ($1,000 tolerance -> 92.76% match)   │
  │ • Enforces Conservative Exposure = max(FO_Exposure, GL_Exposure)  │
  │ • Logs 1,104 breaks & RAG limit breaches with SLA escalation      │
  └─────────────────────────────────┬─────────────────────────────────┘
                                    │
                                    ▼
  ┌───────────────────────────────────────────────────────────────────┐
  │ STAGE 4: Tableau Star Schema & NLG Export (stage4_tableau_export) │
  │ • Exports fact_credit_exposures, fact_all_exceptions & dim tables │
  │ • Auto-generates What / Why / Action executive commentary banner  │
  └─────────────────────────────────┬─────────────────────────────────┘
                                    │
                                    ▼
       Tableau Public 2-Dashboard Risk Pack (Executive + Governance)
```

**How Automation Is Enforced:**
* **Quarantine-to-Haircut Propagation:** Stage 1 accounting violations (`QUARANTINED`) automatically trigger a **50% credit limit haircut** in Stage 2 without manual overrides.
* **Prudent Exposure & RAG Monitoring:** Conservative exposure ($\max(\text{FO}, \text{GL})$), `GREEN` / `AMBER` / `RED` threshold checks, owner routing (`Middle Office`, `Product Control`, `Credit Risk Coverage`), and SLA escalations execute deterministically across all 3,575 facilities.
* **Automated Narrative Generation (NLG):** Stage 4 dynamically extracts utilization rates, match rates, and top single-name breaches to populate plain-English executive commentary inside Tableau.

---

## Dataset & Synthetic Control Design

* **Source Data (`Corporate_Financial_Risk_Assessment_Data.csv`):** `5,000` quarterly corporate financial records spanning **2,489 unique companies**, **6 industry sectors** (*Energy, Finance, Healthcare, Manufacturing, Retail, Technology*), and **40 quarters (`2015-Q1` – `2024-Q4`)**, deduplicated to **3,575 unique `(Company_ID, Date)` facility-quarters**.
* **Schema Coverage:** Balance sheet & income statement figures (`Total_Assets`, `Total_Liabilities`, `Current_Assets`, `Current_Liabilities`, `Revenue`, `Operating_Income`, `Net_Income`), leverage/profitability ratios (`Debt_Equity_Ratio`, `Working_Capital_Ratio`, `Return_on_Assets`), macroeconomic indicators (`Interest_Rate`, `GDP_Growth_Rate`, `Inflation_Rate`, `Volatility_Index`), and ground-truth distress labels (`Financial_Risk_Label`).
* **Injected Control Breaks:** Because public datasets lack internal banking ledger breaks, Stage 1 audits embedded accounting anomalies (`Current_Liabilities > Total_Liabilities`, `Net_Income > Revenue`, duplicate keys) and Stage 3 simulates paired FO vs. GL facility books (`seed=42`) with valuation variances (`RECON-01`), unposted GL trades (`RECON-02`), and orphan GL entries (`RECON-03`).

---

## Key Control & Portfolio Outcomes

### Full-Dataset Pipeline Execution (`3,575` Facility-Quarters)

| Stage | Metric | Outcome | Control Significance |
| :--- | :--- | :--- | :--- |
| **Stage 1: Data Quality** | DQ Exceptions Logged | **2,835 tickets** | Isolated duplicate keys (`DQ-01`), liability hierarchy breaks (`DQ-03`), income anomalies (`DQ-04`), and outliers (`DQ-06`). |
| **Stage 2: Credit Engine** | Total Approved Limits | **$144.32B** | Risk-tiered limits (`AAA`–`CCC`) with automatic 50% haircuts on `QUARANTINED` filings. |
| **Stage 2: Backtesting** | Distress Recall / Accuracy | **82.09%** / **86.80%** | Validated transparent ratio rules against `Financial_Risk_Label` (`472 / 575` high-risk records captured). |
| **Stage 3: FO–GL Recon** | Clean Match Rate | **92.76%** (`3,316` / `3,575`) | Reconciled **$82.97B** FO vs. **$82.77B** GL (`$196.77M` net variance); flagged `259` breaks (`154` valuation, `58` missing GL, `47` orphan GL). |
| **Stage 3: Limit Control** | Control Exceptions Logged | **1,104 tickets** | Tracked `540` `RED` hard breaches (`$1.63B` historical excess), `305` `AMBER` early warnings, and `259` recon breaks. |
| **Stage 4: BI Star Schema** | Unified Exception Log | **3,939 rows** | Merged Stage 1 DQ (`2,835`) and Stage 3 Recon/Limit (`1,104`) logs with decision triggers into `fact_all_exceptions.csv`. |

### Latest Reporting Quarter Snapshot (`Q4-2024` / `2024-12-31`)
* **Exposure & Utilization:** **$2.19B** reconciled exposure across **88** active facilities against **$3.78B** approved limits (**57.95%** utilization), led by Retail (`$675.6M`).
* **Reconciliation & Limit Alerts:** **89.77%** clean match rate (`9` open breaks totaling **$125.35M** gross variance) and **11** `RED` hard limit breaches (**$42.50M** excess).
* **Single-Name Control Case Study (`C4436`):** An Energy borrower flagged in Stage 1 (`QUARANTINED`) received an automatic **50% limit haircut** in Stage 2, surfacing in Stage 3 as the #1 hard breach (**124.93%** utilization, **$13.51M** excess) with an automated drawdown freeze trigger.

---

## Interactive BI Risk Pack (Tableau Public)

Built on a 5-table Star Schema (`fact_credit_exposures`, `fact_all_exceptions`, `dim_company`, `dim_date`, `executive_commentary`) structured around Enterprise Risk Management (ERM) reporting standards:

1. **Dashboard 1 — `Executive Credit & Control Summary`:** Point-in-time `Q4-2024` KPI strip, automated 3-part commentary (*What / Why / Action*), sector exposure bars vs. approved limit reference lines, `AAA`–`CCC` watchlist distribution, Top-10 Hard Breaches table, and a 40-quarter dual-axis risk trend.
2. **Dashboard 2 — `Exception & Escalation Log`:** Interactive queue of all `3,939` exceptions filterable by quarter, accountable owner (`Credit Risk Coverage`, `Finance Data Governance`, `Product Control`, `Middle Office`), severity, SLA aging (`Days_Open`), and operational decision triggers.

---

## Repository Structure & Quickstart

```text
corporate-credit-control-engine/
├── data/
│   ├── raw/              # Corporate_Financial_Risk_Assessment_Data.csv
│   ├── processed/        # Stage 1–3 cleaned datasets & exception logs
│   └── tableau_export/   # Stage 4 Star Schema CSVs & executive commentary
├── src/
│   ├── stage1_dq_controls.py
│   ├── stage2_credit_engine.py
│   ├── stage3_recon_controls.py
│   ├── stage4_tableau_export.py
│   └── run_pipeline.py   # End-to-end batch orchestrator
└── README.md
```

```bash
git clone [https://github.com/prasoon35/corporate-credit-control-engine.git](https://github.com/prasoon35/corporate-credit-control-engine.git)
cd corporate-credit-control-engine
pip install pandas numpy

# Run full 4-stage batch pipeline (or execute stage1–stage4 scripts sequentially)
python src/run_pipeline.py
```
