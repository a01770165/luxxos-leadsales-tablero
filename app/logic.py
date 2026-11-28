"""Lógica compartida (sin Streamlit): carga, capacidad y catálogo. Reutilizable en la versión Dash."""
import json
from pathlib import Path
import pandas as pd

DATA = Path(__file__).parent.parent / "datos"
EVAL_DATE = pd.Timestamp("2026-10-03")      # fecha de evaluación del corte
MESES = ["jun", "jul", "ago", "sep"]

# Escenarios HIPOTÉTICOS: cupo de revisiones nuevas por semana, horas CS, reserva R-01.
ESCENARIOS = {"Baja": (3, 8, 1), "Media": (5, 16, 2), "Alta": (8, 32, 3)}
SEMANAS_CICLO = 2   # 3-oct a 15-oct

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


def load():
    df = pd.read_csv(DATA / "cuentas_corte_2026-09-30.csv", parse_dates=["plazo", "cutoff_date"])
    ev = pd.read_csv(DATA / "evidencia_mensual.csv")
    met = json.loads((DATA / "metricas.json").read_text())
    return df, ev, met


def cupo_ciclo(escenario):
    return ESCENARIOS[escenario][0] * SEMANAS_CICLO


def aplicar_capacidad(df, escenario):
    """ELIGIBLE en orden R-05; los que exceden el cupo del ciclo pasan a CAPACITY_BLOCKED."""
    out = df.copy()
    out["estado_efectivo"] = out["eligibility_status"]
    cupo = cupo_ciclo(escenario)
    bloquear = (out["eligibility_status"] == "ELIGIBLE") & (out["r05_rank"] > cupo)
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


def dias_restantes(plazo):
    return None if pd.isna(plazo) else int((plazo - EVAL_DATE).days)


def fmt_pct(x):
    return "—" if pd.isna(x) else f"{x:+.0f}%"


def fmt_usd(x):
    return "—" if pd.isna(x) else f"${x:,.0f}"
