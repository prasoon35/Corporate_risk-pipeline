import os
import sys
import time
import subprocess
from datetime import datetime

STAGES = [
    ("Stage 1: Data Quality & Accounting Controls", os.path.join("src", "stage1_dq_controls.py")),
    ("Stage 2: Credit Scoring & Limit Engine", os.path.join("src", "stage2_credit_engine.py")),
    ("Stage 3: FO vs. GL Recon & Limit Controls", os.path.join("src", "stage3_recon_controls.py")),
    ("Stage 4: Tableau Star Schema & NLG Export", os.path.join("src", "stage4_tableau_export.py")),
]


def run_batch_pipeline():
    raw_file = os.path.join("data", "raw", "Corporate_Financial_Risk_Assessment_Data.csv")
    if not os.path.exists(raw_file):
        print(f"[FATAL] Missing raw input dataset: {raw_file}")
        sys.exit(1)

    start_all = time.perf_counter()
    print("=================================================================")
    print(f"CORPORATE CREDIT & CONTROL BATCH RUN | {datetime.now():%Y-%m-%d %H:%M:%S}")
    print("=================================================================\n")

    for label, script_path in STAGES:
        t0 = time.perf_counter()
        print(f">>> Executing {label} ({script_path})...")
        result = subprocess.run([sys.executable, script_path], capture_output=False)
        if result.returncode != 0:
            print(f"\n[PIPELINE HALTED] {label} failed with exit code {result.returncode}.")
            sys.exit(result.returncode)
        print(f"<<< Completed in {time.perf_counter() - t0:.2f}s\n")

    total_time = time.perf_counter() - start_all
    print("=================================================================")
    print(f"BATCH RUN SUCCEEDED in {total_time:.2f}s | Star Schema Ready for BI")
    print("=================================================================")


if __name__ == "__main__":
    run_batch_pipeline()