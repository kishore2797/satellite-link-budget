"""RF satellite link-budget physics and overhead pass-window margin simulator."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import math
from typing import Any

EARTH_RADIUS_KM = 6378.137
SPEED_OF_LIGHT_M_S = 299792458.0
BOLTZMANN_K_J_K = 1.380649e-23
BOLTZMANN_DBW_HZ_K = 10.0 * math.log10(BOLTZMANN_K_J_K)


@dataclass(frozen=True)
class LinkConfig:
    """Spacecraft-to-ground RF link configuration parameters."""

    name: str
    altitude_km: float
    frequency_ghz: float
    tx_power_w: float
    tx_antenna_gain_dbi: float
    rx_antenna_gain_dbi: float
    rx_system_noise_temp_k: float
    data_rate_bps: float
    required_eb_n0_db: float = 4.5
    tx_line_loss_db: float = 1.0
    implementation_loss_db: float = 1.5
    pointing_loss_db: float = 0.5
    polarization_loss_db: float = 0.3
    bandwidth_hz: float | None = None
    rain_rate_mm_hr: float = 0.0

    def __post_init__(self) -> None:
        if self.altitude_km <= 0:
            raise ValueError("altitude_km must be positive")
        if self.frequency_ghz <= 0:
            raise ValueError("frequency_ghz must be positive")
        if self.tx_power_w <= 0:
            raise ValueError("tx_power_w must be positive")
        if self.rx_system_noise_temp_k <= 0:
            raise ValueError("rx_system_noise_temp_k must be positive")
        if self.data_rate_bps <= 0:
            raise ValueError("data_rate_bps must be positive")
        if self.bandwidth_hz is not None and self.bandwidth_hz <= 0:
            raise ValueError("bandwidth_hz must be positive")
        if self.rain_rate_mm_hr < 0:
            raise ValueError("rain_rate_mm_hr must be >= 0")

    @property
    def effective_bandwidth_hz(self) -> float:
        return self.bandwidth_hz if self.bandwidth_hz is not None else self.data_rate_bps


@dataclass(frozen=True)
class LinkBudgetResult:
    """Point-in-time RF link-budget metrics at a given elevation angle."""

    link_name: str
    elevation_deg: float
    slant_range_km: float
    eirp_dbw: float
    fspl_db: float
    atmospheric_loss_db: float
    rain_loss_db: float
    total_path_loss_db: float
    rx_isotropic_power_dbw: float
    rx_g_over_t_db_k: float
    c_over_n0_dbhz: float
    eb_n0_db: float
    required_eb_n0_db: float
    link_margin_db: float
    snr_db: float
    spectral_efficiency_bps_hz: float
    shannon_capacity_bps: float
    link_closed: bool


@dataclass(frozen=True)
class PassSample:
    """Single time sample during an overhead satellite pass."""

    t_s: float
    elevation_deg: float
    slant_range_km: float
    fspl_db: float
    atmospheric_and_rain_loss_db: float
    eb_n0_db: float
    link_margin_db: float
    link_closed: bool


@dataclass(frozen=True)
class PassSimulationResult:
    """Aggregated overhead pass-window link performance and data delivery."""

    link_name: str
    frequency_ghz: float
    altitude_km: float
    rain_rate_mm_hr: float
    pass_duration_s: float
    min_elevation_deg: float
    max_elevation_deg: float
    min_margin_db: float
    peak_margin_db: float
    peak_eb_n0_db: float
    peak_shannon_capacity_mbps: float
    closed_duration_s: float
    availability_pct: float
    total_data_volume_mbytes: float
    samples: list[PassSample] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)


def compute_slant_range_km(
    altitude_km: float,
    elevation_deg: float,
    earth_radius_km: float = EARTH_RADIUS_KM,
) -> float:
    """Compute geometric slant range (km) from ground station to satellite."""
    if altitude_km <= 0:
        raise ValueError("altitude_km must be positive")
    if not (0.0 <= elevation_deg <= 90.0):
        raise ValueError("elevation_deg must be in [0, 90]")

    el_rad = math.radians(elevation_deg)
    sin_el = math.sin(el_rad)
    cos_el = math.cos(el_rad)
    orbit_radius = earth_radius_km + altitude_km
    radicand = (orbit_radius ** 2) - (earth_radius_km * cos_el) ** 2
    return math.sqrt(max(0.0, radicand)) - earth_radius_km * sin_el


def compute_fspl_db(slant_range_km: float, frequency_ghz: float) -> float:
    """Compute Free-Space Path Loss (dB) from slant range (km) and frequency (GHz)."""
    if slant_range_km <= 0 or frequency_ghz <= 0:
        raise ValueError("slant_range_km and frequency_ghz must be positive")
    distance_m = slant_range_km * 1000.0
    freq_hz = frequency_ghz * 1e9
    ratio = (4.0 * math.pi * distance_m * freq_hz) / SPEED_OF_LIGHT_M_S
    return 20.0 * math.log10(ratio)


def compute_atmospheric_and_rain_loss_db(
    elevation_deg: float,
    frequency_ghz: float,
    rain_rate_mm_hr: float = 0.0,
) -> tuple[float, float]:
    """Estimate elevation-dependent gaseous atmospheric loss and rain fade (dB)."""
    if not (0.0 <= elevation_deg <= 90.0):
        raise ValueError("elevation_deg must be in [0, 90]")
    if rain_rate_mm_hr < 0:
        raise ValueError("rain_rate_mm_hr must be >= 0")

    # Clamp effective airmass at 5 deg elevation to avoid infinite secant at horizon
    airmass = 1.0 / math.sin(math.radians(max(5.0, elevation_deg)))

    # Zenith gaseous attenuation increases smoothly from S-band -> X-band -> Ka-band
    zenith_gas_db = 0.04 + 0.008 * frequency_ghz
    atm_loss_db = zenith_gas_db * airmass

    if rain_rate_mm_hr <= 0.0:
        return round(atm_loss_db, 4), 0.0

    # Power-law rain specific attenuation k * R^alpha scaled over effective slant rain height
    if frequency_ghz < 4.0:
        k, alpha = 0.00015, 0.92
    elif frequency_ghz < 12.0:
        k, alpha = 0.0065, 1.15
    else:
        k, alpha = 0.085, 1.05

    effective_rain_path_km = 3.2 * airmass
    rain_loss_db = k * (rain_rate_mm_hr ** alpha) * effective_rain_path_km
    return round(atm_loss_db, 4), round(rain_loss_db, 4)


def calculate_link_budget(
    config: LinkConfig,
    elevation_deg: float,
    rain_rate_mm_hr: float | None = None,
) -> LinkBudgetResult:
    """Evaluate complete RF link budget and Shannon metrics at `elevation_deg`."""
    effective_rain = (
        config.rain_rate_mm_hr if rain_rate_mm_hr is None else rain_rate_mm_hr
    )
    tx_power_dbw = 10.0 * math.log10(config.tx_power_w)
    eirp_dbw = tx_power_dbw + config.tx_antenna_gain_dbi - config.tx_line_loss_db

    slant_range_km = compute_slant_range_km(config.altitude_km, elevation_deg)
    fspl_db = compute_fspl_db(slant_range_km, config.frequency_ghz)
    atm_loss_db, rain_loss_db = compute_atmospheric_and_rain_loss_db(
        elevation_deg, config.frequency_ghz, rain_rate_mm_hr=effective_rain
    )
    total_path_loss_db = (
        fspl_db
        + atm_loss_db
        + rain_loss_db
        + config.pointing_loss_db
        + config.polarization_loss_db
    )

    rx_isotropic_power_dbw = eirp_dbw - total_path_loss_db
    rx_g_over_t_db_k = (
        config.rx_antenna_gain_dbi - 10.0 * math.log10(config.rx_system_noise_temp_k)
    )
    c_over_n0_dbhz = rx_isotropic_power_dbw + rx_g_over_t_db_k - BOLTZMANN_DBW_HZ_K

    eb_n0_db = (
        c_over_n0_dbhz
        - 10.0 * math.log10(config.data_rate_bps)
        - config.implementation_loss_db
    )
    link_margin_db = eb_n0_db - config.required_eb_n0_db

    bw_hz = config.effective_bandwidth_hz
    snr_db = c_over_n0_dbhz - 10.0 * math.log10(bw_hz)
    snr_linear = 10.0 ** (snr_db / 10.0)
    shannon_capacity_bps = bw_hz * math.log2(1.0 + snr_linear)
    spectral_efficiency = config.data_rate_bps / bw_hz

    return LinkBudgetResult(
        link_name=config.name,
        elevation_deg=round(elevation_deg, 2),
        slant_range_km=round(slant_range_km, 3),
        eirp_dbw=round(eirp_dbw, 3),
        fspl_db=round(fspl_db, 3),
        atmospheric_loss_db=round(atm_loss_db, 3),
        rain_loss_db=round(rain_loss_db, 3),
        total_path_loss_db=round(total_path_loss_db, 3),
        rx_isotropic_power_dbw=round(rx_isotropic_power_dbw, 3),
        rx_g_over_t_db_k=round(rx_g_over_t_db_k, 3),
        c_over_n0_dbhz=round(c_over_n0_dbhz, 3),
        eb_n0_db=round(eb_n0_db, 3),
        required_eb_n0_db=config.required_eb_n0_db,
        link_margin_db=round(link_margin_db, 3),
        snr_db=round(snr_db, 3),
        spectral_efficiency_bps_hz=round(spectral_efficiency, 4),
        shannon_capacity_bps=round(shannon_capacity_bps, 2),
        link_closed=link_margin_db >= 0.0,
    )


def simulate_pass_window(
    config: LinkConfig,
    min_elevation_deg: float = 5.0,
    max_elevation_deg: float = 80.0,
    pass_duration_s: float = 600.0,
    step_s: float = 30.0,
    rain_rate_mm_hr: float | None = None,
) -> PassSimulationResult:
    """Simulate a symmetric ground-station pass and track margin & data volume."""
    if not (0.0 <= min_elevation_deg <= max_elevation_deg <= 90.0):
        raise ValueError("Elevation bounds must satisfy 0 <= min <= max <= 90")
    if pass_duration_s <= 0 or step_s <= 0:
        raise ValueError("pass_duration_s and step_s must be positive")

    effective_rain = (
        config.rain_rate_mm_hr if rain_rate_mm_hr is None else rain_rate_mm_hr
    )
    steps = max(2, int(round(pass_duration_s / step_s)))
    dt = pass_duration_s / steps

    samples: list[PassSample] = []
    peak_shannon_bps = 0.0

    for i in range(steps + 1):
        t_s = i * dt
        el = min_elevation_deg + (max_elevation_deg - min_elevation_deg) * math.sin(
            math.pi * (t_s / pass_duration_s)
        )
        res = calculate_link_budget(config, el, rain_rate_mm_hr=effective_rain)
        peak_shannon_bps = max(peak_shannon_bps, res.shannon_capacity_bps)
        samples.append(
            PassSample(
                t_s=round(t_s, 2),
                elevation_deg=res.elevation_deg,
                slant_range_km=res.slant_range_km,
                fspl_db=res.fspl_db,
                atmospheric_and_rain_loss_db=round(
                    res.atmospheric_loss_db + res.rain_loss_db, 3
                ),
                eb_n0_db=res.eb_n0_db,
                link_margin_db=res.link_margin_db,
                link_closed=res.link_closed,
            )
        )

    closed_steps = sum(1 for s in samples[:-1] if s.link_closed)
    closed_duration_s = closed_steps * dt
    availability_pct = (closed_duration_s / pass_duration_s) * 100.0
    total_mbytes = (config.data_rate_bps * closed_duration_s) / 8.0 / 1e6

    return PassSimulationResult(
        link_name=config.name,
        frequency_ghz=config.frequency_ghz,
        altitude_km=config.altitude_km,
        rain_rate_mm_hr=effective_rain,
        pass_duration_s=pass_duration_s,
        min_elevation_deg=min_elevation_deg,
        max_elevation_deg=max_elevation_deg,
        min_margin_db=round(min(s.link_margin_db for s in samples), 3),
        peak_margin_db=round(max(s.link_margin_db for s in samples), 3),
        peak_eb_n0_db=round(max(s.eb_n0_db for s in samples), 3),
        peak_shannon_capacity_mbps=round(peak_shannon_bps / 1e6, 3),
        closed_duration_s=round(closed_duration_s, 2),
        availability_pct=round(availability_pct, 2),
        total_data_volume_mbytes=round(total_mbytes, 2),
        samples=samples,
    )


def format_pass_report(results: list[PassSimulationResult]) -> str:
    """Render pass-window simulation comparisons as a Markdown summary table."""
    lines = [
        "## Satellite RF Link-Budget Pass Margin Summary",
        "",
        "| Link | Freq (GHz) | Rain (mm/h) | Min Margin (dB) | Peak Margin (dB) | Peak Eb/N0 (dB) | Peak Shannon (Mbps) | Pass Availability | Delivered (MB) |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in results:
        lines.append(
            f"| `{r.link_name}` | {r.frequency_ghz:.2f} | {r.rain_rate_mm_hr:.1f} | "
            f"{r.min_margin_db:+.2f} | {r.peak_margin_db:+.2f} | {r.peak_eb_n0_db:.2f} | "
            f"{r.peak_shannon_capacity_mbps:.2f} | {r.availability_pct:.1f}% | {r.total_data_volume_mbytes:.2f} |"
        )
    return "\n".join(lines)
