"""Peaker full-load hours and capital recovery under the constructed-weather variants.

This asks how the single synthetic weather year biases
the peakers' full-load hours and capital-recovery ratios. The model already varies the
two choices that shape the constructed cold-and-still event, the wind availability during
the lull (power_dispatch.DUNKEL_SWEEP) and the event length (power_dispatch.
COLD_SNAP_SWEEP), but its sweeps report only the fleet in GW. This reruns the 2050
dispatch of the seven salt-cavern markets under each variant, on the same demand path,
basis and weather seeds as the headline, and reports what the recovery test needs:

  full-load hours of each market that builds a hydrogen peaker, the capacity-weighted
  full-load hours, and capital recovery at the central EUR 60/MWh scarcity margin,

  recovery_c = margin x FLH_c / 1000 / annualised charge_c   (Eq. 2 of the manuscript)

with each market's annualised charge taken from results/capacity_payment.csv, which
depends only on its WACC. The central variant reproduces the headline (80 capacity-
weighted full-load hours, 8.6 per cent recovery on the total-rent basis), which is the
check that the rerun is the same model.

The event variants hold the rest of the year's weather fixed, and only part of the
cavern peakers' 2050 energy falls inside the event (event_share_pct, about 37 per cent at
the headline), which also sizes the opposite bias: a year without the event would lose
that share of the run hours. So the year is also redrawn:
N_DRAWS further weather draws from the same generator, each with every country's seed
advanced by 1000 times the draw number and the same event imposed. A rerun of
exactly this showed the headline year at the low end of its own generator's range, which
the event variants alone could not reveal and which reverses the direction the text had
claimed for the bias.

Run:  cd code && PYTHONPATH=. python -m scripts.weather_variant_recovery
Out:  code/results/weather_variant_recovery.csv
      paper/ae_submission/si_body/_tab_weather_recovery.tex
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

import scripts.power_dispatch as pdis
from src.Config import RESULTS_DIR
from src.Economics import H2_CAVERN_MARKETS

SCEN, BASIS, YEAR, MARGIN = "STATED_POLICIES", "total_elec", 2050, 60.0
N_DRAWS, SEED_STEP = 20, 1000
SI_TAB = (Path(__file__).resolve().parents[2] / "paper" / "ae_submission" / "si_body"
          / "_tab_weather_recovery.tex")


def fleet_hours(cap, lp, mc, dunkel: float, seed_offset: int = 0) -> dict:
    """2050 peaker capacity, energy and energy inside the event for each cavern market,
    seeds advanced as main()."""
    out = {}
    event = ((pdis.DOY >= pdis.COLD_SNAP_START)
             & (pdis.DOY < pdis.COLD_SNAP_START + pdis.COLD_SNAP_DAYS))
    for c in sorted(H2_CAVERN_MARKETS):
        rng = np.random.default_rng(pdis.country_seed(c) + seed_offset)
        hit = None
        for basis in pdis.BASES:
            for year in pdis.YEARS:
                r = pdis.dispatch(c, year, SCEN, basis, cap, lp, mc, rng, dunkel=dunkel)
                if basis == BASIS and year == YEAR:
                    hit = r
        out[c] = (float(hit["peaker_cap_gw"]), float(hit["peaker_energy_gwh"]),
                  float(np.asarray(hit["peaker"])[event].sum()))
    return out


def half_up(x: float) -> str:
    """Whole-number print that rounds .5 up, as the manuscript text does (not banker's)."""
    return f"{int(np.floor(x + 0.5))}"


def summarise(label: str, res: dict, charge: pd.Series) -> dict:
    built = {c: v for c, v in res.items() if v[0] > 0}
    cap = sum(v[0] for v in built.values())
    energy = sum(v[1] for v in built.values())
    inside = sum(v[2] for v in built.values())
    flh = {c: v[1] / v[0] * 1000.0 / 1000.0 for c, v in built.items()}   # GWh/GW = h
    rent = sum(MARGIN * v[1] for v in built.values()) / 1000.0              # MEUR
    chg = sum(charge[c] * v[0] for c, v in built.items())                   # MEUR
    return dict(variant=label, builders=" ".join(sorted(built)), fleet_gw=round(cap, 1),
                flh_cw=round(energy / cap, 3) if cap else np.nan,
                flh_min=round(min(flh.values()), 3) if flh else np.nan,
                flh_max=round(max(flh.values()), 3) if flh else np.nan,
                recovery_cw_pct=round(100.0 * rent / chg, 1) if chg else np.nan,
                recovery_max_pct=round(max(100.0 * MARGIN * flh[c] / 1000.0 / charge[c]
                                           for c in flh), 1) if flh else np.nan,
                recovery_dk_pct=(round(100.0 * MARGIN * flh["DK"] / 1000.0 / charge["DK"], 1)
                                 if "DK" in flh else np.nan),
                event_share_pct=round(100.0 * inside / energy, 1) if energy else np.nan)


def _span(lo: float, hi: float, fmt) -> str:
    return f"{fmt(lo)}--{fmt(hi)}"


def emit_si_table(df: pd.DataFrame) -> None:
    ev = df[~df.variant.str.startswith("Weather draw")]
    dr = df[df.variant.str.startswith("Weather draw")]
    head = df[df.variant.str.contains("headline")].iloc[0]
    nl_ev = int(ev.builders.str.split().apply(lambda b: "NL" in b).sum())
    nl_dr = int(dr.builders.str.split().apply(lambda b: "NL" in b).sum())
    words = {0: "none", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
    core = set(head.builders.split())
    always = all(core <= set(b.split()) for b in df.builders)
    who = (f"The {words.get(len(core), len(core))} headline builders build in every "
           "variant and draw; the" if always else "The")
    rows = "\n".join(
        f" {r.variant} & {r.fleet_gw:.1f} & {half_up(r.flh_cw)} & {half_up(r.flh_min)}--{half_up(r.flh_max)} & "
        f"{r.recovery_cw_pct:.1f} & {r.recovery_max_pct:.1f} \\\\" for r in ev.itertuples())
    if len(dr):
        one = lambda v: f"{v:.1f}"                                     # noqa: E731
        rows += ("\n \\midrule\n"
                 f" {len(dr)} other weather draws, same event & "
                 f"{_span(dr.fleet_gw.min(), dr.fleet_gw.max(), one)} & "
                 f"{_span(dr.flh_cw.min(), dr.flh_cw.max(), half_up)} & "
                 f"{_span(dr.flh_min.min(), dr.flh_max.max(), half_up)} & "
                 f"{_span(dr.recovery_cw_pct.min(), dr.recovery_cw_pct.max(), one)} & "
                 f"{_span(dr.recovery_max_pct.min(), dr.recovery_max_pct.max(), one)} \\\\")
    SI_TAB.write_text(rf"""% Generated by scripts.weather_variant_recovery -- do not edit by hand.
\begin{{table}}[htbp]
 \revcolor
 \centering
 \caption{{\rev{{\textbf{{Hydrogen-peaker full-load hours and capital recovery under the
 constructed-weather variants, 2050.}} The seven salt-cavern markets, central scarcity
 margin of \euro{{}}60/MWh.}}}}
 \label{{tab:weather_recovery}}
 \footnotesize
 \begin{{tabular}}{{lrrrrr}}
 \toprule
 & Fleet in & \multicolumn{{2}}{{c}}{{Full-load hours}} & \multicolumn{{2}}{{c}}{{Recovery (\%)}} \\
 \cmidrule(lr){{3-4}}\cmidrule(lr){{5-6}}
 Weather variant & cavern markets (GW) & Weighted & Range & Weighted & Best market \\
 \midrule
{rows}
 \bottomrule
 \end{{tabular}}
 \par\vspace{{3pt}}{{\footnotesize\raggedright
 \rev{{\textit{{Note:}} each event variant reruns the headline 2050 dispatch, changing
 only the lull wind (event-time onshore-wind availability as a fraction of normal, capped
 at 0.20) or the event length; the last row redraws the rest of the year {len(dr)} times
 with the headline event. Recovery is Eq.~(2) of the main text with the charges of
 Table~\ref{{tab:capacity_payment}}, weighted as total rent over total charge. At the
 headline {head.event_share_pct:.0f}~per~cent of peaker output falls inside the event. {who}
 Netherlands builds a small peaker in {words.get(nl_ev, nl_ev)} variants and {nl_dr} draws.}}\par}}
 \vspace{{2pt}}{{\footnotesize\raggedright \rev{{\textit{{Source: Authors' contribution.}}}}\par}}
\end{{table}}
""", encoding="utf-8", newline="\n")


def main() -> None:
    cap = pdis.load_capacity()
    lp = pd.read_csv(RESULTS_DIR / "heat_load_profile.csv").set_index("country")
    mc = pd.read_csv(RESULTS_DIR / f"mc_country_{SCEN}.csv")
    charge = pd.read_csv(RESULTS_DIR / "capacity_payment.csv").set_index("country").ann_capex_h2

    rows = []
    days0, dunk0 = pdis.COLD_SNAP_DAYS, pdis.DUNKELFLAUTE_WIND
    try:
        for d in pdis.DUNKEL_SWEEP:
            pdis.COLD_SNAP_DAYS = days0
            tag = f"Lull wind {d:.2f}, {days0} days" + (" (headline)" if d == dunk0 else "")
            rows.append(summarise(tag, fleet_hours(cap, lp, mc, d), charge))
        for days in pdis.COLD_SNAP_SWEEP:
            if days == days0:
                continue
            pdis.COLD_SNAP_DAYS = days
            rows.append(summarise(f"Lull wind {dunk0:.2f}, {days} days",
                                  fleet_hours(cap, lp, mc, dunk0), charge))
    finally:
        pdis.COLD_SNAP_DAYS = days0
    for k in range(1, N_DRAWS + 1):
        rows.append(summarise(f"Weather draw {k}",
                              fleet_hours(cap, lp, mc, dunk0, SEED_STEP * k), charge))
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS_DIR / "weather_variant_recovery.csv", index=False)
    emit_si_table(df)
    with pd.option_context("display.width", 200):
        print(df.to_string(index=False))


if __name__ == "__main__":
    main()
