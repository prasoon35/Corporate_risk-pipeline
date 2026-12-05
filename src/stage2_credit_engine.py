import os
import pandas as pd
import numpy as np

PROCESSED_DIR = os.path.join("data", "processed")
CLEAN_IN_PATH = os.path.join(PROCESSED_DIR, "clean_financials.csv")
CREDIT_OUT_PATH = os.path.join(PROCESSED_DIR, "credit_scored_financials.csv")


def map_internal_rating(score: float) -> str:
    if score >= 82:
        return "AAA"
    elif score >= 72:
        return "AA"
    elif score >= 62:
        return "A"
    elif score >= 50:
        return "BBB"
    elif score >= 38:
        return "BB"
    elif score >= 26:
        return "B"
    return "CCC"


def map_watchlist(row) -> str:
    if row["Internal_Rating"] in ["B", "CCC"] or row["Altman_Z_Score"] < 1.81:
        return "RESTRICTED"
    elif row["Internal_Rating"] == "BB" or row["Debt_Equity_Ratio"] > 2.2:
        return "WATCHLIST"
    return "NORMAL"


def run_credit_engine(in_path: str, out_path: str):
    df = pd.read_csv(in_path)

    # 1. Core Balance Sheet & Winsorized Ratios
    df["Book_Equity"] = (df["Total_Assets"] - df["Total_Liabilities"]).clip(lower=1.0)
    df["Working_Capital"] = df["Current_Assets"] - df["Current_Liabilities"]
    df["Current_Ratio_Clean"] = df["Working_Capital_Ratio"].clip(upper=10.0)
    df["Operating_Margin"] = (df["Operating_Income"] / df["Revenue"]).clip(-0.5, 0.8)
    df["ROA_Clean"] = df["Return_on_Assets"].clip(-0.3, 0.3)

    # 2. Modified Altman Z''-Score
    x1 = df["Working_Capital"] / df["Total_Assets"]
    x2 = (df["Net_Income"] * 2.5) / df["Total_Assets"]  # Cumulative retained earnings proxy
    x3 = df["Operating_Income"] / df["Total_Assets"]
    x4 = (df["Book_Equity"] / df["Total_Liabilities"].clip(lower=1.0)).clip(upper=10.0)
    df["Altman_Z_Score"] = (6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4).round(2)

    # 3. Composite Credit Score (0-100, higher = lower default risk)
    lev_score = np.clip(100 - (df["Debt_Equity_Ratio"] / 4.0) * 100, 0, 100)
    prof_score = np.clip(((df["ROA_Clean"] + 0.10) / 0.30) * 100, 0, 100)
    liq_score = np.clip(((df["Current_Ratio_Clean"] - 0.5) / 4.5) * 100, 0, 100)
    z_score_pts = np.clip(((df["Altman_Z_Score"] - 1.0) / 7.0) * 100, 0, 100)

    df["Credit_Score"] = (
        0.45 * lev_score +
        0.25 * prof_score +
        0.15 * liq_score +
        0.15 * z_score_pts
    ).round(1)

    # 4. Internal Credit Rating, Grade & Watchlist Status
    df["Internal_Rating"] = df["Credit_Score"].apply(map_internal_rating)
    df["Rating_Grade"] = np.where(
        df["Internal_Rating"].isin(["AAA", "AA", "A", "BBB"]),
        "Investment Grade",
        "Speculative (High Yield)"
    )
    df["Watchlist_Status"] = df.apply(map_watchlist, axis=1)

    # 5. Approved Credit Limit ($) with 50% Governance Haircut on Quarantined DQ Records
    rating_cap_pct = {
        "AAA": 0.15,
        "AA":  0.12,
        "A":   0.10,
        "BBB": 0.08,
        "BB":  0.05,
        "B":   0.03,
        "CCC": 0.015,
    }
    dq_haircut = np.where(df["DQ_Status"] == "QUARANTINED", 0.50, 1.00)
    raw_limit = df["Total_Assets"] * df["Internal_Rating"].map(rating_cap_pct) * dq_haircut
    df["Approved_Credit_Limit"] = np.clip(np.round(raw_limit, -5), 2_000_000, 120_000_000)

    df.to_csv(out_path, index=False)

    print("=== STAGE 2: CORPORATE CREDIT SCORING & LIMIT ENGINE ===")
    print(f"Records Scored          : {len(df):,}")
    print(f"Total Approved Limits   : ${df['Approved_Credit_Limit'].sum() / 1e9:,.2f}B\n")

    print("Internal Rating Distribution:")
    rating_order = ["AAA", "AA", "A", "BBB", "BB", "B", "CCC"]
    print(df["Internal_Rating"].value_counts().reindex(rating_order).to_string())

    print("\nWatchlist Governance Breakdown:")
    print(df["Watchlist_Status"].value_counts().to_string())

    print("\nModel Validation vs. Ground-Truth Financial_Risk_Label:")
    ct = pd.crosstab(df["Rating_Grade"], df["Financial_Risk_Label"], margins=True)
    print(ct.to_string())


if __name__ == "__main__":
    run_credit_engine(CLEAN_IN_PATH, CREDIT_OUT_PATH)