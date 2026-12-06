"""Headline counts under the salt-cavern rule the model uses, against the map-only reading.

The salt-cavern classification follows explicit criteria. Applied market by market (code/data/
salt_cavern_evidence.csv, Supplementary Table S16), the rule "onshore potential mapped by
Caglayan et al. and an operating salt-cavern gas store" gives DE, DK, FR, NL, PL, PT, UK,
which is now the model's single definition in src.Economics. The map-only reading the
model used before differs in Portugal and Romania. This recomputes, for both lists, every
count the classification enters: the 2050 base-load count (central path), and the H2 Push
wins in the building, district-heat and power peak arenas.

The two module-level cavern sets the model keeps (src.Economics.H2_CAVERN_MARKETS for the
levelised cost, scripts.merit_order_heat.CAVERN for the arenas) are swapped together and
restored afterwards. Nothing on disk is changed.

Run:  cd code && PYTHONPATH=. python -m scripts.cavern_rule_sensitivity
Out:  code/results/cavern_rule_sensitivity.csv + console
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

import src.Economics as E
import scripts.merit_order_heat as moh
import scripts.dispatch_arena_sensitivity as das
from src.Config import EU_COUNTRIES, RESULTS_DIR

DATA = Path(__file__).resolve().parents[1] / "data"


def counts(cavern: set[str]) -> dict:
    saved_e, saved_m = set(E.H2_CAVERN_MARKETS), set(moh.CAVERN)
    E.H2_CAVERN_MARKETS.clear(); E.H2_CAVERN_MARKETS.update(cavern)
    moh.CAVERN = set(cavern)
    try:
        gaps = {}
        for c in EU_COUNTRIES:
            hp = min(E.compute_lcoh(t, c, 2050) for t in ("hp_air", "hp_ground"))
            gaps[c] = E.compute_lcoh("h2_boiler", c, 2050) - hp
        hp_wins = sum(1 for v in gaps.values() if v > 0)
        h2_base = sorted(c for c, v in gaps.items() if v <= 0)
        power = sorted(das.power_arena(set(cavern)))
        building = das.building_peak(premium=60.0, h2_net=True)["H2_PUSH"][0]
        dh = das.dh_arena(gas_price=30.0)   # wholesale hub gas, the symmetric headline basis
        dh_h2p = dh["H2_PUSH"]
    finally:
        E.H2_CAVERN_MARKETS.clear(); E.H2_CAVERN_MARKETS.update(saved_e)
        moh.CAVERN = saved_m
    return dict(base_load_hp_wins=hp_wins, base_load_h2_markets=" ".join(h2_base),
                power_wins=len(power), power_markets=" ".join(power),
                building_peak_wins_h2push=building, district_heat_wins_h2push=dh_h2p)


def main() -> None:
    ev = pd.read_csv(DATA / "salt_cavern_evidence.csv").set_index("country")
    rule = set(ev.index[ev.rule_cavern == "yes"])
    assert rule == set(E.H2_CAVERN_MARKETS), "the model's cavern set must be the rule's"
    # map_reading is the judgement-based list read off the source's maps (DE DK FR NL PL
    # RO UK). It is not "mapped potential alone", which gives ten markets.
    judgement = set(ev.index[ev.map_reading == "yes"])
    rows = [dict(list="rule", members=" ".join(sorted(rule)), **counts(rule)),
            dict(list="judgement", members=" ".join(sorted(judgement)),
                 **counts(judgement))]
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS_DIR / "cavern_rule_sensitivity.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_colwidth", 40):
        print(df.T.to_string())


if __name__ == "__main__":
    main()
