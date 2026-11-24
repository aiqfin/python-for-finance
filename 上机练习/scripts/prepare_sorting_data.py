"""从本地课程行情提取第12单元十股月度教学表。"""
from pathlib import Path

import numpy as np
import pandas as pd

lab = Path(__file__).resolve().parents[1]
source = lab.parent / "Chapter11 - 股票日频收益率分析" / "data" / "stock_daily.parquet"
codes = ["000001", "000002", "000333", "000651", "000858",
         "600000", "600036", "600519", "601318", "601398"]
period = [("Trddt", ">=", pd.Timestamp("2024-09-01")),
          ("Trddt", "<", pd.Timestamp("2025-07-01"))]
market = pd.read_parquet(source, columns=["Trddt"], filters=period + [
    ("Markettype", "in", [1, 4, 16, 32, 64]), ("Filling", "=", 0), ("Dnshrtrd", ">", 0)])
calendar = pd.DatetimeIndex(market.Trddt.unique()).sort_values()
rows = pd.read_parquet(source, columns=["Stkcd", "Trddt", "Dsmvtl2", "Adjprcwd", "Filling", "Trdsta"],
                       filters=period + [("Stkcd", "in", codes)])
observed = rows.loc[rows.Filling.eq(0) & rows.Adjprcwd.gt(0)]
price = observed.pivot(index="Trddt", columns="Stkcd", values="Adjprcwd").reindex(calendar)
valuation = price.ffill()
vol = price.pct_change(fill_method=None).rolling(60, min_periods=50).std() * np.sqrt(252)
periods = calendar.to_period("M")
blocks = []
for month in pd.period_range("2024-12", "2025-05", freq="M"):
    signal, entry = calendar[periods == month][-2:]
    exit_date = calendar[periods == month + 1][-1]
    stocks = observed.loc[observed.Trddt.eq(signal) & observed.Trdsta.eq(1)].set_index("Stkcd")
    block = pd.DataFrame({"size_100m": stocks.Dsmvtl2 / 100_000, "vol60": vol.loc[signal]})
    block = block.dropna().loc[lambda x: x.size_100m.gt(0)].copy()
    assert set(block.index) == set(codes)
    block["holding_return"] = valuation.loc[exit_date] / valuation.loc[entry] - 1
    block["signal_date"], block["entry_date"], block["end_date"] = signal, entry, exit_date
    blocks.append(block.reset_index())
sample = pd.concat(blocks, ignore_index=True)
assert len(sample) == 60 and sample.notna().all().all()
sample.to_csv(lab / "data" / "sorting_months.csv", index=False, float_format="%.10f")
