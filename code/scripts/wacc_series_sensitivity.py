"""Base-load count and peaker recovery under published cost-of-capital series.

The country WACC values are the authors' own construction. A rank correlation with the published series
shows the ordering is close but does not source the levels, so this re-runs the two
results the WACC enters directly with the model's values replaced by series that are set
by a stated rule from a published source:

  model      the values in src.Economics.DISCOUNT_RATE_BY_COUNTRY (the headline)
  uniform    5.0 per cent real everywhere, the model's own DISCOUNT_RATE_REAL
  crp        3.0 per cent real plus the Damodaran January 2024 rating-based country risk
             premium, so a zero-premium market sits at the model's lowest value
  wind       the Hatton et al. 2024 onshore-wind series (nominal, post-tax) mapped
             linearly onto the model's 3.0 to 8.0 per cent range, keeping its ordering

For each it reports the central-path 2050 base-load count (best heat pump against the
hydrogen boiler, the comparison behind the headline 22) and the capacity-weighted
capital recovery of the winning hydrogen peakers, rebuilt from the rent each earns in
results/capacity_payment.csv divided by the annualised charge at the alternative WACC.
The hydrogen route multipliers, which also embed the WACC, are held at their published
values.

Run:  cd code && PYTHONPATH=. python -m scripts.wacc_series_sensitivity
Out:  code/results/wacc_series_sensitivity.csv + console
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

import src.Economics as E
from src.Config import EU_COUNTRIES, RESULTS_DIR

DATA = Path(__file__).resolve().parents[1] / "data"
TURBINE_CAPEX, FOM, LIFE = 600.0, 0.025, 25


def _crf(r: float, n: int = LIFE) -> float:
    return r * (1 + r) ** n / ((1 + r) ** n - 1)


def series() -> dict[str, dict[str, float]]:
    fin = pd.read_csv(DATA / "country_finance_benchmarks.csv").set_index("country")
    model = dict(E.DISCOUNT_RATE_BY_COUNTRY)
    lo, hi = min(model.values()), max(model.values())
    w = fin.wind_wacc_2024_pct
    # The three rule-built series take only their ordering from a published source;
    # "wind_real_*" takes the levels too. It is the onshore-wind
    # series itself, nominal and post-tax, less 2.0 or 2.5 points of inflation.
    return {
        "model": model,
        "uniform": {c: E.DISCOUNT_RATE_REAL for c in model},
        "crp": {c: 0.030 + fin.loc[c, "crp_jan2024_pct"] / 100 for c in model},
        "wind": {c: lo + (w[c] - w.min()) / (w.max() - w.min()) * (hi - lo) for c in model},
        "wind_real_2.0": {c: (w[c] - 2.0) / 100 for c in model},
        "wind_real_2.5": {c: (w[c] - 2.5) / 100 for c in model},
    }


def base_load(rates: dict[str, float]) -> tuple[int, float]:
    saved = dict(E.DISCOUNT_RATE_BY_COUNTRY)
    E.DISCOUNT_RATE_BY_COUNTRY.update(rates)
    try:
        gaps = {}
        for c in EU_COUNTRIES:
            hp = min(E.compute_lcoh(t, c, 2050) for t in ("hp_air", "hp_ground"))
            gaps[c] = E.compute_lcoh("h2_boiler", c, 2050) - hp
    finally:
        E.DISCOUNT_RATE_BY_COUNTRY.clear()
        E.DISCOUNT_RATE_BY_COUNTRY.update(saved)
    g = pd.Series(gaps)
    return int((g > 0).sum()), float(g.median())


def recovery(rates: dict[str, float]) -> float:
    cp = pd.read_csv(RESULTS_DIR / "capacity_payment.csv")
    cp = cp[cp.peaker_cap_gw > 0]
    rent = cp.recovery_h2_pct / 100 * cp.ann_capex_h2          # EUR/kW-yr, WACC-free
    charge = cp.country.map(lambda c: (_crf(rates[c]) + FOM) * TURBINE_CAPEX)
    return float((rent / charge * cp.peaker_cap_gw).sum() / cp.peaker_cap_gw.sum() * 100)


def main() -> None:
    rows = []
    for name, rates in series().items():
        n, med = base_load(rates)
        rows.append(dict(series=name, hp_cheaper_count=n, median_gap_eur_mwh=round(med, 1),
                         peaker_recovery_cw_pct=round(recovery(rates), 1),
                         wacc_min_pct=round(min(rates.values()) * 100, 2),
                         wacc_max_pct=round(max(rates.values()) * 100, 2)))
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS_DIR / "wacc_series_sensitivity.csv", index=False)
    print(df.to_string(index=False))


if __name__ == "__main__":
    main()
