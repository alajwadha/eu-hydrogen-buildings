"""Peaker capital recovery when the sizing event does not recur every year.

The constructed weather year imposes the six-day cold-and-still event in every modelled
year, so the run hours behind the recovery test, and the three shortage hours the sizing
rule admits, recur every year too. If the event returns once in N years, a peaker earns
the event's rent in one year of N and only the rest of the year's rent in the others.
Averaged over the N years, each market's recovery is

  [ margin x (FLH_rest + FLH_event / N) + shortage x (VOLL - margin) / N ] / 1000 / charge

with FLH_event the full-load hours inside the event window of the headline 2050 dispatch
(weather_variant_recovery.fleet_hours), FLH_rest the remainder, three shortage hours valued
at the model's value of lost load (the 51 per cent of Section 3.5 at N = 1) or none (the
fixed-margin recovery of Section 3.4), and each market's annualised charge from
results/capacity_payment.csv. Capacity-weighted as in that file.

Out: results/event_recurrence_recovery.csv
Run: cd code && PYTHONPATH=. python -m scripts.event_recurrence_recovery
"""
from __future__ import annotations

import sys

import pandas as pd

import scripts.power_dispatch as pdis
import scripts.weather_variant_recovery as wvr
from src.Config import RESULTS_DIR

VOLL, SHORTAGE_HOURS = 8000.0, 3
RECURRENCE = (1, 2, 5, 10)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cap = pdis.load_capacity()
    lp = pd.read_csv(RESULTS_DIR / "heat_load_profile.csv").set_index("country")
    mc = pd.read_csv(RESULTS_DIR / f"mc_country_{wvr.SCEN}.csv")
    charge = pd.read_csv(RESULTS_DIR / "capacity_payment.csv").set_index("country").ann_capex_h2
    res = wvr.fleet_hours(cap, lp, mc, pdis.DUNKELFLAUTE_WIND)
    built = {c: v for c, v in res.items() if v[0] > 0}
    w = pd.Series({c: v[0] for c, v in built.items()})
    flh = pd.Series({c: v[1] / v[0] for c, v in built.items()})
    flh_event = pd.Series({c: v[2] / v[0] for c, v in built.items()})
    rows = []
    for n in RECURRENCE:
        for label, hours in (("fixed margin", 0), ("value of lost load", SHORTAGE_HOURS)):
            rent = (wvr.MARGIN * (flh - flh_event + flh_event / n)
                    + hours * (VOLL - wvr.MARGIN) / n)                    # EUR/kW-yr x 1000
            rec = 100.0 * rent / 1000.0 / charge[w.index]
            rows.append({"recurs_every_years": n, "basis": label,
                         "recovery_cw_pct": round(float((rec * w).sum() / w.sum()), 1),
                         "flh_cw": round(float(((flh - flh_event + flh_event / n) * w).sum()
                                               / w.sum()), 1)})
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS_DIR / "event_recurrence_recovery.csv", index=False)
    share = (flh_event * w).sum() / (flh * w).sum()
    print("event share of the builders' 2050 output: %.1f%%" % (100 * share))
    print(df.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
