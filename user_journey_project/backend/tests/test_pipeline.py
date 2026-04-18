from pathlib import Path
import sys
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "libs"))

from userjourney.pipeline import run_full_pipeline

def test_pipeline_runs():
    csv_path = PROJECT_ROOT / "data" / "synthetic" / "ecommerce_journeys.csv"
    df = pd.read_csv(csv_path)
    result = run_full_pipeline(df)
    assert "df_clean" in result
    assert "journeys_clean" in result
    assert "final_package" in result
