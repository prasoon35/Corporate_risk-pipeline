# Corporate Credit Risk, FO–GL Reconciliation & Control Engine

[![Live Tableau Dashboard](https://img.shields.io/badge/Tableau_Public-Live_Dashboard-E97627?style=for-the-badge&logo=tableau&logoColor=white)](https://public.tableau.com/app/profile/prasoon.verma7092/viz/CorporateCreditExposureControlEngine/ExecutiveCreditControlSummary)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Pandas & NumPy](https://img.shields.io/badge/Pandas_%7C_NumPy-Data_%26_Risk_Pipeline-150458?style=for-the-badge)

A 4-stage **Middle Office Risk Reporting, Data Quality, and Credit Control pipeline** built in Python and visualized in Tableau Public. It validates corporate financial filings, calculates internal credit ratings and risk-adjusted credit limits, reconciles Front Office (FO) vs. General Ledger (GL) exposures, and exports a 5-table Star Schema for executive and exception reporting.

**[View Live Dashboard on Tableau Public](https://public.tableau.com/app/profile/prasoon.verma7092/viz/CorporateCreditExposureControlEngine/ExecutiveCreditControlSummary)**

---

## Pipeline Architecture

```text
Raw Financials (5,000 rows -> 3,575 unique facility-quarters)
       │
       ▼
[Stage 1: stage1_dq_controls.py]     Deduplicates keys & flags accounting breaks (2,835 DQ tickets)
       │
       ▼
[Stage 2: stage2_credit_engine.py]   Computes Altman Z''-Score, AAA–CCC ratings & limits (50% haircut on quarantined rows)
       │
       ▼
[Stage 3: stage3_recon_controls.py]  Reconciles FO vs. GL books, flags limit breaches & assigns SLA owners (1,104 tickets)
       │
       ▼
[Stage 4: stage4_tableau_export.py]  Exports Star Schema CSVs & Q4-2024 summary text to Tableau Public
```

---

## Dataset

* **Input File (`Corporate_Financial_Risk_Assessment_Data.csv`):** `5,000` quarterly corporate financial records spanning **2,489 companies**, **6 industry sectors** (*Energy, Finance, Healthcare, Manufacturing, Retail, Technology*), and **40 quarters (`2015-Q1` – `2024-Q4`)**, deduplicated to **3,575 unique `(Company_ID, Date)` facility-quarters**.
* **Columns Included:** Balance sheet and income statement items (`Total_Assets`, `Total_Liabilities`, `Current_Assets`, `Current_Liabilities`, `Revenue`, `Operating_Income`, `Net_Income`), financial ratios (`Debt_Equity_Ratio`, `Working_Capital_Ratio`, `Return_on_Assets`), macroeconomic indicators (`Interest_Rate`, `GDP_Growth_Rate`, `Inflation_Rate`, `Volatility_Index`), and ground-truth distress labels (`Financial_Risk_Label`).
* **Control & Reconciliation Scenarios:** Stage 1 checks accounting integrity rules (`Current_Liabilities > Total_Liabilities`, `Net_Income > Revenue`, duplicate keys, and ratio outliers). Stage 3 simulates paired FO and GL exposure books (`seed=42`) with valuation variances (`RECON-01`), missing GL entries (`RECON-02`), and orphan GL entries (`RECON-03`).

---

## Key Results

### Full Dataset (`3,575` Facility-Quarters | `2015-Q1` – `2024-Q4`)

| Stage | Metric | Result | Notes |
| :--- | :--- | :--- | :--- |
| **Stage 1: Data Quality** | DQ Exceptions Logged | **2,835** | Duplicate keys (`DQ-01`), liability breaks (`DQ-03`), income breaks (`DQ-04`), outliers (`DQ-06`). |
| **Stage 2: Credit Engine** | Total Approved Limits | **$144.32B** | Tiered by `AAA`–`CCC` rating; `QUARANTINED` borrowers receive a 50% limit haircut. |
| **Stage 2: Backtesting** | High-Risk Capture | **82.09% recall** | Checked against `Financial_Risk_Label` (`86.80%` overall accuracy; `472 / 575` distressed rows caught). |
| **Stage 3: FO–GL Recon** | Clean Match Rate | **92.76%** | `3,316 / 3,575` matched within `$1,000` tolerance (`$82.97B` FO vs. `$82.77B` GL); `259` breaks logged. |
| **Stage 3: Limit Control** | Control Exceptions | **1,104** | `540` `RED` hard breaches (`$1.63B` historical excess), `305` `AMBER` warnings, and `259` recon breaks. |
| **Stage 4: BI Export** | Unified Exception Log | **3,939 rows** | Combines Stage 1 DQ (`2,835`) and Stage 3 Recon/Limit (`1,104`) tickets into `fact_all_exceptions.csv`. |

### Latest Reporting Quarter (`Q4-2024` / `2024-12-31`)
* **Exposure & Utilization:** **$2.19B** reconciled exposure (`max(FO_Exposure, GL_Exposure)`) across **88** active facilities against **$3.78B** in approved limits (**57.95%** utilization).
* **Reconciliation & Limit Breaches:** **89.77%** FO–GL clean match rate (`9` open breaks totaling **$125.35M** gross variance) and **11** `RED` hard limit breaches (**$42.50M** excess).
* **Top Breach Example (`C4436`):** Flagged in Stage 1 (`QUARANTINED`) for an accounting break, given a **50% limit haircut** in Stage 2, and surfaced in Stage 3 as the #1 hard breach (**124.93%** utilization, **$13.51M** excess).

---

## Repository Structure & Quickstart

```text
corporate-credit-control-engine/
├── data/
│   ├── raw/              # Corporate_Financial_Risk_Assessment_Data.csv
│   ├── processed/        # Stage 1–3 cleaned tables & exception logs
│   └── tableau_export/   # Stage 4 Star Schema CSVs (fact & dim tables)
├── src/
│   ├── stage1_dq_controls.py
│   ├── stage2_credit_engine.py
│   ├── stage3_recon_controls.py
│   └── stage4_tableau_export.py
└── README.md
```

```bash
git clone [https://github.com/prasoon35/corporate-credit-control-engine.git](https://github.com/prasoon35/corporate-credit-control-engine.git)
cd corporate-credit-control-engine
pip install pandas numpy

python src/stage1_dq_controls.py
python src/stage2_credit_engine.py
python src/stage3_recon_controls.py
python src/stage4_tableau_export.py
```
