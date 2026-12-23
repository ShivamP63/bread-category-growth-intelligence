"""Download the public Complete Journey files and land them as Parquet.

The source is pinned to one commit, so every run starts from the same bytes.
"""
from pathlib import Path
from urllib.request import urlretrieve

import pyreadr

COMMIT = "5b5d06192b9856edd04e4d405787af2f2e4a1fef"
BASE = f"https://raw.githubusercontent.com/bradleyboehmke/completejourney/{COMMIT}/data"
FILES = {
    "transactions": "transactions.rds",
    "promotions": "promotions.rds",
    "products": "products.rda",
    "demographics": "demographics.rda",
}
# A changed row count means the source changed and must be reviewed, not loaded.
EXPECTED_ROWS = {
    "transactions": 1_469_307,
    "promotions": 20_940_529,
    "products": 92_331,
    "demographics": 801,
}
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, filename in FILES.items():
        out = RAW / f"{name}.parquet"
        if out.exists():
            print(f"{name}: already landed")
            continue
        download = RAW / filename
        urlretrieve(f"{BASE}/{filename}", download)
        frame = next(iter(pyreadr.read_r(str(download)).values()))
        if len(frame) != EXPECTED_ROWS[name]:
            raise ValueError(f"{name}: expected {EXPECTED_ROWS[name]:,} rows, got {len(frame):,}")
        for column in frame.select_dtypes("category"):
            frame[column] = frame[column].astype("string")
        frame.to_parquet(out, index=False)
        download.unlink()
        print(f"{name}: {len(frame):,} rows")


if __name__ == "__main__":
    main()
