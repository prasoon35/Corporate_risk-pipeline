import os
import pandas as pd
import numpy as np

PROCESSED_DIR = os.path.join("data", "processed")
EXPORT_DIR = os.path.join("data", "tableau_export")
os.makedirs(EXPORT_DIR, exist_ok=True)

RECON_IN_PATH = os.path.join(PROCESSED_DIR, "reconciled_credit_exposures.csv")
DQ_EXC_IN_PATH = os.path.join(PROCESSED_DIR, "dq_exception_log.csv")
CTRL_EXC_IN_PATH = os.path.join(PROCESSED_DIR, "control_exception_log.csv")


def build_tableau_star_schema():
    df = pd.read_csv(RECON_IN_PATH)
    dq_exc = pd.read_csv(DQ_EXC_IN_PATH)
    ctrl_exc = pd.read_csv(CTRL_EXC_IN_PATH)

    # ERM Component #3 (Rule of 5 to 10): Rank breaches per reporting quarter
    df["Quarterly_Breach_Rank"] = (
        df.groupby("Date")["Breach_Amount"]
        .rank(method="first", ascending=False)
        .astype(int)
    )
    df["Is_Top_10_Breach"] = (df["Breach_Amount"] > 0) & (df["Quarterly_Breach_Rank"] <= 10)

    # ERM Component #5 (Leading Indicator Flag): Early warning before default/hard breach
    df["Leading_Risk_Signal"] = np.where(
        (df["Limit_RAG_Status"] == "AMBER") | (df["Watchlist_Status"] == "WATCHLIST"),
        "EARLY_WARNING",
        np.where(
            (df["Limit_RAG_Status"] == "RED") | (df["Watchlist_Status"] == "RESTRICTED"),
            "ACTIVE_BREACH_OR_RESTRICTED",
            "STABLE",
        ),
    )

    # 1. Fact Table 1: Credit Exposures & Controls
    fact_cols = [
        "Facility_ID", "Company_ID", "Date", "Industry_Sector",
        "Total_Assets", "Total_Liabilities", "Book_Equity", "Revenue", "Operating_Income", "Net_Income",
        "Debt_Equity_Ratio", "ROA_Clean", "Current_Ratio_Clean", "Operating_Margin",
        "Altman_Z_Score", "Credit_Score", "Internal_Rating", "Rating_Grade",
        "Watchlist_Status", "Leading_Risk_Signal", "DQ_Status", "Financial_Risk_Label",
        "Approved_Credit_Limit", "FO_Exposure", "GL_Exposure",
        "Recon_Variance", "Abs_Recon_Variance", "Recon_Status",
        "Reconciled_Exposure", "Limit_Utilization_Pct", "Breach_Amount",
        "Limit_RAG_Status", "Quarterly_Breach_Rank", "Is_Top_10_Breach",
        "Interest_Rate", "GDP_Growth_Rate", "Inflation_Rate", "Volatility_Index",
    ]
    fact_exposures = df[fact_cols].copy()

    # 2. Fact Table 2: Unified Governance Exception Log (with ERM #6 Owner, #7 Status, #10 Triggers)
    dq_norm = pd.DataFrame({
        "Exception_ID": dq_exc["Exception_ID"],
        "Control_Layer": "Stage 1: Data Quality",
        "Exception_Category": "Accounting / Key Integrity",
        "Rule_ID": dq_exc["Rule_ID"],
        "Rule_Name": dq_exc["Rule_Name"],
        "Severity": dq_exc["Severity"],
        "Company_ID": dq_exc["Company_ID"],
        "Facility_ID": "N/A",
        "Date": dq_exc["Date"],
        "Industry_Sector": dq_exc["Industry_Sector"],
        "Dollar_Impact": 0.0,
        "Assigned_Owner": "Finance Data Governance",
        "Days_Open": np.where(dq_exc["Severity"] == "HIGH", 6, 3),
        "Remediation_Status": np.where(dq_exc["Severity"] == "HIGH", "ESCALATED", "OPEN"),
        "Decision_Trigger_Action": np.where(
            dq_exc["Severity"] == "HIGH",
            "50% Limit Haircut applied; escalate to Controller if open > 5 days",
            "Log warning; verify source filing before quarter close",
        ),
        "Details": dq_exc["Details"],
    })

    trigger_map = {
        "LIM-01": "Hard freeze on new drawdowns; escalate to Credit Risk Committee within 24h",
        "LIM-02": "Place on Weekly Credit Watch; require Coverage Officer sign-off for increases",
        "RECON-02": "Urgent Middle Office posting required before daily SLA cutoff",
        "RECON-01": "Product Control valuation true-up required within 3 business days",
        "RECON-03": "Product Control to clear stale GL journal entry before month-end close",
    }

    ctrl_norm = pd.DataFrame({
        "Exception_ID": ctrl_exc["Control_Exception_ID"],
        "Control_Layer": "Stage 3: Recon & Limit Controls",
        "Exception_Category": ctrl_exc["Exception_Category"],
        "Rule_ID": ctrl_exc["Rule_ID"],
        "Rule_Name": ctrl_exc["Rule_Name"],
        "Severity": ctrl_exc["Severity"],
        "Company_ID": ctrl_exc["Company_ID"],
        "Facility_ID": ctrl_exc["Facility_ID"],
        "Date": ctrl_exc["Date"],
        "Industry_Sector": ctrl_exc["Industry_Sector"],
        "Dollar_Impact": ctrl_exc["Dollar_Impact"],
        "Assigned_Owner": ctrl_exc["Assigned_Owner"],
        "Days_Open": ctrl_exc["Days_Open"],
        "Remediation_Status": ctrl_exc["Remediation_Status"],
        "Decision_Trigger_Action": ctrl_exc["Rule_ID"].map(trigger_map),
        "Details": ctrl_exc["Details"],
    })

    fact_all_exceptions = pd.concat([dq_norm, ctrl_norm], ignore_index=True)

    # 3. Dimension Tables
    df_sorted = df.sort_values("Date")
    dim_company = (
        df_sorted.groupby("Company_ID", as_index=False)
        .agg(
            Latest_Sector=("Industry_Sector", "last"),
            Latest_Rating=("Internal_Rating", "last"),
            Latest_Rating_Grade=("Rating_Grade", "last"),
            Latest_Watchlist=("Watchlist_Status", "last"),
            Quarters_Reported=("Date", "count"),
        )
    )

    dates = sorted(df["Date"].unique())
    latest_date = max(dates)
    dt_parsed = pd.to_datetime(dates)
    dim_date = pd.DataFrame({
        "Date": dates,
        "Year": dt_parsed.year,
        "Quarter": "Q" + dt_parsed.quarter.astype(str),
        "Quarter_Label": dt_parsed.year.astype(str) + "-Q" + dt_parsed.quarter.astype(str),
        "Is_Latest_Quarter": [d == latest_date for d in dates],
    })

    # 4. ERM Component #9 (Simple Executive Language: What / Why / Action)
    lat = df[df["Date"] == latest_date]
    lat_exp = lat["Reconciled_Exposure"].sum()
    lat_lim = lat["Approved_Credit_Limit"].sum()
    lat_match_rate = (lat["Recon_Status"] == "CLEAN_MATCH").mean() * 100
    lat_breaks = (lat["Recon_Status"] != "CLEAN_MATCH").sum()
    lat_var_abs = lat["Abs_Recon_Variance"].sum()
    lat_red = lat[lat["Limit_RAG_Status"] == "RED"]
    lat_amber = lat[lat["Limit_RAG_Status"] == "AMBER"]
    worst = lat.sort_values("Breach_Amount", ascending=False).iloc[0]

    bullets = [
        {
            "Section": "1. WHAT IS HAPPENING",
            "Headline": f"Q4-2024 Reconciled Exposure is ${lat_exp / 1e9:.2f}B across {len(lat)} active facilities ({(lat_exp / lat_lim) * 100:.1f}% limit utilization), with a {lat_match_rate:.2f}% FO-vs-GL clean match rate.",
        },
        {
            "Section": "2. WHY IT MATTERS",
            "Headline": f"{len(lat_red)} facilities breached hard credit limits (${lat_red['Breach_Amount'].sum() / 1e6:.2f}M excess, led by {worst['Company_ID']} at {worst['Limit_Utilization_Pct']:.1f}% utilization after a 50% DQ haircut) and {lat_breaks} recon breaks total ${lat_var_abs / 1e6:.2f}M in gross variance.",
        },
        {
            "Section": "3. WHAT ACTIONS ARE REQUIRED",
            "Headline": f"Credit Risk Coverage to enforce drawdown freezes on all {len(lat_red)} RED accounts and monitor {len(lat_amber)} AMBER early-warning borrowers; Product Control & Middle Office to clear {lat_breaks} open breaks before SLA cutoff.",
        },
    ]
    comm_df = pd.DataFrame(bullets)
    comm_df["Reporting_Date"] = latest_date
    comm_df["Full_Banner_Text"] = " | ".join([f"{b['Section']}: {b['Headline']}" for b in bullets])

    # Export all Star Schema files
    fact_exposures.to_csv(os.path.join(EXPORT_DIR, "fact_credit_exposures.csv"), index=False)
    fact_all_exceptions.to_csv(os.path.join(EXPORT_DIR, "fact_all_exceptions.csv"), index=False)
    dim_company.to_csv(os.path.join(EXPORT_DIR, "dim_company.csv"), index=False)
    dim_date.to_csv(os.path.join(EXPORT_DIR, "dim_date.csv"), index=False)
    comm_df.to_csv(os.path.join(EXPORT_DIR, "executive_commentary.csv"), index=False)

    print("=== STAGE 4: ERM-ALIGNED TABLEAU STAR SCHEMA EXPORT ===")
    print(f"Exported to             : {EXPORT_DIR}")
    print(f"fact_credit_exposures   : {len(fact_exposures):,} rows")
    print(f"fact_all_exceptions     : {len(fact_all_exceptions):,} rows\n")
    for b in bullets:
        print(f"  * {b['Section']}: {b['Headline']}")


if __name__ == "__main__":
    build_tableau_star_schema()