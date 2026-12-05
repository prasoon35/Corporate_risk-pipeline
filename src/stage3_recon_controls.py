import os
import pandas as pd
import numpy as np

PROCESSED_DIR = os.path.join("data", "processed")
CREDIT_IN_PATH = os.path.join(PROCESSED_DIR, "credit_scored_financials.csv")
RECON_OUT_PATH = os.path.join(PROCESSED_DIR, "reconciled_credit_exposures.csv")
CTRL_EXC_OUT_PATH = os.path.join(PROCESSED_DIR, "control_exception_log.csv")


def run_recon_and_controls(in_path: str, recon_out: str, exc_out: str):
    df = pd.read_csv(in_path).reset_index(drop=True)
    n = len(df)
    rng = np.random.default_rng(42)

    df["Facility_ID"] = [f"FAC-{i:05d}" for i in range(1, n + 1)]

    # 1. Simulate Front Office (FO) Exposure based on borrower risk & DQ status
    stressed_mask = (df["DQ_Status"] == "QUARANTINED") | (df["Watchlist_Status"] != "NORMAL")
    base_util = np.where(
        stressed_mask,
        rng.uniform(0.50, 1.25, size=n),
        rng.uniform(0.20, 0.78, size=n),
    )
    fo_exposure = np.round(df["Approved_Credit_Limit"] * base_util, 2)
    gl_exposure = fo_exposure.copy()

    # 2. Inject realistic FO vs. GL control breaks (~7.2% of facilities)
    roll = rng.random(n)
    val_var_mask = roll < 0.038
    missing_gl_mask = (roll >= 0.038) & (roll < 0.055)
    orphan_gl_mask = (roll >= 0.055) & (roll < 0.068)

    gl_exposure[val_var_mask] = np.round(
        fo_exposure[val_var_mask]
        * (1 + rng.choice([-1, 1], size=val_var_mask.sum()) * rng.uniform(0.03, 0.14, size=val_var_mask.sum())),
        2,
    )
    gl_exposure[missing_gl_mask] = 0.0
    fo_exposure[orphan_gl_mask] = 0.0

    df["FO_Exposure"] = fo_exposure
    df["GL_Exposure"] = gl_exposure
    df["Recon_Variance"] = np.round(df["FO_Exposure"] - df["GL_Exposure"], 2)
    df["Abs_Recon_Variance"] = np.abs(df["Recon_Variance"])

    # 3. Classify Reconciliation Status ($1,000 tolerance)
    tolerance = 1000.0
    df["Recon_Status"] = np.select(
        [
            (df["FO_Exposure"] > 0) & (df["GL_Exposure"] == 0),
            (df["FO_Exposure"] == 0) & (df["GL_Exposure"] > 0),
            df["Abs_Recon_Variance"] > tolerance,
        ],
        ["MISSING_IN_GL", "ORPHAN_GL_ENTRY", "VALUATION_VARIANCE"],
        default="CLEAN_MATCH",
    )

    # 4. Conservative Reconciled Exposure & Limit Utilization RAG Checks
    df["Reconciled_Exposure"] = np.maximum(df["FO_Exposure"], df["GL_Exposure"])
    df["Limit_Utilization_Pct"] = np.round((df["Reconciled_Exposure"] / df["Approved_Credit_Limit"]) * 100, 2)
    df["Breach_Amount"] = np.round(np.maximum(0.0, df["Reconciled_Exposure"] - df["Approved_Credit_Limit"]), 2)

    df["Limit_RAG_Status"] = np.where(
        df["Limit_Utilization_Pct"] > 100.0,
        "RED",
        np.where(df["Limit_Utilization_Pct"] >= 85.0, "AMBER", "GREEN"),
    )

    # 5. Build Unified Control Exception Log (Recon Breaks + Limit Alerts)
    exc_rows = []
    for _, r in df[df["Recon_Status"] != "CLEAN_MATCH"].iterrows():
        if r["Recon_Status"] == "MISSING_IN_GL":
            rule_id, rule_name, sev, owner = "RECON-02", "Missing in General Ledger", "CRITICAL", "Middle Office"
        elif r["Recon_Status"] == "ORPHAN_GL_ENTRY":
            rule_id, rule_name, sev, owner = "RECON-03", "Orphan General Ledger Entry", "HIGH", "Product Control"
        else:
            rule_id, rule_name, sev, owner = "RECON-01", "FO vs GL Valuation Variance", "HIGH", "Product Control"

        exc_rows.append({
            "Company_ID": r["Company_ID"],
            "Date": r["Date"],
            "Industry_Sector": r["Industry_Sector"],
            "Facility_ID": r["Facility_ID"],
            "Exception_Category": "Reconciliation Break",
            "Rule_ID": rule_id,
            "Rule_Name": rule_name,
            "Severity": sev,
            "Dollar_Impact": r["Abs_Recon_Variance"],
            "Assigned_Owner": owner,
            "Details": f"FO=${r['FO_Exposure']:,.0f} vs GL=${r['GL_Exposure']:,.0f} (Var=${r['Recon_Variance']:,.0f})",
        })

    for _, r in df[df["Limit_RAG_Status"].isin(["RED", "AMBER"])].iterrows():
        if r["Limit_RAG_Status"] == "RED":
            rule_id, rule_name, sev, impact = "LIM-01", "Hard Credit Limit Breach (>100%)", "CRITICAL", r["Breach_Amount"]
        else:
            rule_id, rule_name, sev, impact = "LIM-02", "Early Warning Threshold (85%-100%)", "MEDIUM", 0.0

        exc_rows.append({
            "Company_ID": r["Company_ID"],
            "Date": r["Date"],
            "Industry_Sector": r["Industry_Sector"],
            "Facility_ID": r["Facility_ID"],
            "Exception_Category": "Limit Threshold Alert",
            "Rule_ID": rule_id,
            "Rule_Name": rule_name,
            "Severity": sev,
            "Dollar_Impact": impact,
            "Assigned_Owner": "Credit Risk Coverage",
            "Details": f"Util={r['Limit_Utilization_Pct']:.1f}% (Exp=${r['Reconciled_Exposure']:,.0f} vs Limit=${r['Approved_Credit_Limit']:,.0f})",
        })

    ctrl_exc_df = pd.DataFrame(exc_rows)
    ctrl_exc_df.insert(0, "Control_Exception_ID", [f"CTL-EXC-{i:05d}" for i in range(1, len(ctrl_exc_df) + 1)])
    ctrl_exc_df["Days_Open"] = rng.integers(1, 16, size=len(ctrl_exc_df))
    ctrl_exc_df["Remediation_Status"] = np.where(
        (ctrl_exc_df["Severity"] == "CRITICAL") & (ctrl_exc_df["Days_Open"] > 5),
        "ESCALATED",
        np.where(ctrl_exc_df["Days_Open"] > 3, "IN_REVIEW", "OPEN"),
    )

    df.to_csv(recon_out, index=False)
    ctrl_exc_df.to_csv(exc_out, index=False)

    match_rate = (df["Recon_Status"] == "CLEAN_MATCH").mean() * 100
    print("=== STAGE 3: FO vs. GL RECONCILIATION & LIMIT CONTROLS ===")
    print(f"Facilities Reconciled   : {n:,} | Clean Match Rate: {match_rate:.2f}%")
    print(f"Total FO Exposure       : ${df['FO_Exposure'].sum() / 1e9:,.2f}B")
    print(f"Total GL Exposure       : ${df['GL_Exposure'].sum() / 1e9:,.2f}B")
    print(f"Net FO-GL Variance      : ${df['Recon_Variance'].sum() / 1e6:,.2f}M\n")

    print("Reconciliation Status Breakdown:")
    print(df["Recon_Status"].value_counts().to_string())

    print("\nLimit Utilization RAG Breakdown:")
    print(df["Limit_RAG_Status"].value_counts().to_string())
    print(f"Total Hard Breach Amount: ${df['Breach_Amount'].sum() / 1e9:,.2f}B\n")

    print(f"Control Exceptions Logged: {len(ctrl_exc_df):,}")
    print(ctrl_exc_df.groupby(["Exception_Category", "Rule_ID", "Severity"]).size().to_string())


if __name__ == "__main__":
    run_recon_and_controls(CREDIT_IN_PATH, RECON_OUT_PATH, CTRL_EXC_OUT_PATH)