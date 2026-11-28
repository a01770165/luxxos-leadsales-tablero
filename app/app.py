"""Prototipo Streamlit · Caída de uso como señal temprana de churn (LeadSales, Equipo 6 Luxxos).
Ejecutar:  streamlit run app.py
"""
from datetime import datetime
from pathlib import Path
import pandas as pd
import streamlit as st
import logic as L

st.set_page_config(page_title="LeadSales · Caída de uso", page_icon="📉", layout="wide")

INDIGO, VIOLETA, LAVANDA, TINTA = "#3E3FC1", "#4E45E4", "#D5DBF6", "#202B37"
CHIP = {  # estado -> (fondo, texto)
    "ELIGIBLE": ("#E8F6EF", "#348465"), "APPROVED": ("#E8F6EF", "#348465"),
    "REVIEW_REQUIRED": ("#FFF1E6", "#C2641A"), "PENDING": ("#FFF1E6", "#C2641A"),
    "CAPACITY_BLOCKED": (LAVANDA, "#3438B5"), "ALREADY_IN_PROGRESS": (LAVANDA, "#3438B5"),
    "MODIFIED": (LAVANDA, "#3438B5"), "STARTED": (LAVANDA, "#3438B5"),
}
LOG_DIR = Path(__file__).parent / "registro"; LOG_DIR.mkdir(exist_ok=True)
DEC_CSV, EXE_CSV = LOG_DIR / "decisiones.csv", LOG_DIR / "ejecuciones.csv"
DEC_COLS = ["decision_id", "account_id", "regla", "recomendada", "decidida", "estado",
            "override_humano", "motivo", "rol", "fecha"]
EXE_COLS = ["execution_id", "decision_id", "account_id", "accion", "fecha_limite", "estado", "fecha"]

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&display=swap');
html, body, [class*="css"], .stApp {{ font-family:'DM Sans',sans-serif; }}
h1,h2,h3 {{ color:{TINTA}; letter-spacing:-0.02em; font-weight:700; }}
.banner {{ background:{INDIGO}; color:#fff; padding:6px 14px; border-radius:10px; font-size:.85rem; margin-bottom:10px; }}
.chip {{ display:inline-block; padding:2px 10px; border-radius:999px; font-size:.7rem; font-weight:500;
        letter-spacing:.03em; text-transform:uppercase; }}
.kpi {{ background:#fff; border:1px solid #E3E4E5; border-radius:24px; padding:14px 18px;
       box-shadow:0 4px 18px rgba(32,43,55,.05); }}
.kpi .v {{ font-size:1.9rem; font-weight:700; color:#3438B5; line-height:1.1; }}
.kpi .l {{ font-size:.8rem; color:#2E353E; }} .kpi .s {{ font-size:.72rem; color:#A9ACB0; }}
.foot {{ color:#A9ACB0; font-size:.75rem; margin-top:2rem; }}
section[data-testid="stSidebar"] {{ background:#fff; }}
div.stButton > button[kind="primary"] {{ border-radius:10px; }}
</style>
<div class="banner">Versión candidata v0.1 · No autorizada para producción · Piloto supervisado</div>
""", unsafe_allow_html=True)


def chip(txt):
    bg, fg = CHIP.get(txt, ("#F1F2F4", "#2E353E"))
    return f'<span class="chip" style="background:{bg};color:{fg}">{txt}</span>'


def kpi(col, valor, label, sub=""):
    col.markdown(f'<div class="kpi"><div class="l">{label}</div><div class="v">{valor}</div>'
                 f'<div class="s">{sub}</div></div>', unsafe_allow_html=True)


# ---------- datos ----------
@st.cache_data
def cargar():
    return L.load()


def leer(path, cols):
    return pd.read_csv(path) if path.exists() else pd.DataFrame(columns=cols)


def agregar(path, cols, fila):
    """Registro solo de agregar: nunca se sobrescribe una fila."""
    pd.DataFrame([fila], columns=cols).to_csv(path, mode="a", header=not path.exists(), index=False)


base, ev, met = cargar()

# ---------- barra lateral ----------
with st.sidebar:
    st.markdown(f"<h2 style='color:{INDIGO};margin:0'>leadsales</h2>"
                "<div style='letter-spacing:.25em;font-size:.65rem;color:#0D0F61'>INTELLIGENCE</div>",
                unsafe_allow_html=True)
    rol = st.selectbox("Rol simulado", ["Supervisor CS", "Agente CS", "Soporte",
                                        "Dirección comercial/Finanzas", "Analítica"])
    esc = st.selectbox("Escenario de capacidad (HIPOTÉTICO)", list(L.ESCENARIOS), index=1,
                       help="No es capacidad real. Cupo por semana × 2 semanas de ciclo.")
    st.caption("Corte: 30 sep 2026 · evaluación 3 oct 2026")

df = L.aplicar_capacidad(base, esc)
if rol == "Agente CS":
    with st.sidebar:
        yo = st.selectbox("Soy el responsable", sorted(df["responsable"].dropna().unique()))
    df = df[df["responsable"] == yo]

alertas = df[df["estado_efectivo"].isin(["ELIGIBLE", "CAPACITY_BLOCKED"])]
n_bloq = int((df["estado_efectivo"] == "CAPACITY_BLOCKED").sum())
r01_pend = alertas[alertas["regla"] == "R-01"]

with st.sidebar:
    pagina = st.radio("Pantalla", ["Cuentas en riesgo", "Detalle de cuenta", "Tareas y capacidad",
                                   "Evidencia y resultados", "Registro y auditoría"],
                      key="pagina", label_visibility="collapsed")
    with st.expander(f"🔔 Avisos ({3})"):
        st.write(f"{(alertas['regla']=='R-01').sum()} alertas R-01 en el corte del 30 sep")
        st.write(f"Plazo de revisión al 15 oct · quedan {L.dias_restantes(pd.Timestamp('2026-10-15'))} días")
        st.write(f"{n_bloq} cuentas en cola por capacidad (revisión semanal)")

PUEDE_DECIDIR = rol == "Supervisor CS"
PUEDE_PROPONER = rol in ("Supervisor CS", "Agente CS")


def ir_a_detalle(acct):
    st.session_state["cuenta"] = acct
    st.session_state["pagina"] = "Detalle de cuenta"


# =====================================================================
# 1 · CUENTAS EN RIESGO
# =====================================================================
if pagina == "Cuentas en riesgo":
    st.title("Cuentas en riesgo")
    st.caption("Prioridad de revisión preventiva · mensajes como señal · una persona autoriza")

    c = st.columns(4)
    kpi(c[0], f"{len(df):,}", "Cuentas activas", "corte 30 sep")
    kpi(c[1], f"{len(alertas):,}", "Alertas abiertas", "R-01 y R-02")
    kpi(c[2], L.fmt_usd(alertas["mrr_usd"].sum()), "MRR expuesto en alertas",
        f"USD/mes · {int(alertas['mrr_usd'].isna().sum())} MRR ausente")
    kpi(c[3], f"{len(r01_pend)} R-01", "Plazo por vencer",
        f"plazo 15 oct · quedan {L.dias_restantes(pd.Timestamp('2026-10-15'))} d · {n_bloq} bloqueadas")

    st.subheader("Cola de revisión")
    f = st.columns([2, 1, 2, 1, 1])
    q = f[0].text_input("Buscar cuenta", placeholder="WS-00286")
    reglas = f[1].multiselect("Regla", ["R-01", "R-02"], default=["R-01", "R-02"],
                              help="Vacío = todas, incluidas cuentas sin regla")
    est = f[2].multiselect("Elegibilidad", L.ESTADOS, default=["ELIGIBLE", "CAPACITY_BLOCKED"])
    planes = f[3].multiselect("Plan", sorted(df["plan"].dropna().unique()))
    topn = f[4].number_input("Mostrar", 10, 300, 25, step=5)

    v = df[df["estado_efectivo"].isin(est)]
    if reglas:
        v = v[v["regla"].isin(reglas)]
    if planes:
        v = v[v["plan"].isin(planes)]
    if q:
        v = v[v["account_id"].str.contains(q.strip(), case=False)]
    v = v.sort_values(["r05_rank", "account_id"], na_position="last")
    st.caption(f"{len(v):,} cuentas con estos filtros · se muestran las primeras {int(topn)} · "
               "orden R-05 · la probabilidad no ordena ni filtra")
    v = v.head(int(topn))

    tabla = pd.DataFrame({
        "Cuenta": v["account_id"], "Plan": v["plan"], "Regla": v["regla"].fillna("—"),
        "Mensajes jun–sep": v[[f"msg_{m}" for m in L.MESES]].values.tolist(),
        "Cambio": v["cambio_pct"].map(L.fmt_pct),
        "MRR USD/mes (exposición)": v["mrr_usd"],
        "Prob. 30d (baseline prelim.)": v["churn_probability"],
        "Elegibilidad": v["estado_efectivo"],
        "Plazo": v["plazo"].dt.strftime("%d %b").fillna("—"),
        "Responsable": v["responsable"].fillna("—"),
    })
    sel = st.dataframe(
        tabla, hide_index=True, use_container_width=True, on_select="rerun",
        selection_mode="single-row", key="tabla_cola",
        column_config={
            "Mensajes jun–sep": st.column_config.BarChartColumn("Mensajes jun–sep"),
            "MRR USD/mes (exposición)": st.column_config.NumberColumn(format="$%.0f"),
            "Prob. 30d (baseline prelim.)": st.column_config.ProgressColumn(
                format="%.1f%%", min_value=0, max_value=1,
                help="No es probabilidad de éxito de una intervención."),
        })
    filas = sel.selection.rows
    if filas:
        acct = v.iloc[filas[0]]["account_id"]
        st.button(f"Abrir detalle de {acct} →", type="primary", on_click=ir_a_detalle, args=(acct,))
    st.download_button("Exportar CSV (vista actual)", v.to_csv(index=False).encode("utf-8"),
                       "cola_revision_2026-09-30.csv", "text/csv")

# =====================================================================
# 2 · DETALLE DE CUENTA
# =====================================================================
elif pagina == "Detalle de cuenta":
    st.title("Detalle de cuenta")
    ids = df.sort_values(["r05_rank", "account_id"], na_position="last")["account_id"].tolist()
    if not ids:
        st.info("Sin cuentas para este rol."); st.stop()
    actual = st.session_state.get("cuenta", ids[0])
    acct = st.selectbox("Cuenta", ids, index=ids.index(actual) if actual in ids else 0)
    st.session_state["cuenta"] = acct
    r = df[df["account_id"] == acct].iloc[0]

    st.markdown(f"### {acct} " + chip(r["regla"] if pd.notna(r["regla"]) else "SIN REGLA")
                + " " + chip(r["estado_efectivo"]), unsafe_allow_html=True)
    c = st.columns(5)
    kpi(c[0], r["plan"], "Plan", f"{r['segmento']} · {r['pais']}")
    kpi(c[1], f"{r['days_tenure'] // 30} meses", "Antigüedad", r["industria"])
    kpi(c[2], L.fmt_usd(r["mrr_usd"]), "MRR USD/mes (exposición)", "fin de mes")
    kpi(c[3], L.fmt_pct(r["cambio_pct"]), "Cambio de mensajes", "sep vs ago")
    kpi(c[4], f"{r['churn_probability']:.1%}", "Prob. 30d", "baseline preliminar · no es éxito de intervención")

    izq, der = st.columns([3, 2])
    with izq:
        st.subheader("Uso de los últimos 4 meses")
        uso = pd.DataFrame({"Mensajes": [r[f"msg_{m}"] for m in L.MESES],
                            "Chats": [r[f"chats_{m}"] for m in L.MESES]}, index=L.MESES)
        st.line_chart(uso, color=[VIOLETA, "#A9ACB0"])
        st.caption("Mes base de la comparación: ago. Valores faltantes se muestran vacíos, no como 0.")
    with der:
        st.subheader("Por qué esta alerta")
        regla = r["regla"] if pd.notna(r["regla"]) else "—"
        st.write(f"**Regla:** {regla} v0.1 · **Corte:** 30 sep 2026")
        st.write(f"**m0–m3:** " + " · ".join(f"{int(r[f'msg_{m}']):,}" for m in reversed(L.MESES)))
        st.write(f"**Completitud:** 4 de 4 meses comparables")
        if regla == "R-02":
            st.caption("R-02: umbral candidato, evidencia exploratoria de dos caídas.")
        if pd.notna(r["motivo"]):
            st.write(r["motivo"])
        with st.popover("¿Cómo se calcula?"):
            st.write("R-01: (mensajes mes actual − mes previo) / mes previo ≤ −50%, con base > 0 y "
                     "dos meses completos comparables. Revisión de CS en ≤ 15 días.")
            st.write("R-02: caídas consecutivas en cuatro meses completos. "
                     "La señal de sentimiento por sí sola no genera alerta (R-04).")

    st.subheader("Antes de actuar")
    k = st.columns(3)
    alt = [k[0].checkbox("Estacionalidad del negocio", key=f"a1{acct}"),
           k[1].checkbox("Falla técnica temporal", key=f"a2{acct}"),
           k[2].checkbox("Cambio de operación del cliente", key=f"a3{acct}")]
    revisada = st.checkbox("Revisé las explicaciones alternativas", key=f"rev{acct}")
    st.caption("Causa: hipótesis, no confirmada · fuente: —  · incertidumbre: —")

    rec = L.accion_recomendada(r)
    nombre, quien, costo, nota = L.CATALOGO[rec]
    ok, razon = L.puede_ejecutar(r)
    st.subheader("Acción recomendada")
    st.markdown(f"**{rec} · {nombre}** · {quien} · costo **${costo:,.1f} (HIPOTÉTICO)** · {nota}")
    if not ok:
        st.warning(f"Ejecución deshabilitada: {razon}")

    dec = leer(DEC_CSV, DEC_COLS)
    previas = dec[dec["account_id"] == acct]

    def registrar(estado, accion, motivo):
        n = len(previas) + 1
        did = f"DEC-{acct}-{n:03d}"
        agregar(DEC_CSV, DEC_COLS, dict(
            decision_id=did, account_id=acct, regla=regla + " v0.1", recomendada=rec, decidida=accion,
            estado=estado, override_humano="Sí" if accion != rec or estado in ("MODIFIED", "REJECTED") else "No",
            motivo=motivo, rol=rol, fecha=datetime.now().strftime("%Y-%m-%d %H:%M")))
        if estado in ("APPROVED", "MODIFIED"):
            agregar(EXE_CSV, EXE_COLS, dict(
                execution_id=f"EXE-{acct}-{n:03d}", decision_id=did, account_id=acct, accion=accion,
                fecha_limite=str(r["plazo"].date()) if pd.notna(r["plazo"]) else "—",
                estado="NOT_STARTED", fecha=datetime.now().strftime("%Y-%m-%d %H:%M")))
        st.rerun()

    if PUEDE_DECIDIR or PUEDE_PROPONER:
        motivo = st.text_input("Motivo (obligatorio para modificar o rechazar)", key=f"mot{acct}")
        nueva = st.selectbox("Acción si modificas", list(L.CATALOGO), index=list(L.CATALOGO).index(rec),
                             format_func=lambda a: f"{a} · {L.CATALOGO[a][0]}", key=f"nueva{acct}")
        b = st.columns(3)
        if PUEDE_DECIDIR:
            if b[0].button("Autorizar", type="primary", disabled=not ok):
                if not revisada:
                    st.error("Marca la revisión de explicaciones alternativas antes de autorizar.")
                else:
                    registrar("APPROVED", rec, motivo or "Revisión preventiva autorizada")
            if b[1].button("Modificar", disabled=not ok):
                if not motivo.strip():
                    st.error("El motivo es obligatorio.")
                elif nueva == "A02":
                    st.error("A02 requiere Dirección comercial y Finanzas.")
                else:
                    registrar("MODIFIED", nueva, motivo)
            if b[2].button("Rechazar"):
                if not motivo.strip():
                    st.error("El motivo es obligatorio.")
                else:
                    registrar("REJECTED", "A06", motivo)
        elif b[0].button("Proponer", type="primary", disabled=not ok):
            registrar("PENDING", rec, motivo or "Revisión humana pendiente")
    else:
        st.info("Este rol es de solo lectura.")

    st.subheader("Historial de decisiones (solo se agrega)")
    st.dataframe(previas.drop(columns=["account_id"]) if len(previas) else
                 pd.DataFrame({"": ["Sin decisiones registradas"]}),
                 hide_index=True, use_container_width=True)
    with st.expander("Contexto de soporte (exploratorio)"):
        st.write("No hay texto de soporte posterior al 16-ago en el paquete v3. "
                 "No es disparador; sin respaldo estadístico (el sentimiento no se usa para alertar).")

# =====================================================================
# 3 · TAREAS Y CAPACIDAD
# =====================================================================
elif pagina == "Tareas y capacidad":
    st.title("Tareas y capacidad")
    st.subheader("Ejecuciones del piloto")
    exe = leer(EXE_CSV, EXE_COLS)
    dec = leer(DEC_CSV, DEC_COLS)
    if exe.empty:
        st.info("Aún no hay ejecuciones. Se crean al autorizar o modificar una decisión.")
    else:
        # último estado por ejecución (registro de solo agregar)
        ult = exe.sort_values("fecha").groupby("execution_id").tail(1)
        ult = ult.merge(dec[["decision_id", "decidida"]], on="decision_id", how="left")
        ult["costo_real_usd"] = "—"; ult["resultado_30d"] = "UNKNOWN · pendiente"
        filtro = st.multiselect("Estado", ["NOT_STARTED", "STARTED", "COMPLETED", "FAILED", "CANCELLED"])
        st.dataframe(ult[ult["estado"].isin(filtro)] if filtro else ult, hide_index=True,
                     use_container_width=True)
        if PUEDE_PROPONER:
            c = st.columns([2, 2, 1])
            e = c[0].selectbox("Ejecución", ult["execution_id"])
            nuevo = c[1].selectbox("Nuevo estado", ["STARTED", "COMPLETED", "FAILED", "CANCELLED"])
            if c[2].button("Registrar"):
                base_row = ult[ult["execution_id"] == e].iloc[0]
                agregar(EXE_CSV, EXE_COLS, dict(
                    execution_id=e, decision_id=base_row["decision_id"], account_id=base_row["account_id"],
                    accion=base_row["accion"], fecha_limite=base_row["fecha_limite"], estado=nuevo,
                    fecha=datetime.now().strftime("%Y-%m-%d %H:%M")))
                st.rerun()

    st.subheader("Capacidad del equipo · HIPOTÉTICO")
    st.caption("No es capacidad real. Cupo semanal × 2 semanas de ciclo (3–15 oct). "
               "Las cuentas con contacto de KAM en curso no consumen cupo.")
    cupo, horas, reserva = L.ESCENARIOS[esc]
    usados = min(int((df["estado_efectivo"] == "ELIGIBLE").sum()), L.cupo_ciclo(esc))
    c = st.columns(4)
    kpi(c[0], cupo, "Cupo semanal", f"ciclo: {L.cupo_ciclo(esc)}")
    kpi(c[1], horas, "Horas CS / semana", "HIPOTÉTICO")
    kpi(c[2], reserva, "Reserva urgente R-01", "las R-01 ya van primero en R-05")
    kpi(c[3], n_bloq, "Cola bloqueada", "CAPACITY_BLOCKED")
    st.progress(usados / L.cupo_ciclo(esc), text=f"Uso del cupo del ciclo: {usados} de {L.cupo_ciclo(esc)}")

    st.markdown("**Alertas por responsable**")
    por_resp = alertas.groupby("responsable").size().sort_values(ascending=False)
    st.bar_chart(por_resp, color=VIOLETA)

    st.markdown("**Cola CAPACITY_BLOCKED** (reevaluar semanal)")
    blk = df[df["estado_efectivo"] == "CAPACITY_BLOCKED"].sort_values("r05_rank")
    urg = blk[(blk["regla"] == "R-01")]
    if len(urg):
        st.warning(f"{len(urg)} cuentas R-01 bloqueadas con plazo al 15 oct: escalar a supervisor.")
    st.dataframe(blk[["account_id", "regla", "r05_rank", "mrr_usd", "plazo", "responsable"]].head(50),
                 hide_index=True, use_container_width=True,
                 column_config={"mrr_usd": st.column_config.NumberColumn("MRR USD/mes (exposición)", format="$%.0f"),
                                "plazo": st.column_config.DateColumn(format="DD MMM")})
    st.caption(f"Se muestran 50 de {len(blk):,}.")

# =====================================================================
# 4 · EVIDENCIA Y RESULTADOS
# =====================================================================
elif pagina == "Evidencia y resultados":
    st.title("Evidencia y resultados")
    st.subheader("Evidencia de la señal")
    st.caption("EXPLORATORIO · SOLO LECTURA · asociación descriptiva · sin ajuste por plan/MRR/antigüedad")
    t = met["evidencia_total"]
    c = st.columns(2)
    kpi(c[0], f"{t['True']['tasa']:.1%}", "Baja a 30 días CON caída de mensajes ≥50%",
        f"{t['True']['bajas']:,}/{t['True']['n']:,}")
    kpi(c[1], f"{t['False']['tasa']:.1%}", "Baja a 30 días SIN caída",
        f"{t['False']['bajas']:,}/{t['False']['n']:,}")
    piv = ev.pivot(index="mes", columns="caida", values="tasa_pct").rename(
        columns={True: "Con caída", False: "Sin caída"})
    st.bar_chart(piv[["Con caída", "Sin caída"]], color=[VIOLETA, LAVANDA])
    st.caption(f"Modelo de apoyo (baseline, entrenado may–ago): ROC-AUC {met['sep_roc_auc']:.2f} · "
               f"PR-AUC {met['sep_pr_auc']:.2f} · Brier {met['sep_brier']:.3f} en el corte de sep. "
               "Preliminar; la probabilidad no ordena la cola.")

    st.subheader("Resultados del piloto")
    c = st.columns(4)
    for col, n in zip(c, ["Retención a 30 días", "Retención de ingresos", "Lift incremental",
                          "Costo por cuenta retenida"]):
        kpi(col, "UNKNOWN", n, "Pendiente · piloto sin resultados")
    st.info("El efecto de las intervenciones no es medible sin grupo de comparación y piloto aleatorizado.")
    dec = leer(DEC_CSV, DEC_COLS); exe = leer(EXE_CSV, EXE_COLS)
    st.markdown("**Flujo operativo** (solo actividad, no resultado)")
    f = st.columns(3)
    kpi(f[0], len(alertas), "Alerta", "abiertas")
    kpi(f[1], dec["account_id"].nunique() if len(dec) else 0, "Revisada", "con decisión")
    kpi(f[2], int((exe["estado"] != "NOT_STARTED").sum()) if len(exe) else 0, "Contactada / en curso", "ejecuciones iniciadas")

# =====================================================================
# 5 · REGISTRO Y AUDITORÍA
# =====================================================================
else:
    st.title("Registro y auditoría")
    if rol not in ("Supervisor CS", "Analítica"):
        st.warning("Sin acceso para este rol."); st.stop()
    dec = leer(DEC_CSV, DEC_COLS)
    c = st.columns(4)
    kpi(c[0], len(dec), "Decisiones", "registradas")
    kpi(c[1], "—", "Abstenciones R-04", "no derivable con v3")
    kpi(c[2], int((df["estado_efectivo"] == "REVIEW_REQUIRED").sum()), "Uso previo en cero / por revisar", "REVIEW_REQUIRED")
    kpi(c[3], int((df["estado_efectivo"] == "INSUFFICIENT_DATA").sum()), "Datos insuficientes", "INSUFFICIENT_DATA")
    t1, t2 = st.tabs(["Decisiones", "Abstenciones R-04"])
    with t1:
        st.dataframe(dec if len(dec) else pd.DataFrame({"": ["Sin decisiones registradas"]}),
                     hide_index=True, use_container_width=True)
        st.caption("Registro de solo agregar: las decisiones nunca se sobrescriben.")
    with t2:
        st.info("R-04 (sentimiento aislado sin alerta) no se puede derivar con v3: el texto de "
                "Intercom llega solo hasta el 16-ago.")
    st.markdown("**Banderas de suspensión de regla**")
    b = st.columns(3)
    b[0].checkbox("Contactos duplicados", disabled=True)
    b[1].checkbox("Incentivos sin autorización", disabled=True)
    b[2].checkbox("Datos críticos ausentes", disabled=True)
    st.caption("R-01 / R-02 sin suspensión registrada.")

st.markdown('<div class="foot">Asociación, no causalidad · MRR = exposición, no pérdida ni CLV · '
            'Costos y capacidad HIPOTÉTICOS</div>', unsafe_allow_html=True)
