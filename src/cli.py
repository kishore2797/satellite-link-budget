"""CLI simulator comparing S-band, X-band, and Ka-band satellite pass-window margins."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .link_budget import (
    LinkConfig,
    format_pass_report,
    simulate_pass_window,
)


def build_default_links() -> list[tuple[LinkConfig, float]]:
    """Return realistic LEO S-band, X-band, and Ka-band link presets."""
    s_band = LinkConfig(
        name="LEO-S-Band-TT&C",
        altitude_km=550.0,
        frequency_ghz=2.25,
        tx_power_w=5.0,
        tx_antenna_gain_dbi=6.0,
        rx_antenna_gain_dbi=34.0,
        rx_system_noise_temp_k=220.0,
        data_rate_bps=2e6,
        bandwidth_hz=2.5e6,
        required_eb_n0_db=5.0,
    )
    x_band_clear = LinkConfig(
        name="LEO-X-Band-Clear",
        altitude_km=550.0,
        frequency_ghz=8.2,
        tx_power_w=12.0,
        tx_antenna_gain_dbi=18.0,
        rx_antenna_gain_dbi=45.0,
        rx_system_noise_temp_k=180.0,
        data_rate_bps=150e6,
        bandwidth_hz=100e6,
        required_eb_n0_db=5.5,
    )
    ka_band_clear = LinkConfig(
        name="LEO-Ka-Band-Clear",
        altitude_km=550.0,
        frequency_ghz=26.5,
        tx_power_w=15.0,
        tx_antenna_gain_dbi=26.0,
        rx_antenna_gain_dbi=50.0,
        rx_system_noise_temp_k=240.0,
        data_rate_bps=400e6,
        bandwidth_hz=250e6,
        required_eb_n0_db=6.0,
    )
    ka_band_storm = LinkConfig(
        name="LEO-Ka-Band-RainFade",
        altitude_km=550.0,
        frequency_ghz=26.5,
        tx_power_w=15.0,
        tx_antenna_gain_dbi=26.0,
        rx_antenna_gain_dbi=50.0,
        rx_system_noise_temp_k=240.0,
        data_rate_bps=400e6,
        bandwidth_hz=250e6,
        required_eb_n0_db=6.0,
        rain_rate_mm_hr=18.0,
    )
    return [
        (s_band, 0.0),
        (x_band_clear, 0.0),
        (ka_band_clear, 0.0),
        (ka_band_storm, 18.0),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run RF satellite link-budget pass-window simulations."
    )
    parser.add_argument("--duration-s", type=float, default=600.0)
    parser.add_argument("--step-s", type=float, default=30.0)
    parser.add_argument("--min-el", type=float, default=5.0)
    parser.add_argument("--max-el", type=float, default=80.0)
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        dest="output_format",
    )
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    sim_results = [
        simulate_pass_window(
            cfg,
            min_elevation_deg=args.min_el,
            max_elevation_deg=args.max_el,
            pass_duration_s=args.duration_s,
            step_s=args.step_s,
            rain_rate_mm_hr=rain,
        )
        for cfg, rain in build_default_links()
    ]

    if args.output_format == "json":
        rendered = json.dumps([r.to_dict() for r in sim_results], indent=2)
    else:
        rendered = format_pass_report(sim_results)
    print(rendered)

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
