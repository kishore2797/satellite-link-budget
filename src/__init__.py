"""Zero-dependency RF satellite link-budget calculator and pass-window margin simulator."""

from .link_budget import (
    BOLTZMANN_DBW_HZ_K,
    EARTH_RADIUS_KM,
    SPEED_OF_LIGHT_M_S,
    LinkBudgetResult,
    LinkConfig,
    PassSample,
    PassSimulationResult,
    calculate_link_budget,
    compute_atmospheric_and_rain_loss_db,
    compute_fspl_db,
    compute_slant_range_km,
    format_pass_report,
    simulate_pass_window,
)

__all__ = [
    "BOLTZMANN_DBW_HZ_K",
    "EARTH_RADIUS_KM",
    "SPEED_OF_LIGHT_M_S",
    "LinkBudgetResult",
    "LinkConfig",
    "PassSample",
    "PassSimulationResult",
    "calculate_link_budget",
    "compute_atmospheric_and_rain_loss_db",
    "compute_fspl_db",
    "compute_slant_range_km",
    "format_pass_report",
    "simulate_pass_window",
]
