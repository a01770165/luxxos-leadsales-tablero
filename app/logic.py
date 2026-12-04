"""Lógica compartida (sin Streamlit): cortes, carga, capacidad y catálogo."""
import json
from pathlib import Path
import pandas as pd

DATA = Path(__file__).parent.parent / "datos"

# Cortes mensuales disponibles. El primero es el que abre el tablero.
CORTES = {
    "2026-10-31": dict(
        etiqueta="31 oct 2026", corto="31 oct", eval=pd.Timestamp("2026-11-03"), eval_txt="3 nov 2026",
        plazo=pd.Timestamp("2026-11-15"), plazo_txt="15 nov", ciclo="3–15 nov",
        meses=["jul", "ago", "sep", "oct"], archivo="cuentas_corte_2026-10-31.csv",
        evid="evidencia_mensual_2026-10-31.csv", met="metricas_2026-10-31.json",
        nota="Último corte con datos completos (31 oct). Son las mismas cifras de la presentación."),
    "2026-09-30": dict(
        etiqueta="30 sep 2026", corto="30 sep", eval=pd.Timestamp("2026-10-03"), eval_txt="3 oct 2026",
        plazo=pd.Timestamp("2026-10-15"), plazo_txt="15 oct", ciclo="3–15 oct",
        meses=["jun", "jul", "ago", "sep"], archivo="cuentas_corte_2026-09-30.csv",
        evid="evidencia_mensual.csv", met="metricas.json",
        nota="Corte histórico: lo que pasó en octubre con estas cuentas ya se conoce."),
}
CORTE_DEFAULT = "2026-10-31"
EVAL_DATE = CORTES["2026-09-30"]["eval"]
MESES = CORTES["2026-09-30"]["meses"]

# Escenarios HIPOTÉTICOS del HO8: atenciones por semana (2 h y USD 55 cada una).
# Base = 16 h del equipo menos 4 de reserva = 12 h = 6 atenciones. Piloto de 8 semanas.
ESCENARIOS = {"Conservador": 3, "Base": 6, "Optimista": 13}
ESC_DEFAULT = "Base"
HORAS_POR_ATENCION = 2
COSTO_ATENCION = 55
SEMANAS_PILOTO = 8
SEMANAS_CICLO = 2   # ciclo de revisión de R-01: del corte + 3 días al plazo de 15 días

# Catálogo HIPOTÉTICO
CATALOGO = {
    "A01": ("Retener", "KAM", 42.5, "Solo con causa comercial confirmada"),
    "A02": ("Incentivar", "Comercial", 80.0, "Nunca automática; requiere Dirección comercial y Finanzas"),
    "A03": ("Resolver", "Soporte", 70.0, "Solo con incidencia verificada"),
    "A04": ("Personalizar (acompañamiento de adopción)", "CS/KAM", 55.0, "Acción por defecto para R-01 y R-02"),
    "A05": ("Escalar", "Supervisor", 45.0, "Conflicto o causa sin confirmar"),
    "A06": ("No intervenir", "Motor/CS", 5.0, "Sin acción elegible; reevaluar en el siguiente corte"),
}

ESTADOS = ["ELIGIBLE", "REVIEW_REQUIRED", "INSUFFICIENT_DATA", "CAPACITY_BLOCKED",
           "ALREADY_IN_PROGRESS", "NOT_APPLICABLE", "INELIGIBLE"]


def load(corte=CORTE_DEFAULT):
    c = CORTES[corte]
    df = pd.read_csv(DATA / c["archivo"], parse_dates=["plazo", "cutoff_date"])
    ev = pd.read_csv(DATA / c["evid"])
    met = json.loads((DATA / c["met"]).read_text(encoding="utf-8"))
    return df, ev, met


def cupo_ciclo(escenario):
    return ESCENARIOS[escenario] * SEMANAS_CICLO


def aplicar_capacidad(df, escenario):
    """ELIGIBLE en orden R-05; los que exceden el cupo del ciclo pasan a CAPACITY_BLOCKED."""
    out = df.copy()
    out["estado_efectivo"] = out["eligibility_status"]
    bloquear = (out["eligibility_status"] == "ELIGIBLE") & (out["r05_rank"] > cupo_ciclo(escenario))
    out.loc[bloquear, "estado_efectivo"] = "CAPACITY_BLOCKED"
    return out


def accion_recomendada(row):
    if row["estado_efectivo"] in ("ELIGIBLE", "CAPACITY_BLOCKED") and row["regla"] in ("R-01", "R-02"):
        return "A04"
    return "A06"


def puede_ejecutar(row):
    """(bool, razón)"""
    if row["estado_efectivo"] == "ELIGIBLE":
        return True, ""
    razones = {
        "CAPACITY_BLOCKED": "Sin cupo en el escenario; se reevalúa cada semana.",
        "REVIEW_REQUIRED": "Uso previo en cero o dato por revisar.",
        "INSUFFICIENT_DATA": "Datos insuficientes.",
        "ALREADY_IN_PROGRESS": "Ya hay un contacto de KAM en curso.",
        "NOT_APPLICABLE": "Sin regla activa en este corte.",
        "INELIGIBLE": "Cuenta no elegible.",
    }
    return False, razones.get(row["estado_efectivo"], "No elegible.")


def dias_restantes(plazo, ref=EVAL_DATE):
    return None if pd.isna(plazo) else int((plazo - ref).days)


def entero(x):
    return "—" if pd.isna(x) else f"{int(x):,}"


def fmt_pct(x):
    return "—" if pd.isna(x) else f"{x:+.0f}%"


def fmt_usd(x):
    return "—" if pd.isna(x) else f"${x:,.0f}"
