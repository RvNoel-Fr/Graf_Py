"""Module de chargement et d'inspection de fichiers CSV multi-voies."""

from __future__ import annotations

import colorsys
import csv
from dataclasses import dataclass, replace
from pathlib import Path
import re
from typing import Optional, Sequence

import numpy as np
import pandas as pd


DEFAULT_PALETTE = [
    "#2563EB",  # Bleu royal
    "#DC2626",  # Rouge vif
    "#059669",  # Vert émeraude
    "#D97706",  # Ambre
    "#7C3AED",  # Violet
    "#0891B2",  # Cyan
    "#DB2777",  # Magenta
    "#4F46E5",  # Indigo
    "#65A30D",  # Vert lime
    "#EA580C",  # Orange brûlé
    "#0D9488",  # Sarcelle
    "#9333EA",  # Pourpre
]

AXIS_BASE_COLORS: dict[str, str] = {
    "y1": "#1D4ED8",  # Bleu
    "y2": "#DC2626",  # Rouge
    "y3": "#059669",  # Vert émeraude
    "y4": "#D97706",  # Ambre / Orange
    "y5": "#7C3AED",  # Violet
    "y6": "#0891B2",  # Cyan / Sarcelle
    "y7": "#DB2777",  # Magenta
    "y8": "#4F46E5",  # Indigo
}


@dataclass(frozen=True)
class ChannelInfo:
    """Métadonnées d'une voie (colonne) extraite d'un fichier CSV."""

    name: str
    index: int
    valid_count: int
    total_count: int
    is_numeric: bool
    is_datetime: bool
    min_val: Optional[float]
    max_val: Optional[float]
    mean_val: Optional[float]
    default_color: str
    unit: str = ""
    default_y_axis: str = "y1"
    is_time_step: bool = False


@dataclass
class CsvDataset:
    """Jeu de données CSV chargé avec ses voies et paramètres détectés."""

    file_path: Path
    encoding: str
    delimiter: str
    decimal: str
    dataframe: pd.DataFrame
    channels: list[ChannelInfo]
    time_step_seconds: Optional[float] = None
    time_step_column: Optional[str] = None

    @property
    def row_count(self) -> int:
        return len(self.dataframe)

    @property
    def column_names(self) -> list[str]:
        return [ch.name for ch in self.channels]


def detect_encoding(file_path: Path) -> str:
    """Détecte l'encodage le plus probable d'un fichier texte CSV."""
    raw = file_path.read_bytes()[:65536]
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            raw.decode(enc)
            return enc
        except UnicodeDecodeError:
            continue
    return "latin-1"


def detect_delimiter(sample_text: str) -> str:
    """Détecte le séparateur de colonnes d'après un échantillon de lignes."""
    lines = [ln for ln in sample_text.splitlines() if ln.strip()][:20]
    snippet = "\n".join(lines)
    candidates = [";", ",", "\t", "|"]
    try:
        dialect = csv.Sniffer().sniff(snippet, delimiters=";,\t|")
        if dialect.delimiter in candidates:
            return dialect.delimiter
    except csv.Error:
        pass

    counts = {sep: snippet.count(sep) for sep in candidates}
    best = max(counts, key=counts.get)
    return best if counts[best] > 0 else ","


def _detect_decimal(file_path: Path, encoding: str, delimiter: str) -> str:
    """Détecte automatiquement si le séparateur décimal est ',' ou '.'."""
    if delimiter == ",":
        return "."
    with file_path.open("r", encoding=encoding, errors="replace") as f:
        lines = [f.readline() for _ in range(25)]
    body = "\n".join(lines[1:])
    # Si des nombres avec virgule décimale apparaissent et peu de points décimaux
    comma_nums = sum(1 for tok in body.replace(delimiter, " ").split() if _looks_like_comma_float(tok))
    dot_nums = sum(1 for tok in body.replace(delimiter, " ").split() if _looks_like_dot_float(tok))
    return "," if comma_nums > dot_nums else "."


def _looks_like_comma_float(token: str) -> bool:
    t = token.strip().lstrip("+-")
    if "," not in t or "." in t:
        return False
    parts = t.split(",")
    return len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit()


def _looks_like_dot_float(token: str) -> bool:
    t = token.strip().lstrip("+-")
    if "." not in t or "," in t:
        return False
    parts = t.split(".")
    return len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit()


_UNIT_PAREN_RE = re.compile(r"\(([^()]+)\)\s*$")
_UNIT_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]\s*$")
_TIME_STEP_RE = re.compile(
    r"\(\s*1\s*pdt\s*=\s*([0-9]+(?:[.,][0-9]+)?)\s*(ms|sec|s|mn|min|h)?\s*\)",
    re.IGNORECASE,
)

UNIT_QUANTITY_NAMES: dict[str, str] = {
    "°c": "Température",
    "degc": "Température",
    "deg c": "Température",
    "k": "Température",
    "°k": "Température",
    "bar": "Pression",
    "mbar": "Pression",
    "pa": "Pression",
    "hpa": "Pression",
    "kpa": "Pression",
    "mpa": "Pression",
    "l/min": "Débit",
    "l/s": "Débit",
    "l/h": "Débit",
    "ml/min": "Débit",
    "m3/h": "Débit",
    "m³/h": "Débit",
    "w": "Puissance",
    "kw": "Puissance",
    "mw": "Puissance",
    "v": "Tension",
    "mv": "Tension",
    "a": "Courant",
    "ma": "Courant",
    "%": "Pourcentage",
    "hz": "Fréquence",
    "rpm": "Vitesse",
    "tr/min": "Vitesse",
}

UNIT_QUANTITY_NAMES_EN: dict[str, str] = {
    "°c": "Temperature",
    "degc": "Temperature",
    "deg c": "Temperature",
    "k": "Temperature",
    "°k": "Temperature",
    "bar": "Pressure",
    "mbar": "Pressure",
    "pa": "Pressure",
    "hpa": "Pressure",
    "kpa": "Pressure",
    "mpa": "Pressure",
    "l/min": "Flow rate",
    "l/s": "Flow rate",
    "l/h": "Flow rate",
    "ml/min": "Flow rate",
    "m3/h": "Flow rate",
    "m³/h": "Flow rate",
    "kg/s": "Mass flow rate",
    "kg/h": "Mass flow rate",
    "g/s": "Mass flow rate",
    "w": "Power",
    "kw": "Power",
    "mw": "Power",
    "v": "Voltage",
    "mv": "Voltage",
    "a": "Current",
    "ma": "Current",
    "%": "Percentage",
    "hz": "Frequency",
    "rpm": "Speed",
    "tr/min": "Speed",
}


def get_unit_display_label(unit: str, lang: str = "fr") -> str:
    """Retourne le libellé d'axe associé à une unité (ex. '°C' -> 'Température (°C)' ou 'Temperature (°C)')."""
    clean = unit.strip()
    if not clean:
        return ""
    norm = clean.rstrip(".").lower()
    mapping = UNIT_QUANTITY_NAMES_EN if lang == "en" else UNIT_QUANTITY_NAMES
    quantity = mapping.get(norm)
    if quantity:
        return f"{quantity} ({clean})"
    return clean


def translate_x_label_en(label: str) -> str:
    """Traduit un libellé d'axe X français courant en anglais pour le style Publication Scientifique."""
    text = label.strip()
    if not text:
        return "Time"
    low = text.lower()
    if low == "index d'échantillon":
        return "Sample index"
    if low == "horodatage":
        return "Timestamp"
    # Remplace 'Temps' par 'Time' (ex. 'Temps (s)' -> 'Time (s)', 'Temps (heure)' -> 'Time (h)')
    out = re.sub(r"\btemps\b", "Time", text, flags=re.IGNORECASE)
    out = re.sub(r"\(\s*heures?\s*\)", "(h)", out, flags=re.IGNORECASE)
    out = re.sub(r"\(\s*secondes?\s*\)", "(s)", out, flags=re.IGNORECASE)
    return out


def extract_time_step_seconds(header: str) -> Optional[float]:
    """Extrait l'intervalle en secondes d'un entête contenant '(1 pdt=xx s)'."""
    m = _TIME_STEP_RE.search(header.strip())
    if not m:
        return None
    raw_val = float(m.group(1).replace(",", "."))
    unit = (m.group(2) or "s").lower()
    factors = {
        "ms": 0.001,
        "s": 1.0,
        "sec": 1.0,
        "min": 60.0,
        "mn": 60.0,
        "h": 3600.0,
    }
    return raw_val * factors.get(unit, 1.0)


def extract_unit(header: str) -> str:
    """Extrait l'unité entre parenthèses (ou crochets) en fin d'entête de colonne."""
    text = header.strip()
    if _TIME_STEP_RE.search(text):
        return ""
    m = _UNIT_PAREN_RE.search(text) or _UNIT_BRACKET_RE.search(text)
    return m.group(1).strip() if m else ""


def guess_x_column(channels: Sequence[ChannelInfo]) -> Optional[str]:
    """Devine la colonne d'abscisse la plus probable (pas de temps, horodatage ou temps)."""
    for ch in channels:
        if ch.is_time_step:
            return ch.name
    keywords = ("temps", "time", "date", "heure", "t_s", "t(s)", "sec", "x")
    for ch in channels:
        if ch.is_datetime:
            return ch.name
    for ch in channels:
        low = ch.name.lower().strip()
        if (ch.is_numeric or ch.is_datetime) and any(
            k == low or low.startswith(k + " ") or low.startswith(k + "_") or low.startswith(k + "(")
            for k in keywords
        ):
            return ch.name
    return None


def compute_x_series(
    dataset: CsvDataset,
    x_column: Optional[str],
    x_in_hours: bool = False,
    pdt_seconds: Optional[float] = None,
) -> tuple[np.ndarray | pd.Series, bool, str, str]:
    """Calcule le vecteur X, is_datetime_x, le libellé X par défaut et le suffixe de pente."""
    df = dataset.dataframe
    eff_pdt = pdt_seconds if (pdt_seconds is not None and pdt_seconds > 0) else dataset.time_step_seconds

    def _pdt_steps() -> np.ndarray:
        col = dataset.time_step_column
        if col and col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
            arr = df[col].to_numpy(dtype=float)
            finite = arr[np.isfinite(arr)]
            if finite.size > 0:
                return arr - finite[0]
        return np.arange(len(df), dtype=float)

    # Cas d'une colonne de pas de temps (1 pdt=xx s) ou demande explicite en heures
    if eff_pdt is not None and eff_pdt > 0 and (
        x_column in (None, "__pdt_seconds__", "__pdt_hours__", dataset.time_step_column)
    ):
        steps = _pdt_steps()
        if x_in_hours or x_column == "__pdt_hours__":
            return (steps * eff_pdt) / 3600.0, False, "Temps (heure)", "/ h"
        return steps * eff_pdt, False, "Temps (s)", "/ s"

    if x_column and x_column in df.columns:
        x_series = df[x_column]
        if pd.api.types.is_datetime64_any_dtype(x_series):
            if x_in_hours:
                valid = x_series.dropna()
                if len(valid) > 0:
                    t0 = valid.iloc[0]
                    hours = (x_series - t0).dt.total_seconds().to_numpy(dtype=float) / 3600.0
                    return hours, False, "Temps (heure)", "/ h"
            return x_series, True, x_column, "/ s"
        if pd.api.types.is_numeric_dtype(x_series):
            arr = x_series.to_numpy(dtype=float)
            if x_in_hours:
                unit = extract_unit(x_column).lower()
                if unit in ("min", "mn"):
                    return arr / 60.0, False, "Temps (heure)", "/ h"
                if unit in ("h", "hr", "heure", "heures"):
                    return arr, False, "Temps (heure)", "/ h"
                return arr / 3600.0, False, "Temps (heure)", "/ h"
            return arr, False, x_column, f"/ [{x_column}]"

    idx_arr = np.arange(len(df), dtype=float)
    if x_in_hours and eff_pdt is not None and eff_pdt > 0:
        return (idx_arr * eff_pdt) / 3600.0, False, "Temps (heure)", "/ h"
    return idx_arr, False, "Index d'échantillon", "/ éch."


def assign_axes_by_unit(
    channels: Sequence[ChannelInfo],
    x_column: Optional[str] = None,
    unit_overrides: Optional[dict[str, str]] = None,
) -> dict[str, str]:
    """Affecte un axe vertical (y1, y2, y3, ...) à chaque voie selon son unité."""
    unit_to_axis: dict[str, str] = {}
    channel_to_axis: dict[str, str] = {}
    next_idx = 1

    for ch in channels:
        if not ch.is_numeric or ch.is_time_step or ch.name == x_column:
            continue
        unit = (unit_overrides.get(ch.name, ch.unit) if unit_overrides else ch.unit).strip()
        unit_key = unit if unit else "__no_unit__"
        if unit_key not in unit_to_axis:
            unit_to_axis[unit_key] = f"y{next_idx}"
            next_idx += 1
        channel_to_axis[ch.name] = unit_to_axis[unit_key]

    for ch in channels:
        if ch.name not in channel_to_axis:
            channel_to_axis[ch.name] = "y1"

    return channel_to_axis


def _hex_to_rgb01(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore[return-value]


def _rgb01_to_hex(r: float, g: float, b: float) -> str:
    return f"#{int(round(r * 255)):02X}{int(round(g * 255)):02X}{int(round(b * 255)):02X}"


def get_axis_base_color(axis_name: str) -> str:
    """Retourne la couleur de référence associée à un axe vertical (y1, y2, ...)."""
    key = (axis_name or "y1").strip().lower()
    if key in AXIS_BASE_COLORS:
        return AXIS_BASE_COLORS[key]
    idx = int(key[1:]) - 1 if key.startswith("y") and key[1:].isdigit() else abs(hash(key))
    hue = (0.60 + idx * 0.61803398875) % 1.0
    r, g, b = colorsys.hls_to_rgb(hue, 0.45, 0.78)
    return _rgb01_to_hex(r, g, b)


def generate_axis_tone(axis_name: str, index_in_axis: int, total_in_axis: int) -> str:
    """Génère un ton distinct dans la famille de couleur de l'axe donné."""
    base_hex = get_axis_base_color(axis_name)
    if total_in_axis <= 1:
        return base_hex

    r, g, b = _hex_to_rgb01(base_hex)
    base_h, base_l, base_s = colorsys.rgb_to_hls(r, g, b)

    # Permutation déterministe pour espacer les tons entre courbes consécutives
    slots = sorted(range(total_in_axis), key=lambda k: (k * 0.61803398875) % 1.0)
    pos = slots[index_in_axis % total_in_axis]
    t = pos / max(1, total_in_axis - 1)  # 0.0 -> foncé, 1.0 -> clair

    # Variation de luminosité [0.27 .. 0.64], légère dérive de teinte [-0.045 .. +0.045]
    lightness = 0.27 + 0.37 * t
    hue = (base_h + (t - 0.5) * 0.09) % 1.0
    saturation = min(0.95, max(0.68, base_s * (1.05 - 0.15 * t)))
    if total_in_axis == 2:
        lightness = max(0.28, base_l - 0.12) if index_in_axis == 0 else min(0.63, base_l + 0.14)
        hue = (base_h + (-0.03 if index_in_axis == 0 else 0.035)) % 1.0

    nr, ng, nb = colorsys.hls_to_rgb(hue, lightness, saturation)
    return _rgb01_to_hex(nr, ng, nb)


def assign_colors_by_axis(
    channels: Sequence[ChannelInfo],
    axis_map: dict[str, str],
    x_column: Optional[str] = None,
) -> dict[str, str]:
    """Assortit la couleur de chaque voie à son axe en variant les tons si plusieurs partagent l'axe."""
    grouped: dict[str, list[ChannelInfo]] = {}
    for ch in channels:
        if not ch.is_numeric or ch.is_time_step or ch.name == x_column:
            continue
        ax_name = axis_map.get(ch.name, ch.default_y_axis)
        grouped.setdefault(ax_name, []).append(ch)

    color_map: dict[str, str] = {}
    for ax_name, group in grouped.items():
        total = len(group)
        for i, ch in enumerate(group):
            color_map[ch.name] = generate_axis_tone(ax_name, i, total)

    for ch in channels:
        if ch.name not in color_map:
            color_map[ch.name] = get_axis_base_color(axis_map.get(ch.name, "y1"))

    return color_map


def _coerce_series(series: pd.Series, decimal: str) -> tuple[pd.Series, bool, bool]:
    """Convertit une colonne en série numérique ou temporelle si possible."""
    if pd.api.types.is_numeric_dtype(series):
        return series.astype(float), True, False

    as_str = series.astype(str).str.strip()
    if decimal == ",":
        normalized = as_str.str.replace(" ", "", regex=False).str.replace(",", ".", regex=False)
    else:
        normalized = as_str.str.replace(" ", "", regex=False)

    num = pd.to_numeric(normalized, errors="coerce")
    non_empty = as_str.replace({"": np.nan, "nan": np.nan, "None": np.nan}).notna().sum()
    if non_empty > 0 and num.notna().sum() >= max(1, int(0.5 * non_empty)):
        return num.astype(float), True, False

    # Tentative de conversion date/heure pour un éventuel axe X temporel
    try:
        dt = pd.to_datetime(as_str, errors="coerce", format="mixed")
        if non_empty > 0 and dt.notna().sum() >= max(1, int(0.7 * non_empty)):
            return dt, False, True
    except Exception:
        pass

    return series, False, False


def load_csv(
    file_path: str | Path,
    delimiter: Optional[str] = None,
    decimal: Optional[str] = None,
    encoding: Optional[str] = None,
) -> CsvDataset:
    """Charge un fichier CSV et extrait les voies avec leurs métadonnées."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {path}")

    enc = encoding or detect_encoding(path)
    sample = path.read_text(encoding=enc, errors="replace")[:16384]
    sep = delimiter or detect_delimiter(sample)
    dec = decimal or _detect_decimal(path, enc, sep)

    df_raw = pd.read_csv(
        path,
        sep=sep,
        encoding=enc,
        dtype=str,
        keep_default_na=True,
        skipinitialspace=True,
    )

    # Nettoyage des noms de colonnes et gestion des doublons éventuels
    cleaned_cols: list[str] = []
    raw_units: list[str] = []
    time_step_seconds: Optional[float] = None
    time_step_column: Optional[str] = None
    seen: dict[str, int] = {}
    for idx, col in enumerate(df_raw.columns):
        base = str(col).strip() or f"Voie_{idx + 1}"
        if idx == 0:
            pdt = extract_time_step_seconds(base)
            if pdt is not None:
                time_step_seconds = pdt
        raw_units.append(extract_unit(base))
        if base in seen:
            seen[base] += 1
            unique_name = f"{base} ({seen[base]})"
        else:
            seen[base] = 1
            unique_name = base
        if idx == 0 and time_step_seconds is not None:
            time_step_column = unique_name
        cleaned_cols.append(unique_name)
    df_raw.columns = cleaned_cols

    processed = pd.DataFrame(index=df_raw.index)
    channels: list[ChannelInfo] = []

    for idx, col_name in enumerate(df_raw.columns):
        coerced, is_num, is_dt = _coerce_series(df_raw[col_name], dec)
        processed[col_name] = coerced
        valid_count = int(coerced.notna().sum())

        min_val = max_val = mean_val = None
        if is_num and valid_count > 0:
            arr = coerced.to_numpy(dtype=float)
            finite = arr[np.isfinite(arr)]
            if finite.size > 0:
                min_val = float(np.min(finite))
                max_val = float(np.max(finite))
                mean_val = float(np.mean(finite))

        channels.append(
            ChannelInfo(
                name=col_name,
                index=idx,
                valid_count=valid_count,
                total_count=len(df_raw),
                is_numeric=is_num,
                is_datetime=is_dt,
                min_val=min_val,
                max_val=max_val,
                mean_val=mean_val,
                default_color=DEFAULT_PALETTE[idx % len(DEFAULT_PALETTE)],
                unit=raw_units[idx],
                is_time_step=(idx == 0 and time_step_seconds is not None),
            )
        )

    guessed_x = guess_x_column(channels)
    axis_map = assign_axes_by_unit(channels, x_column=guessed_x)
    color_map = assign_colors_by_axis(channels, axis_map, x_column=guessed_x)
    channels = [
        replace(
            ch,
            default_y_axis=axis_map.get(ch.name, "y1"),
            default_color=color_map.get(ch.name, ch.default_color),
        )
        for ch in channels
    ]

    return CsvDataset(
        file_path=path,
        encoding=enc,
        delimiter=sep,
        decimal=dec,
        dataframe=processed,
        channels=channels,
        time_step_seconds=time_step_seconds,
        time_step_column=time_step_column,
    )
