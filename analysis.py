"""Socle modulaire pour les futurs calculs statistiques et courbes de tendance.

Ce module définit les structures de données et les calculateurs extensibles
pour l'analyse statistique descriptive et l'ajustement de courbes de tendance
(linéaire, polynomiale, exponentielle, moyenne mobile, etc.).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional, Sequence

import numpy as np
import pandas as pd


TrendType = Literal["linear", "polynomial", "moving_average", "exponential", "time_constant"]
TrendScope = Literal["full", "visible", "interval"]

TREND_TYPE_LABELS: dict[TrendType, str] = {
    "linear": "Linéaire",
    "polynomial": "Polynomiale",
    "exponential": "Exponentielle",
    "moving_average": "Moyenne mobile",
    "time_constant": "Constante de temps τ",
}

TREND_SCOPE_LABELS: dict[TrendScope, str] = {
    "full": "Complète",
    "visible": "Zone zoomée",
    "interval": "Intervalle",
}

_SUPERSCRIPTS = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


@dataclass(frozen=True)
class ChannelStatistics:
    """Statistiques descriptives d'une voie numérique."""

    name: str
    count: int
    minimum: float
    maximum: float
    mean: float
    median: float
    std_dev: float
    variance: float
    q25: float
    q75: float


@dataclass
class TrendlineSpec:
    """Spécification utilisateur d'une courbe de tendance à calculer."""

    channel_name: str
    trend_type: TrendType
    degree: int = 2
    window: int = 5
    use_interval: bool = False
    scope: TrendScope = "full"
    fixed_x_range: Optional[tuple[float, float]] = None
    color: Optional[str] = None


@dataclass(frozen=True)
class TrendlineResult:
    """Résultat calculé d'une courbe de tendance prêt pour le tracé et l'affichage."""

    channel_name: str
    trend_type: TrendType
    x_values: np.ndarray
    y_values: np.ndarray
    equation_label: str
    r_squared: Optional[float] = None
    y_axis: str = "y1"
    color: Optional[str] = None
    degree: int = 2
    window: int = 5
    point_count: int = 0
    use_interval: bool = False
    scope: TrendScope = "full"
    tau: Optional[float] = None
    tau_unit: str = ""
    y0: Optional[float] = None
    y_inf: Optional[float] = None
    tau_point: Optional[tuple[object, float]] = None


def compute_descriptive_stats(name: str, values: np.ndarray) -> Optional[ChannelStatistics]:
    """Calcule les statistiques descriptives de base sur les valeurs finies."""
    arr = np.asarray(values, dtype=float)
    finite = arr[np.isfinite(arr)]
    if finite.size == 0:
        return None

    ddof = 1 if finite.size > 1 else 0
    return ChannelStatistics(
        name=name,
        count=int(finite.size),
        minimum=float(np.min(finite)),
        maximum=float(np.max(finite)),
        mean=float(np.mean(finite)),
        median=float(np.median(finite)),
        std_dev=float(np.std(finite, ddof=ddof)),
        variance=float(np.var(finite, ddof=ddof)),
        q25=float(np.percentile(finite, 25)),
        q75=float(np.percentile(finite, 75)),
    )


@dataclass(frozen=True)
class IntervalCurveResult:
    """Résultats statistiques et pente d'une courbe sur un intervalle sélectionné."""

    channel_name: str
    point_count: int
    minimum: Optional[float]
    maximum: Optional[float]
    mean: Optional[float]
    slope: Optional[float]
    intercept: Optional[float]
    r_squared: Optional[float]


def compute_interval_stats(
    channel_name: str,
    x_values: np.ndarray | pd.Series,
    y_values: np.ndarray | pd.Series,
    x_min: float,
    x_max: float,
    is_datetime_x: bool = False,
) -> IntervalCurveResult:
    """Calcule min, max, moyenne et pente (régression linéaire) sur [x_min, x_max].

    Lorsque l'axe X est temporel (datetime), `x_min` et `x_max` sont exprimés en
    numéros de dates Matplotlib (jours), et la pente est calculée en unités Y / seconde.
    """
    low, high = (x_min, x_max) if x_min <= x_max else (x_max, x_min)
    y_arr = np.asarray(y_values, dtype=float)

    if is_datetime_x:
        import matplotlib.dates as mdates

        x_series = pd.to_datetime(x_values, errors="coerce")
        valid_dt = x_series.notna() & np.isfinite(y_arr)
        if not np.any(valid_dt):
            return IntervalCurveResult(channel_name, 0, None, None, None, None, None, None)

        x_num = mdates.date2num(x_series[valid_dt].dt.to_pydatetime())
        y_valid = y_arr[valid_dt]
        mask = (x_num >= low) & (x_num <= high)
        x_sel_days = x_num[mask]
        y_sel = y_valid[mask]
        if y_sel.size == 0:
            return IntervalCurveResult(channel_name, 0, None, None, None, None, None, None)
        # Conversion en secondes relatives pour obtenir une pente en [Y]/s
        x_sel = (x_sel_days - x_sel_days[0]) * 86400.0
    else:
        x_arr = np.asarray(x_values, dtype=float)
        mask = np.isfinite(x_arr) & np.isfinite(y_arr) & (x_arr >= low) & (x_arr <= high)
        x_sel = x_arr[mask]
        y_sel = y_arr[mask]

    count = int(y_sel.size)
    if count == 0:
        return IntervalCurveResult(channel_name, 0, None, None, None, None, None, None)

    minimum = float(np.min(y_sel))
    maximum = float(np.max(y_sel))
    mean = float(np.mean(y_sel))

    slope: Optional[float] = None
    intercept: Optional[float] = None
    r_squared: Optional[float] = None

    if count >= 2 and np.ptp(x_sel) > 0:
        # Centrage de X pour éviter tout problème de conditionnement numérique
        x_mean = float(np.mean(x_sel))
        y_mean = float(np.mean(y_sel))
        dx = x_sel - x_mean
        dy = y_sel - y_mean
        ss_xx = float(np.dot(dx, dx))
        if ss_xx > 0:
            slope = float(np.dot(dx, dy) / ss_xx)
            intercept = y_mean - slope * x_mean
            y_pred = slope * dx + y_mean
            ss_tot = float(np.dot(dy, dy))
            if ss_tot > 0:
                ss_res = float(np.sum((y_sel - y_pred) ** 2))
                r_squared = max(0.0, 1.0 - ss_res / ss_tot)
            else:
                r_squared = 1.0

    return IntervalCurveResult(
        channel_name=channel_name,
        point_count=count,
        minimum=minimum,
        maximum=maximum,
        mean=mean,
        slope=slope,
        intercept=intercept,
        r_squared=r_squared,
    )


def format_interval_report(
    x_label: str,
    x_start_str: str,
    x_end_str: str,
    slope_unit_suffix: str,
    results: Sequence[IntervalCurveResult],
    decimal_sep: str = ".",
) -> str:
    """Formate les résultats de l'intervalle avec séparateur ';' pour tableur."""
    def _fmt(val: float, spec: str) -> str:
        s = format(val, spec)
        return s.replace(".", ",") if decimal_sep == "," else s

    counts = sorted({r.point_count for r in results if r.point_count > 0})
    if not counts:
        pts_summary = "0"
    elif len(counts) == 1:
        pts_summary = str(counts[0])
    else:
        pts_summary = f"{counts[0]}..{counts[-1]}"

    start_fmt = x_start_str.replace(".", ",") if decimal_sep == "," else x_start_str
    end_fmt = x_end_str.replace(".", ",") if decimal_sep == "," else x_end_str

    lines = [
        f"Intervalle ({x_label});[{start_fmt} - {end_fmt}];Nombre de points;{pts_summary}",
        f"Pente exprimée en;unités_Y {slope_unit_suffix}".strip(),
        "Voie;Moyenne;Min;Max;Pente;R²",
    ]
    if not results:
        lines.append("Aucune courbe cochée;;;;;")
        return "\n".join(lines)

    for res in results:
        if res.point_count == 0 or res.mean is None or res.minimum is None or res.maximum is None:
            lines.append(f"{res.channel_name};aucun point;;;;")
            continue

        slope_txt = _fmt(res.slope, ".6g") if res.slope is not None else "N/D"
        r2_txt = _fmt(res.r_squared, ".4f") if res.r_squared is not None else "N/D"
        lines.append(
            f"{res.channel_name};"
            f"{_fmt(res.mean, '.6g')};"
            f"{_fmt(res.minimum, '.6g')};"
            f"{_fmt(res.maximum, '.6g')};"
            f"{slope_txt};"
            f"{r2_txt}"
        )

    return "\n".join(lines)


def compute_r_squared(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Calcule le coefficient de détermination R² entre valeurs observées et prédites."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    mask = np.isfinite(yt) & np.isfinite(yp)
    if not np.any(mask):
        return 0.0
    yt = yt[mask]
    yp = yp[mask]
    ss_res = float(np.sum((yt - yp) ** 2))
    ss_tot = float(np.sum((yt - float(np.mean(yt))) ** 2))
    if ss_tot <= 0.0:
        return 1.0 if ss_res <= 1e-18 else 0.0
    return max(0.0, 1.0 - ss_res / ss_tot)


def _fmt_coeff(val: float, spec: str = ".4g") -> str:
    if abs(val) < 1e-12:
        return "0"
    return format(val, spec)


def _format_polynomial_equation(coeffs_low_to_high: Sequence[float], x_sym: str = "x") -> str:
    """Formate un polynôme c0 + c1*x + c2*x² + ... en écriture décroissante lisible."""
    deg = len(coeffs_low_to_high) - 1
    terms: list[str] = []
    for power in range(deg, -1, -1):
        c = float(coeffs_low_to_high[power])
        if abs(c) < 1e-12 and (terms or power > 0):
            continue
        sign = "-" if c < 0 else "+"
        mag = _fmt_coeff(abs(c))
        if power == 0:
            body = mag
        elif power == 1:
            body = f"{mag}·{x_sym}"
        else:
            sup = str(power).translate(_SUPERSCRIPTS)
            body = f"{mag}·{x_sym}{sup}"
        if not terms:
            terms.append(f"-{body}" if sign == "-" else body)
        else:
            terms.append(f" {sign} {body}")
    if not terms:
        return "y = 0"
    return "y = " + "".join(terms)


def compute_trendline(
    channel_name: str,
    x_values: np.ndarray | pd.Series,
    y_values: np.ndarray | pd.Series,
    trend_type: TrendType,
    *,
    degree: int = 2,
    window: int = 5,
    x_range: Optional[tuple[float, float]] = None,
    is_datetime_x: bool = False,
    y_axis: str = "y1",
    color: Optional[str] = None,
    scope: TrendScope = "full",
    x_unit: str = "",
) -> TrendlineResult:
    """Calcule une courbe de tendance (linéaire, polynomiale, exponentielle, moyenne mobile).

    Retourne un `TrendlineResult` contenant les coordonnées tracées, l'équation formatée et R².
    Lève `ValueError` si les données sont insuffisantes ou incompatibles.
    """
    y_arr = np.asarray(y_values, dtype=float)
    x_origin_num: Optional[float] = None
    x_sym = "x"

    if is_datetime_x:
        import matplotlib.dates as mdates

        x_series = pd.to_datetime(x_values, errors="coerce")
        valid_dt = x_series.notna() & np.isfinite(y_arr)
        if not np.any(valid_dt):
            raise ValueError(f"Aucune donnée valide pour la voie « {channel_name} ».")
        x_num = mdates.date2num(x_series[valid_dt].dt.to_pydatetime())
        y_clean = y_arr[valid_dt]
        if x_range is not None:
            low, high = min(x_range), max(x_range)
            mask = (x_num >= low) & (x_num <= high)
            x_num = x_num[mask]
            y_clean = y_clean[mask]
        if y_clean.size < 2:
            raise ValueError(f"Au moins 2 points valides sont nécessaires pour « {channel_name} ».")
        order = np.argsort(x_num)
        x_num = x_num[order]
        y_clean = y_clean[order]
        x_origin_num = float(x_num[0])
        # Travail en secondes relatives pour un bon conditionnement numérique
        x_fit = (x_num - x_origin_num) * 86400.0
        x_sym = "Δt"
    else:
        x_arr = np.asarray(x_values, dtype=float)
        mask = np.isfinite(x_arr) & np.isfinite(y_arr)
        if x_range is not None:
            low, high = min(x_range), max(x_range)
            mask = mask & (x_arr >= low) & (x_arr <= high)
        x_fit = x_arr[mask]
        y_clean = y_arr[mask]
        if y_clean.size < 2:
            raise ValueError(f"Au moins 2 points valides sont nécessaires pour « {channel_name} ».")
        order = np.argsort(x_fit)
        x_fit = x_fit[order]
        y_clean = y_clean[order]

    point_count = int(y_clean.size)
    eff_scope: TrendScope = scope if (x_range is not None or scope == "full") else "full"
    if x_range is not None and eff_scope == "full":
        eff_scope = "interval"
    use_interval = eff_scope == "interval"

    def _to_plot_x(x_grid: np.ndarray) -> np.ndarray:
        if is_datetime_x and x_origin_num is not None:
            import matplotlib.dates as mdates

            dts = [dt.replace(tzinfo=None) for dt in mdates.num2date(x_origin_num + x_grid / 86400.0)]
            return np.asarray(dts, dtype=object)
        return x_grid

    if trend_type == "linear":
        if np.ptp(x_fit) <= 0:
            raise ValueError("Les abscisses sont identiques : impossible de calculer une régression linéaire.")
        x_mean = float(np.mean(x_fit))
        y_mean = float(np.mean(y_clean))
        dx = x_fit - x_mean
        dy = y_clean - y_mean
        slope = float(np.dot(dx, dy) / np.dot(dx, dx))
        intercept = y_mean - slope * x_mean
        y_pred = slope * x_fit + intercept
        r2 = compute_r_squared(y_clean, y_pred)

        x_grid = np.linspace(float(x_fit[0]), float(x_fit[-1]), 200)
        y_grid = slope * x_grid + intercept
        eq = _format_polynomial_equation([intercept, slope], x_sym=x_sym)
        return TrendlineResult(
            channel_name=channel_name,
            trend_type="linear",
            x_values=_to_plot_x(x_grid),
            y_values=y_grid,
            equation_label=eq,
            r_squared=r2,
            y_axis=y_axis,
            color=color,
            degree=1,
            point_count=point_count,
            use_interval=use_interval,
            scope=eff_scope,
        )

    if trend_type == "polynomial":
        deg = max(2, min(6, int(degree)))
        unique_x = np.unique(x_fit)
        if unique_x.size < deg + 1:
            raise ValueError(
                f"La régression polynomiale de degré {deg} nécessite au moins {deg + 1} abscisses distinctes."
            )
        poly = np.polynomial.Polynomial.fit(x_fit, y_clean, deg=deg).convert()
        coeffs = poly.coef  # ordre croissant c0, c1, ..., cd
        y_pred = poly(x_fit)
        r2 = compute_r_squared(y_clean, y_pred)

        x_grid = np.linspace(float(x_fit[0]), float(x_fit[-1]), 250)
        y_grid = poly(x_grid)
        eq = _format_polynomial_equation(coeffs, x_sym=x_sym)
        return TrendlineResult(
            channel_name=channel_name,
            trend_type="polynomial",
            x_values=_to_plot_x(x_grid),
            y_values=y_grid,
            equation_label=eq,
            r_squared=r2,
            y_axis=y_axis,
            color=color,
            degree=deg,
            point_count=point_count,
            use_interval=use_interval,
            scope=eff_scope,
        )

    if trend_type == "exponential":
        pos_mask = y_clean > 0
        x_pos = x_fit[pos_mask]
        y_pos = y_clean[pos_mask]
        if y_pos.size < 2 or np.ptp(x_pos) <= 0:
            raise ValueError(
                f"La régression exponentielle sur « {channel_name} » nécessite au moins 2 points strictement positifs (Y > 0)."
            )
        # Décalage de X pour éviter les débordements numériques de exp(b*x)
        x0 = float(x_pos[0])
        dx = x_pos - x0
        span = float(np.ptp(dx))
        dx_norm = dx / span

        log_y = np.log(y_pos)
        b_norm_init, ln_a0_init = np.polyfit(dx_norm, log_y, 1)
        a0_init = float(np.exp(np.clip(ln_a0_init, -500.0, 500.0)))
        a0 = a0_init
        b_rate = float(b_norm_init / span)

        try:
            from scipy.optimize import curve_fit

            def _exp_model(u: np.ndarray, a_p: float, b_p: float) -> np.ndarray:
                return a_p * np.exp(np.clip(b_p * u, -500.0, 500.0))

            popt, _ = curve_fit(
                _exp_model,
                dx_norm,
                y_pos,
                p0=[a0_init, float(b_norm_init)],
                maxfev=5000,
            )
            a0 = float(popt[0])
            b_rate = float(popt[1] / span)
        except Exception:
            pass

        y_pred = a0 * np.exp(np.clip(b_rate * (x_pos - x0), -500.0, 500.0))
        r2 = compute_r_squared(y_pos, y_pred)

        x_grid = np.linspace(float(x_pos[0]), float(x_pos[-1]), 250)
        y_grid = a0 * np.exp(np.clip(b_rate * (x_grid - x0), -500.0, 500.0))

        # Expression ramenée à y = a·e^(b·x) si numériquement stable
        shift_exp = -b_rate * x0
        if abs(x0) <= 1e-12 or abs(shift_exp) <= 500.0:
            a_global = a0 * float(np.exp(shift_exp))
            if np.isfinite(a_global) and a_global != 0.0:
                eq = f"y = {_fmt_coeff(a_global)}·e^({_fmt_coeff(b_rate)}·{x_sym})"
            else:
                eq = f"y = {_fmt_coeff(a0)}·e^({_fmt_coeff(b_rate)}·({x_sym} - {_fmt_coeff(x0)}))"
        else:
            eq = f"y = {_fmt_coeff(a0)}·e^({_fmt_coeff(b_rate)}·({x_sym} - {_fmt_coeff(x0)}))"

        return TrendlineResult(
            channel_name=channel_name,
            trend_type="exponential",
            x_values=_to_plot_x(x_grid),
            y_values=y_grid,
            equation_label=eq,
            r_squared=r2,
            y_axis=y_axis,
            color=color,
            point_count=int(y_pos.size),
            use_interval=use_interval,
            scope=eff_scope,
        )

    if trend_type == "moving_average":
        win = max(2, min(int(window), point_count))
        y_ma = pd.Series(y_clean).rolling(window=win, center=True, min_periods=1).mean().to_numpy(dtype=float)
        r2 = compute_r_squared(y_clean, y_ma)
        eq = f"Moy. mobile (n = {win})"
        return TrendlineResult(
            channel_name=channel_name,
            trend_type="moving_average",
            x_values=_to_plot_x(x_fit),
            y_values=y_ma,
            equation_label=eq,
            r_squared=r2,
            y_axis=y_axis,
            color=color,
            window=win,
            point_count=point_count,
            use_interval=use_interval,
            scope=eff_scope,
        )

    if trend_type == "time_constant":
        if point_count < 4 or np.ptp(x_fit) <= 0:
            raise ValueError(
                f"La détermination de constante de temps sur « {channel_name} » nécessite au moins 4 points valides."
            )
        from scipy.optimize import curve_fit

        x0 = float(x_fit[0])
        span = float(np.ptp(x_fit))
        u = (x_fit - x0) / span  # u in [0, 1]

        def _cap_model(u_arr: np.ndarray, y_inf_p: float, amp_p: float, tau_n_p: float) -> np.ndarray:
            return y_inf_p + amp_p * np.exp(-np.clip(u_arr / tau_n_p, 0.0, 500.0))

        k = max(1, min(5, point_count // 10))
        y_start_est = float(np.median(y_clean[:k]))
        y_end_est = float(np.median(y_clean[-k:]))
        y_mid_est = float(np.interp(0.5, u, y_clean))

        candidates: list[tuple[float, float, float]] = []
        # Estimateur analytique à 3 points (u = 0, 0.5, 1) utile même si le régime permanent n'est pas atteint
        dy1 = y_mid_est - y_start_est
        dy2 = y_end_est - y_mid_est
        if abs(dy1) > 1e-12:
            ratio = dy2 / dy1
            if 0.02 < ratio < 0.98:
                tau_3pt = float(-0.5 / np.log(ratio))
                y_inf_3pt = y_start_est + dy1 / (1.0 - ratio)
                candidates.append((y_inf_3pt, y_start_est - y_inf_3pt, max(1e-3, min(50.0, tau_3pt))))

        # Estimateur par franchissement de 63.2 % de l'amplitude observée
        delta_obs = y_end_est - y_start_est
        if abs(delta_obs) > 1e-12:
            target_63 = y_start_est + 0.6321205588 * delta_obs
            if delta_obs > 0:
                idx63 = np.where(y_clean >= target_63)[0]
            else:
                idx63 = np.where(y_clean <= target_63)[0]
            if idx63.size > 0 and u[idx63[0]] > 1e-3:
                candidates.append((y_end_est, y_start_est - y_end_est, float(u[idx63[0]])))

        for tau_guess in (0.15, 0.4, 1.0, 2.5):
            candidates.append((y_end_est, y_start_est - y_end_est, tau_guess))

        best_popt: Optional[np.ndarray] = None
        best_sse = float("inf")
        for y_inf_0, amp_0, tau_0 in candidates:
            try:
                popt, _ = curve_fit(
                    _cap_model,
                    u,
                    y_clean,
                    p0=[y_inf_0, amp_0, tau_0],
                    bounds=([-np.inf, -np.inf, 1e-4], [np.inf, np.inf, 100.0]),
                    maxfev=8000,
                )
                pred = _cap_model(u, float(popt[0]), float(popt[1]), float(popt[2]))
                sse = float(np.sum((y_clean - pred) ** 2))
                if np.isfinite(sse) and sse < best_sse:
                    best_sse = sse
                    best_popt = popt
            except Exception:
                continue

        if best_popt is None:
            raise ValueError(
                f"Impossible d'ajuster un modèle du 1er ordre (constante de temps τ) sur « {channel_name} »."
            )

        y_inf_val = float(best_popt[0])
        amp_val = float(best_popt[1])
        tau_val = float(best_popt[2]) * span
        y0_val = y_inf_val + amp_val

        y_pred = _cap_model(u, y_inf_val, amp_val, float(best_popt[2]))
        r2 = compute_r_squared(y_clean, y_pred)

        x_grid = np.linspace(float(x_fit[0]), float(x_fit[-1]), 250)
        y_grid = y_inf_val + amp_val * np.exp(-np.clip((x_grid - x0) / tau_val, 0.0, 500.0))

        # Point caractéristique à t = t0 + τ (63,2 % de la réponse) s'il est dans la plage ajustée
        tau_point: Optional[tuple[object, float]] = None
        if tau_val <= span:
            x_tau_plot = _to_plot_x(np.array([x0 + tau_val], dtype=float))[0]
            y_tau = float(y_inf_val + amp_val * np.exp(-1.0))
            tau_point = (x_tau_plot, y_tau)

        unit_clean = x_unit.strip()
        if not unit_clean and is_datetime_x:
            unit_clean = "s"
        unit_sfx = f" {unit_clean}" if unit_clean else ""
        sign_amp = "+" if amp_val >= 0 else "-"
        x_shift = f"({x_sym} - {_fmt_coeff(x0)})" if abs(x0) > 1e-12 else x_sym
        eq = (
            f"τ = {_fmt_coeff(tau_val)}{unit_sfx} (3τ = {_fmt_coeff(3.0 * tau_val)}{unit_sfx}) | "
            f"y = {_fmt_coeff(y_inf_val)} {sign_amp} {_fmt_coeff(abs(amp_val))}·e^(-{x_shift}/{_fmt_coeff(tau_val)})"
        )
        return TrendlineResult(
            channel_name=channel_name,
            trend_type="time_constant",
            x_values=_to_plot_x(x_grid),
            y_values=y_grid,
            equation_label=eq,
            r_squared=r2,
            y_axis=y_axis,
            color=color,
            point_count=point_count,
            use_interval=use_interval,
            scope=eff_scope,
            tau=tau_val,
            tau_unit=unit_clean,
            y0=y0_val,
            y_inf=y_inf_val,
            tau_point=tau_point,
        )

    raise ValueError(f"Type de courbe de tendance inconnu : {trend_type}")


def format_trendline_legend(trend: TrendlineResult) -> str:
    """Construit le libellé de légende d'une courbe de tendance."""
    if trend.trend_type == "time_constant" and trend.tau is not None:
        unit_sfx = f" {trend.tau_unit}" if trend.tau_unit else ""
        return f"{trend.channel_name} [τ(63.2%)={_fmt_coeff(trend.tau)}{unit_sfx}]"
    type_lbl = TREND_TYPE_LABELS.get(trend.trend_type, trend.trend_type)
    if trend.trend_type == "polynomial":
        type_lbl = f"Poly. deg.{trend.degree}"
    r2_part = f" (R² = {trend.r_squared:.4f})" if trend.r_squared is not None else ""
    return f"{trend.channel_name} [{type_lbl}] : {trend.equation_label}{r2_part}"


def format_trendline_report(
    trends: Sequence[TrendlineResult],
    decimal_sep: str = ".",
) -> str:
    """Formate un tableau récapitulatif des courbes de tendance séparé par ';' pour tableur."""
    lines = ["Voie;Type;Équation;R²;Points;Portée"]
    if not trends:
        lines.append("Aucune courbe de tendance;;;;;")
        return "\n".join(lines)

    for tr in trends:
        type_lbl = TREND_TYPE_LABELS.get(tr.trend_type, tr.trend_type)
        if tr.trend_type == "polynomial":
            type_lbl = f"Polynomiale (deg. {tr.degree})"
        elif tr.trend_type == "moving_average":
            type_lbl = f"Moyenne mobile (n={tr.window})"
        r2_str = f"{tr.r_squared:.4f}" if tr.r_squared is not None else "N/D"
        eq_str = tr.equation_label
        if decimal_sep == ",":
            r2_str = r2_str.replace(".", ",")
            eq_str = eq_str.replace(".", ",")
        scope = TREND_SCOPE_LABELS.get(tr.scope, "Intervalle" if tr.use_interval else "Complète")
        lines.append(f"{tr.channel_name};{type_lbl};{eq_str};{r2_str};{tr.point_count};{scope}")

    return "\n".join(lines)

