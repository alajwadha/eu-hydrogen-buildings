"""Building-peak hydrogen wins under different ways of charging the last-mile networks.

The building-peak arena of Section 3.3 charges hydrogen its distribution adder at the
base-load rate, the annualised network cost spread over a dwelling's whole annual heat,
and charges the heat pump the wholesale peak electricity price with no network term. A
network held for the cold snap is used far less than that: the peak slice the arena
serves is the energy above the 2,000-hour demand level, about an eighth of annual heat in
the median market. Charging a network over the energy it actually carries at the peak
divides its adder by that slice's share of annual heat.

Four bases, each reporting the win count and the demand-weighted derived ceiling per
scenario on the central 2050 settings of dispatch_arena_sensitivity.building_peak:
  base_load            hydrogen distribution at the base-load rate (the headline);
  h2_peak_slice        hydrogen distribution over the peak slice's energy, heat pump as
                       in the headline;
  both_peak_slice      both last-mile networks over the peak slice: hydrogen's
                       distribution, and the heat pump's distribution reinforcement, which
                       is sized on the same winter peak (Economics.
                       electricity_distribution_adder_eur_mwh);
  both_base_load       both networks at their base-load rates.

Out: results/peak_network_charging.csv
Run: cd code && PYTHONPATH=. python -m scripts.peak_network_charging
"""
from __future__ import annotations

import sys

import pandas as pd

import scripts.dispatch_arena_sensitivity as das
from src.Config import RESULTS_DIR
from src.Economics import electricity_distribution_adder_eur_mwh

YEAR = 2050
DERATE, FLOOR = 0.60, 1.8          # cold-snap COP as in merit_order_heat


def counts(h2_scale, hp_scale) -> dict:
    """Wins and derived ceiling per scenario; each *_scale(c) multiplies that network adder
    (0 leaves the network uncharged, 1 is the base-load rate)."""
    moh, ppp, fuel, carbon, cop_of, h2net, lp, pt = das._ctx()
    out = {}
    for s, lv in moh.SCEN.items():
        n, wt, who = 0, 0.0, []
        for c in lp.index:
            cp = carbon(YEAR, lv["carbon"])
            gasp = fuel("gas", c, YEAR) / moh.ETA_GAS + cp * moh.EF_GAS / moh.ETA_GAS
            h2p = (fuel("hydrogen", c, YEAR, lv["h2"]) / moh.ETA_H2 + moh.storage_adder(c)
                   + h2net(c) * h2_scale(c))
            hpp = (pt[(c, s)] / max(max(cop_of("hp_air", c, YEAR) * DERATE, FLOOR), 1.0)
                   + electricity_distribution_adder_eur_mwh(c) * hp_scale(c))
            if h2p <= gasp and h2p <= hpp:
                n += 1
                who.append(c)
                wt += moh.peak_slice_fraction(lp.loc[c]) * lp.loc[c, "annual_TWh"]
        out[s] = (n, 100 * wt / lp["annual_TWh"].sum(), " ".join(sorted(who)))
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    moh, *_rest, lp, _pt = das._ctx()
    frac = {c: moh.peak_slice_fraction(lp.loc[c]) for c in lp.index}
    one, none_ = (lambda c: 1.0), (lambda c: 0.0)
    over_slice = lambda c: 1.0 / frac[c]                       # noqa: E731
    bases = {"base_load": (one, none_), "h2_peak_slice": (over_slice, none_),
             "both_peak_slice": (over_slice, over_slice), "both_base_load": (one, one)}
    rows = []
    for name, (h2s, hps) in bases.items():
        for s, (n, share, who) in counts(h2s, hps).items():
            rows.append({"basis": name, "scenario": s, "wins": n,
                         "derived_share_pct": round(share, 2), "winners": who})
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS_DIR / "peak_network_charging.csv", index=False)
    print("median peak-slice share of annual heat: %.3f" % pd.Series(frac).median())
    print(df.pivot(index="basis", columns="scenario", values="wins")
          [list(moh.SCEN)].to_string())
    print(df[df.wins > 0].to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
