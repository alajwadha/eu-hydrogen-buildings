"""Power-arena hydrogen wins when the turbine pays a transmission-backbone tariff.

The power arenas buy hydrogen at H2_BACKBONE_FACTOR (0.85) of the delivered price, on the
reasoning that a turbine on the transmission backbone pays no distribution margin. The
delivered price carries no such margin (the cost layer adds the last-mile network
separately), so the discount favours hydrogen, and a turbine on the backbone would in
practice pay a backbone tariff the model does not charge. This sweep adds a uniform tariff
per MWh of hydrogen on top of the turbine's fuel price, with the factor as modelled and
with it removed, and counts the markets in which the hydrogen turbine still undercuts the
gas peaker on the equal-efficiency series of Section 3.3 (both at 40 per cent).

For each scenario and factor it also reports the break-even tariff: the highest tariff at
which every market that wins without a tariff still wins, which is the smallest
undercut margin among those markets, converted back to EUR per MWh of hydrogen.

Out: results/backbone_tariff_sensitivity.csv (one row per factor, scenario and tariff) and
     results/backbone_tariff_breakeven.csv (one row per factor and scenario).
Run: cd code && PYTHONPATH=. python -m scripts.backbone_tariff_sensitivity
"""
from __future__ import annotations

import sys

import pandas as pd

import scripts.power_peak_price as ppp
from src.Config import RESULTS_DIR
from src.Economics import get_carbon_price, get_fuel_price

FACTORS = (ppp.H2_BACKBONE_FACTOR, 1.0)
TARIFFS = [x / 2 for x in range(0, 25)]          # 0 to 12 EUR/MWh of hydrogen
YEAR = 2050


def margins(factor: float, scenario: str) -> dict:
    """Gas-peaker SRMC minus hydrogen-turbine SRMC (EUR/MWh-e) per market, no tariff."""
    lv = ppp.SCEN_LEVERS[scenario]
    cp = get_carbon_price(YEAR, lv["carbon"])
    ocgt = (ppp.GAS_WHOLESALE_2050 / ppp.ETA_OCGT + cp * ppp.EF_GAS / ppp.ETA_OCGT
            + ppp.VOM_PEAKER)
    lp = pd.read_csv(RESULTS_DIR / "heat_load_profile.csv").set_index("country")
    out = {}
    for c in lp.index:
        fuel = get_fuel_price("hydrogen", c, YEAR, lv["h2"]) * factor
        h2t = fuel / ppp.ETA_H2_TURBINE + ppp.power_storage_adder(c) + ppp.VOM_PEAKER
        out[c] = ocgt - h2t
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    rows, even = [], []
    for factor in FACTORS:
        for s in ppp.SCEN_LEVERS:
            m = margins(factor, s)
            base = sorted(c for c, v in m.items() if v >= 0)
            for t in TARIFFS:
                # A tariff of t per MWh of hydrogen adds t / efficiency per MWh-e.
                win = sorted(c for c, v in m.items() if v - t / ppp.ETA_H2_TURBINE >= 0)
                rows.append({"factor": factor, "scenario": s, "tariff_eur_mwh_h2": t,
                             "wins": len(win), "winners": " ".join(win)})
            edge = min((m[c] for c in base), default=None)
            even.append({"factor": factor, "scenario": s, "wins_without_tariff": len(base),
                         "winners": " ".join(base),
                         "breakeven_tariff_eur_mwh_h2":
                             None if edge is None else round(edge * ppp.ETA_H2_TURBINE, 2),
                         "first_to_drop": "" if edge is None else
                             min(base, key=lambda c: m[c])})
    pd.DataFrame(rows).to_csv(RESULTS_DIR / "backbone_tariff_sensitivity.csv", index=False)
    be = pd.DataFrame(even)
    be.to_csv(RESULTS_DIR / "backbone_tariff_breakeven.csv", index=False)
    print(be.to_string(index=False))
    tab = pd.DataFrame(rows)
    for factor in FACTORS:
        d = tab[(tab.factor == factor) & tab.tariff_eur_mwh_h2.isin([0, 2, 4, 6, 8, 10])]
        print(f"\nfactor {factor}:")
        print(d.pivot(index="tariff_eur_mwh_h2", columns="scenario", values="wins").to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
