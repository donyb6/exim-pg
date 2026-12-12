import pandas as pd
from pathlib import Path

project_dir = Path(__file__).resolve().parent.parent

raw_file = project_dir / "data" / "raw" / "exim_fy26q3.csv"
headers = pd.read_csv(raw_file, nrows=0).columns.tolist()

print("CSV headers:")
print(headers)