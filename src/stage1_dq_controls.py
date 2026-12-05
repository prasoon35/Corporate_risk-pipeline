import os
import pandas as pd
import numpy as np

RAW_PATH = os.path.join("data", "raw", "Corporate_Financial_Risk_Assessment_Data.csv")
PROCESSED_DIR = os.path.join("data", "processed")
os.makedirs(PROCESSED_DIR, exist_ok=True)


def run_dq_controls(raw_path: str):
    df = pd.read_csv(raw_path)
    exceptions = []

    def log_exceptions(sub_df, rule_id, rule_name, severity, detail_fn):
        for _, row in sub_df.iterrows():
            exceptions.append({
                "Company_ID": row["Company_ID"],
                "Date": row["Date"],
                "Industry_Sector": row["Industry_Sector"],
                "Rule_ID": rule_id,
                "Rule_Name": rule_name,
                "Severity": severity,
                "Details": detail_fn(row),
                "Status": "OPEN",
            })

    # DQ-01: Duplicate (Company_ID, Date) primary keys
    dups = df[df.duplicated(subset=["Company_ID", "Date"], keep="first")]
    log_exceptions(
        dups, "DQ-01", "Duplicate Reporting Key", "HIGH",
        lambda r: f"Duplicate submission for {r['Company_ID']} on {r['Date']}"
    )

    # Deduplicate to canonical records for accounting checks
    df_clean = df.drop_duplicates(subset=["Company_ID", "Date"], keep="first").copy()

    # DQ-02: Balance Sheet Solvency (Total_Liabilities > Total_Assets)
    insolvent = df_clean[df_clean["Total_Liabilities"] > df_clean["Total_Assets"]]
    log_exceptions(
        insolvent, "DQ-02", "Negative Book Equity", "CRITICAL",
        lambda r: f"Liabilities (${r['Total_Liabilities']:,.0f}) > Assets (${r['Total_Assets']:,.0f})"
    )

    # DQ-03: Liability Hierarchy (Current_Liabilities > Total_Liabilities)
    liab_break = df_clean[df_clean["Current_Liabilities"] > df_clean["Total_Liabilities"]]
    log_exceptions(
        liab_break, "DQ-03", "Liability Hierarchy Break", "HIGH",
        lambda r: f"Current Liab (${r['Current_Liabilities']:,.0f}) > Total Liab (${r['Total_Liabilities']:,.0f})"
    )

    # DQ-04: Income Statement Sanity (Net_Income > Revenue)
    inc_break = df_clean[df_clean["Net_Income"] > df_clean["Revenue"]]
    log_exceptions(
        inc_break, "DQ-04", "Net Income Exceeds Revenue", "MEDIUM",
        lambda r: f"Net Income (${r['Net_Income']:,.0f}) > Revenue (${r['Revenue']:,.0f})"
    )

    # DQ-05: Source Ratio Recalculation Check (Tolerance > 0.01)
    book_equity = df_clean["Total_Assets"] - df_clean["Total_Liabilities"]
    calc_de = df_clean["Total_Liabilities"] / book_equity
    calc_cr = df_clean["Current_Assets"] / df_clean["Current_Liabilities"]
    calc_roa = df_clean["Net_Income"] / df_clean["Total_Assets"]

    ratio_break = df_clean[
        (np.abs(df_clean["Debt_Equity_Ratio"] - calc_de) > 0.01) |
        (np.abs(df_clean["Working_Capital_Ratio"] - calc_cr) > 0.01) |
        (np.abs(df_clean["Return_on_Assets"] - calc_roa) > 0.01)
    ]
    log_exceptions(
        ratio_break, "DQ-05", "Ratio Recalculation Mismatch", "MEDIUM",
        lambda r: "Reported ratio differs from recalculated balance-sheet ratio by > 0.01"
    )

    # DQ-06: Extreme Ratio Outliers
    outliers = df_clean[
        (df_clean["Working_Capital_Ratio"] > 20.0) |
        (df_clean["Return_on_Assets"] < -0.25)
    ]
    log_exceptions(
        outliers, "DQ-06", "Extreme Ratio Outlier", "LOW",
        lambda r: f"Current Ratio={r['Working_Capital_Ratio']:.2f}, ROA={r['Return_on_Assets']:.4f}"
    )

    # Build Exception Log DataFrame
    exc_df = pd.DataFrame(exceptions)
    exc_df.insert(0, "Exception_ID", [f"DQ-EXC-{i:05d}" for i in range(1, len(exc_df) + 1)])

    # Tag each canonical row with its overall DQ_Status
    quarantined_keys = set(
        zip(
            exc_df[exc_df["Severity"].isin(["CRITICAL", "HIGH"])]["Company_ID"],
            exc_df[exc_df["Severity"].isin(["CRITICAL", "HIGH"])]["Date"]
        )
    )
    warning_keys = set(
        zip(
            exc_df[exc_df["Severity"].isin(["MEDIUM", "LOW"])]["Company_ID"],
            exc_df[exc_df["Severity"].isin(["MEDIUM", "LOW"])]["Date"]
        )
    )

    def assign_dq_status(row):
        key = (row["Company_ID"], row["Date"])
        if key in quarantined_keys:
            return "QUARANTINED"
        if key in warning_keys:
            return "PASS_WITH_WARNINGS"
        return "PASS"

    df_clean["DQ_Status"] = df_clean.apply(assign_dq_status, axis=1)

    # Export outputs
    exc_out = os.path.join(PROCESSED_DIR, "dq_exception_log.csv")
    clean_out = os.path.join(PROCESSED_DIR, "clean_financials.csv")
    exc_df.to_csv(exc_out, index=False)
    df_clean.to_csv(clean_out, index=False)

    print("=== STAGE 1: DATA QUALITY CONTROL SUMMARY ===")
    print(f"Raw Rows Ingested       : {len(df):,}")
    print(f"Canonical Rows Retained : {len(df_clean):,}")
    print(f"Total DQ Exceptions     : {len(exc_df):,}\n")
    print("Exceptions by Rule:")
    print(exc_df.groupby(["Rule_ID", "Rule_Name", "Severity"]).size().to_string())
    print("\nCanonical Dataset DQ Status Breakdown:")
    print(df_clean["DQ_Status"].value_counts().to_string())


if __name__ == "__main__":
    run_dq_controls(RAW_PATH)