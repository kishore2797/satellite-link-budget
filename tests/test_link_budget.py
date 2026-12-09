"""Unit tests for RF satellite link-budget physics, Shannon metrics, and pass simulation."""

from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from src.link_budget import (
    EARTH_RADIUS_KM,
    LinkConfig,
    calculate_link_budget,
    compute_atmospheric_and_rain_loss_db,
    compute_fspl_db,
    compute_slant_range_km,
    format_pass_report,
    simulate_pass_window,
)


class TestRfPhysicsAndLinkBudget(unittest.TestCase):
    def test_slant_range_zenith_and_horizon_geometry(self) -> None:
        alt = 550.0
        zenith = compute_slant_range_km(alt, 90.0)
        self.assertAlmostEqual(zenith, alt, places=6)

        horizon = compute_slant_range_km(alt, 0.0)
        expected_horizon = math.sqrt(2.0 * EARTH_RADIUS_KM * alt + alt ** 2)
        self.assertAlmostEqual(horizon, expected_horizon, places=6)
        self.assertGreater(horizon, zenith)

    def test_fspl_doubles_distance_and_frequency_by_6db(self) -> None:
        base = compute_fspl_db(1000.0, 2.0)
        double_dist = compute_fspl_db(2000.0, 2.0)
        double_freq = compute_fspl_db(1000.0, 4.0)

        self.assertAlmostEqual(double_dist - base, 20.0 * math.log10(2.0), places=6)
        self.assertAlmostEqual(double_freq - base, 20.0 * math.log10(2.0), places=6)

    def test_link_budget_monotonicity_in_elevation_and_rain_fade(self) -> None:
        cfg = LinkConfig(
            name="KA-TEST",
            altitude_km=600.0,
            frequency_ghz=26.5,
            tx_power_w=10.0,
            tx_antenna_gain_dbi=25.0,
            rx_antenna_gain_dbi=48.0,
            rx_system_noise_temp_k=240.0,
            data_rate_bps=200e6,
            bandwidth_hz=150e6,
            required_eb_n0_db=5.5,
        )

        low_el = calculate_link_budget(cfg, elevation_deg=10.0, rain_rate_mm_hr=0.0)
        high_el = calculate_link_budget(cfg, elevation_deg=70.0, rain_rate_mm_hr=0.0)
        rainy = calculate_link_budget(cfg, elevation_deg=10.0, rain_rate_mm_hr=25.0)

        self.assertGreater(high_el.eb_n0_db, low_el.eb_n0_db)
        self.assertGreater(high_el.link_margin_db, low_el.link_margin_db)
        self.assertGreater(low_el.eb_n0_db, rainy.eb_n0_db)
        self.assertGreater(rainy.rain_loss_db, 0.0)
        self.assertAlmostEqual(
            high_el.spectral_efficiency_bps_hz, 200e6 / 150e6, places=4
        )
        self.assertGreater(high_el.shannon_capacity_bps, 0.0)

        atm_s, rain_s = compute_atmospheric_and_rain_loss_db(15.0, 2.2, rain_rate_mm_hr=20.0)
        atm_ka, rain_ka = compute_atmospheric_and_rain_loss_db(15.0, 26.5, rain_rate_mm_hr=20.0)
        self.assertGreater(atm_ka, atm_s)
        self.assertGreater(rain_ka, rain_s)

    def test_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            LinkConfig("bad", -10.0, 2.2, 5.0, 5.0, 30.0, 200.0, 1e6)
        with self.assertRaises(ValueError):
            compute_slant_range_km(500.0, 95.0)
        with self.assertRaises(ValueError):
            compute_fspl_db(0.0, 2.2)


class TestPassSimulationAndCli(unittest.TestCase):
    def test_pass_window_simulation_and_rain_degradation(self) -> None:
        cfg = LinkConfig(
            name="KA-PASS",
            altitude_km=550.0,
            frequency_ghz=26.5,
            tx_power_w=12.0,
            tx_antenna_gain_dbi=25.0,
            rx_antenna_gain_dbi=49.0,
            rx_system_noise_temp_k=240.0,
            data_rate_bps=300e6,
            bandwidth_hz=200e6,
            required_eb_n0_db=6.0,
        )

        clear = simulate_pass_window(cfg, pass_duration_s=600.0, step_s=30.0, rain_rate_mm_hr=0.0)
        heavy_rain = simulate_pass_window(cfg, pass_duration_s=600.0, step_s=30.0, rain_rate_mm_hr=30.0)

        self.assertEqual(len(clear.samples), 21)
        self.assertGreater(clear.peak_margin_db, clear.min_margin_db)
        self.assertGreater(clear.peak_eb_n0_db, heavy_rain.peak_eb_n0_db)
        self.assertGreaterEqual(clear.total_data_volume_mbytes, heavy_rain.total_data_volume_mbytes)

        md = format_pass_report([clear, heavy_rain])
        self.assertIn("## Satellite RF Link-Budget Pass Margin Summary", md)
        self.assertIn("`KA-PASS`", md)

    def test_cli_markdown_and_json_output(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as tmpdir:
            out_json = Path(tmpdir) / "pass.json"
            proc = subprocess.run(
                [sys.executable, "-m", "src.cli", "--format", "json", "--out", str(out_json)],
                cwd=repo_root,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0)
            payload = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(len(payload), 4)
            self.assertEqual(payload[0]["link_name"], "LEO-S-Band-TT&C")
            self.assertGreater(payload[2]["peak_margin_db"], payload[3]["peak_margin_db"])


if __name__ == "__main__":
    unittest.main()
