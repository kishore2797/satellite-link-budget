# satellite-link-budget

[![CI](https://github.com/kishore2797/satellite-link-budget/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Zero-dependency **Python 3** RF satellite link-budget calculator and overhead pass-window $E_b/N_0$ margin simulator.

---

## Architecture

```mermaid
flowchart LR
  Cfg["LinkConfig<br/>(Orbit · Freq · EIRP · G/T · Rate)"] --> Geo["Slant Range & FSPL<br/>(compute_slant_range_km · compute_fspl_db)"]
  Geo --> Atm["Atmospheric & Rain Fade<br/>(elevation airmass + power-law attenuation)"]
  Atm --> Budget["Link Solver<br/>(C/N0 · Eb/N0 · Margin · Shannon Capacity)"]
  Budget --> Pass["Pass-Window Simulator<br/>(Availability % · Delivered Data Volume MB)"]
```

---

## Link Physics & Formulas

- **Slant Range ($R_s$)**: Spherical Earth geometry from altitude $h$ and ground elevation $\epsilon$:
  $$R_s = \sqrt{(R_E + h)^2 - R_E^2\cos^2\epsilon} - R_E\sin\epsilon$$
- **Free-Space Path Loss (FSPL)**: $20\log_{10}(4\pi R_s f / c)$
- **Atmospheric & Rain Attenuation**: Elevation airmass $\csc(\max(\epsilon, 5^\circ))$ scaling gaseous absorption plus S/X/Ka-band power-law rain fade.
- **Carrier-to-Noise Density & $E_b/N_0$**:
  $$C/N_0 = \text{EIRP} - L_{\text{path}} + G/T - k_B, \quad E_b/N_0 = C/N_0 - 10\log_{10}(R_b) - L_{\text{impl}}$$
- **Shannon Capacity**: $C = B\log_2(1 + \text{SNR})$ alongside pass availability (%) and delivered megabytes.

---

## Usage

### Python API

```python
from src.link_budget import LinkConfig, calculate_link_budget, simulate_pass_window

cfg = LinkConfig(
    name="LEO-X-Band",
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

snapshot = calculate_link_budget(cfg, elevation_deg=35.0)
print(snapshot.eb_n0_db, snapshot.link_margin_db, snapshot.link_closed)

pass_sim = simulate_pass_window(cfg, pass_duration_s=600.0, step_s=30.0)
print(pass_sim.availability_pct, pass_sim.total_data_volume_mbytes)
```

### CLI Pass-Profile Simulator

```bash
python3 -m src.cli
python3 -m src.cli --format json --out pass_budget.json
```

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## License

[MIT](./LICENSE)
