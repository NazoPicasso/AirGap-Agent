"""Transparent cost model. You supply the prices and hardware numbers; nothing is assumed here.

Local cost per run = amortised hardware (for the time the model was busy) + electricity.
API cost per run   = tokens x your per-million-token prices.
Both exclude engineering and operations time, which usually dominates; say so in the write-up."""


def api_cost_per_1k_runs(prompt_tokens: int, completion_tokens: int, n_runs: int,
                         price_in_per_mtok: float, price_out_per_mtok: float) -> float | None:
    if n_runs <= 0:
        return None
    total = prompt_tokens / 1e6 * price_in_per_mtok + completion_tokens / 1e6 * price_out_per_mtok
    return total / n_runs * 1000


def local_cost_per_1k_runs(busy_seconds: float, n_runs: int, hardware_cost: float, lifetime_months: float,
                           power_watts: float, electricity_per_kwh: float, utilisation: float = 1.0) -> float | None:
    """utilisation = fraction of the hardware's lifetime hours that it is actually serving inference.
    Lower utilisation raises the amortised cost per busy hour (an idle GPU still depreciates)."""
    if n_runs <= 0 or lifetime_months <= 0 or utilisation <= 0:
        return None
    lifetime_busy_hours = lifetime_months * 730 * utilisation
    per_busy_hour = hardware_cost / lifetime_busy_hours + power_watts / 1000 * electricity_per_kwh
    return busy_seconds / 3600 * per_busy_hour / n_runs * 1000


def break_even_runs_per_month(hardware_cost: float, lifetime_months: float, local_energy_per_run: float,
                              api_cost_per_run: float) -> float | None:
    """Monthly volume above which local is cheaper than the API (None if the API is always cheaper)."""
    fixed_monthly = hardware_cost / lifetime_months
    margin = api_cost_per_run - local_energy_per_run
    return fixed_monthly / margin if margin > 0 else None
