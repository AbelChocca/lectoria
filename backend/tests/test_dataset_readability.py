import csv
from pathlib import Path


def test_dytective_csv_is_tabular_and_separate_from_knowledge() -> None:
    path = Path(__file__).resolve().parents[1] / "data" / "datasets" / "Dyt-desktop.csv"
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, delimiter=";")
        header = next(reader)
        rows = sum(1 for row in reader if len(row) == len(header))
    assert len(header) == 197
    assert rows == 3644
    assert header[-1] == "Dyslexia"

