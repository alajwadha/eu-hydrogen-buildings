"""Rerun everything downstream of the salt-cavern classification after it moved to the
explicit rule of Supplementary Table S16.

The Monte Carlo for the four scenarios and the least-cost program are rerun separately
first (src.Simulation --scenario <S> --demand bottomup; src.Optimisation --demand
bottomup), because they take about half an hour each. This chains the rest in dependency
order: the endogenous peak price before the building merit order, the dispatch before the
capital-recovery and payment tables, the tables before the figures. A failure in a
required step stops the run; a figure step that fails is reported and the run continues.

Run:  cd code && PYTHONPATH=. PYTHONUTF8=1 python -m scripts.rerun_cavern_rule
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
ENV = {**os.environ, "PYTHONPATH": str(CODE), "PYTHONUTF8": "1"}

REQUIRED = [
    "scripts.power_peak_price",        # endogenous scarcity price, before merit_order_heat
    "scripts.merit_order_heat",
    "scripts.merit_order_dh",
    "scripts.merit_order_profit",
    "scripts.infrastructure_bill",
    "scripts.power_dispatch",          # peaker economics, robustness, recovery
    "scripts.heat_dispatch",
    "scripts.storage_geology",         # SI Table S8
    "scripts.capacity_payment",        # SI Table S11
    "scripts.peaker_cost_per_mwh",     # SI Table S18
    "scripts.h2_gap_analysis",         # SI Table S6
    "scripts.h2_price_path_counts",
    "scripts.h2_supply_scenario",
    "scripts.dispatch_arena_sensitivity",
    "scripts.cavern_two_way_sweep",
    "scripts.cavern_rule_sensitivity",
    "scripts.wacc_series_sensitivity",
    "scripts.blue_hydrogen_peaker",
    "scripts.country_econ_table",
    "scripts.country_econ_table_by_scenario",
    "scripts.firm_capacity_attribution",
    "scripts.country_evidence_tables",
    "scripts.power_uc",
]
FIGURES = [
    "scripts.paper_figures",
    "scripts.power_merit_order",
    "scripts.fig_cavern_markets",
    "scripts.fig_winloss_heatmap",
    "scripts.fig_emissions_fan",
    "scripts.figs_missing_switzerland_v2",
    "scripts.graphical_abstract",
]


def run(mod: str) -> int:
    t = time.time()
    r = subprocess.run([sys.executable, "-W", "ignore", "-m", mod], cwd=str(CODE), env=ENV,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    tail = (r.stdout + r.stderr).strip().splitlines()[-2:]
    print(f"[{'ok ' if r.returncode == 0 else 'ERR'}] {mod}  ({time.time() - t:.0f}s)  "
          + " | ".join(tail)[:220], flush=True)
    return r.returncode


def main() -> int:
    for mod in REQUIRED:
        if run(mod) != 0:
            print(f"!!! stopped at {mod}", flush=True)
            return 1
    for mod in FIGURES:
        run(mod)
    print("=== chain complete ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
