"""Prototipo Streamlit · Caída de uso como señal temprana de churn (LeadSales, Equipo 6 Luxxos).
Ejecutar:  streamlit run app.py
"""
from datetime import datetime
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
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
.kpi {{ background:#fff; border:1px solid #E3E4E5; border-radius:28px; padding:14px 18px;
       box-shadow:0 4px 18px rgba(32,43,55,.05); }}
.kpi .v {{ font-size:1.9rem; font-weight:700; color:#3438B5; line-height:1.1; }}
.kpi .l {{ font-size:.8rem; color:#2E353E; }} .kpi .s {{ font-size:.72rem; color:#A9ACB0; }}
.foot {{ color:#A9ACB0; font-size:.75rem; margin-top:2rem; }}
section[data-testid="stSidebar"] {{ background:#fff; }}
div.stButton > button[kind="primary"] {{ border-radius:10px; }}
</style>
<div class="banner">Versión candidata v0.1 · No autorizada para producción · Piloto supervisado</div>
""", unsafe_allow_html=True)

st.markdown("""
<style>
header[data-testid="stHeader"], footer, #MainMenu {display:none}
section[data-testid="stSidebar"]{width:260px!important;border-right:1px solid #E3E4E5}
div[role="radiogroup"] label{padding:8px 12px;border-radius:10px;width:100%}
div[role="radiogroup"] label > div:first-child{display:none}
div[role="radiogroup"] label:has(input:checked){background:#D5DBF6;color:#3438B5;font-weight:500}
.stTabs [data-baseweb="tab-list"]{gap:6px;background:#F1F2F4;border-radius:999px;padding:4px;width:fit-content}
.stTabs [data-baseweb="tab"]{border-radius:999px;padding:4px 16px}
.stTabs [aria-selected="true"]{background:#fff;box-shadow:0 1px 4px rgba(0,0,0,.12)}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"]{display:none}
div[data-testid="stVerticalBlockBorderWrapper"]{border-radius:28px;border-color:#E3E4E5}
.av{display:inline-flex;width:28px;height:28px;border-radius:50%;background:#5D60E7;color:#fff;
    align-items:center;justify-content:center;font-size:.68rem;margin-right:8px;vertical-align:middle}
.av.big{width:48px;height:48px;font-size:1rem}
.bars{display:inline-flex;align-items:flex-end;gap:2px;height:30px;margin-right:6px;vertical-align:middle}
.bars i{width:6px;background:#4E45E4;border-radius:2px}
table.cola{width:100%;border-collapse:collapse;font-size:.82rem}
table.cola th{color:#0D0F61;font-weight:500;font-size:.72rem;letter-spacing:.04em;text-transform:uppercase}
table.cola td,table.cola th{padding:8px 6px;border-bottom:1px solid #E3E4E5;text-align:left}
table.cola a{color:#3438B5;font-weight:500;text-decoration:none}
</style>
""", unsafe_allow_html=True)


def chip(txt):
    bg, fg = CHIP.get(txt, ("#F1F2F4", "#2E353E"))
    return f'<span class="chip" style="background:{bg};color:{fg}">{txt}</span>'


def kpi(col, valor, label, sub="", color="#3438B5"):
    col.markdown(f'<div class="kpi"><div class="l">{label}</div><div class="v" style="color:{color}">{valor}</div>'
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

# ---------- encabezado superior ----------
ROLES = ["Supervisor CS", "Agente CS", "Soporte", "Dirección comercial/Finanzas", "Analítica"]
if "cuenta" in st.query_params:            # links de la tabla: ?cuenta=WS-xxxxx
    st.session_state["cuenta"] = st.query_params["cuenta"]
    st.session_state["pagina"] = "Detalle de cuenta"
    st.query_params.clear()

h = st.columns([3, 2, 1, 2])
busqueda = h[0].text_input("Buscar", placeholder="Buscar cuenta (WS-00286)…", label_visibility="collapsed")
rol = h[1].selectbox("Rol simulado", ROLES, label_visibility="collapsed", format_func=lambda x: f"Rol: {x}")
campana = h[2].popover("🔔 3")
h[3].selectbox("Fecha de corte", ["Corte 30 sep 2026"], label_visibility="collapsed")
esc = st.session_state.get("esc", "Media")   # el escenario se elige en "Tareas y capacidad"

with st.sidebar:
    st.markdown(f"<h2 style='color:{INDIGO};margin:0'>leadsales</h2>"
                "<div style='letter-spacing:.25em;font-size:.65rem;color:#0D0F61;margin-bottom:12px'>INTELLIGENCE</div>",
                unsafe_allow_html=True)
    if rol == "Agente CS":
        yo = st.selectbox("Soy el responsable", sorted(base["responsable"].dropna().unique()))

df = L.aplicar_capacidad(base, esc)
if rol == "Agente CS":
    df = df[df["responsable"] == yo]

alertas = df[df["estado_efectivo"].isin(["ELIGIBLE", "CAPACITY_BLOCKED"])]
n_bloq = int((df["estado_efectivo"] == "CAPACITY_BLOCKED").sum())
r01_pend = alertas[alertas["regla"] == "R-01"]

with campana:
    st.write(f"**{(alertas['regla']=='R-01').sum()}** alertas R-01 en el corte del 30 sep")
    st.write(f"Plazo de revisión al 15 oct · quedan **{L.dias_restantes(pd.Timestamp('2026-10-15'))}** días")
    st.write(f"**{n_bloq}** cuentas en cola por capacidad (revisión semanal)")

with st.sidebar:
    pagina = st.radio("Pantalla", ["Cuentas en riesgo", "Detalle de cuenta", "Tareas y capacidad",
                                   "Evidencia y resultados", "Registro y auditoría"],
                      key="pagina", label_visibility="collapsed",
                      format_func=lambda p: f"{p}   ·  {len(alertas)}" if p == "Cuentas en riesgo" else p)
    st.caption("Corte 30 sep 2026 · evaluación 3 oct 2026")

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
    kpi(c[1], f"{len(alertas):,}", "Alertas abiertas", "R-01 y R-02", color="#F66F6F")
    kpi(c[2], L.fmt_usd(alertas["mrr_usd"].sum()), "MRR expuesto en alertas",
        f"USD/mes · {int(alertas['mrr_usd'].isna().sum())} MRR ausente")
    kpi(c[3], f"{len(r01_pend)} R-01", "Plazo por vencer",
        f"plazo 15 oct · quedan {L.dias_restantes(pd.Timestamp('2026-10-15'))} d · {n_bloq} bloqueadas")

    st.subheader("Cola de revisión")
    st.caption("Evaluación: 3 oct 2026 · corte mensual completo")

    def limpiar():
        st.session_state["f_reg"] = ["R-01", "R-02"]
        st.session_state["f_est"] = ["ELIGIBLE", "CAPACITY_BLOCKED"]
        st.session_state["f_plan"] = []

    f = st.columns([1, 2, 1, 1, 1])
    reglas = f[0].multiselect("Regla", ["R-01", "R-02"], default=["R-01", "R-02"], key="f_reg",
                              help="Vacío = todas, incluidas cuentas sin regla")
    est = f[1].multiselect("Elegibilidad", L.ESTADOS, default=["ELIGIBLE", "CAPACITY_BLOCKED"], key="f_est")
    planes = f[2].multiselect("Plan", sorted(df["plan"].dropna().unique()), key="f_plan")
    topn = f[3].number_input("Mostrar", 10, 300, 25, step=5)
    f[4].button("Limpiar", on_click=limpiar)

    v = df[df["estado_efectivo"].isin(est)]
    if reglas:
        v = v[v["regla"].isin(reglas)]
    if planes:
        v = v[v["plan"].isin(planes)]
    if busqueda:
        v = v[v["account_id"].str.contains(busqueda.strip(), case=False)]
    v = v.sort_values(["r05_rank", "account_id"], na_position="last")
    st.caption(f"{len(v):,} cuentas con estos filtros · se muestran las primeras {int(topn)}")
    v = v.head(int(topn))

    def barras(vals):
        num = [x for x in vals if pd.notna(x)]
        mx = max(num) if num and max(num) > 0 else 1
        return '<span class="bars">' + "".join(
            f'<i style="height:{max(3, int(28 * (0 if pd.isna(x) else x) / mx))}px" title="{"—" if pd.isna(x) else int(x)}"></i>'
            for x in vals) + "</span>"

    def fila(r):
        d = L.dias_restantes(r["plazo"])
        plazo = "—" if d is None else f'{r["plazo"]:%d %b} · {d} d'
        regla_txt = r["regla"] if pd.notna(r["regla"]) else "—"
        return (f'<tr><td><span class="av">{r["account_id"][-2:]}</span>'
                f'<a href="?cuenta={r["account_id"]}" target="_self">{r["account_id"]}</a>'
                f'<br><small style="color:#A9ACB0;margin-left:36px">{r["plan"]}</small></td>'
                f'<td>{chip(regla_txt)}</td>'
                f'<td>{barras([r[f"msg_{m}"] for m in L.MESES])}<b>{L.fmt_pct(r["cambio_pct"])}</b></td>'
                f'<td>{L.fmt_usd(r["mrr_usd"])}</td>'
                f'<td>{r["churn_probability"]:.1%}<br><small style="color:#A9ACB0">baseline preliminar</small></td>'
                f'<td>{chip(r["estado_efectivo"])}</td><td>{plazo}</td>'
                f'<td>{r["responsable"] if pd.notna(r["responsable"]) else "—"}</td></tr>')

    st.markdown(
        '<table class="cola"><tr><th>Cuenta</th><th>Regla</th><th>Mensajes jun–sep</th>'
        '<th>MRR USD/mes (exposición)</th><th>Prob. 30d</th><th>Elegibilidad</th>'
        '<th>Plazo</th><th>Responsable</th></tr>' + "".join(fila(r) for _, r in v.iterrows()) + "</table>",
        unsafe_allow_html=True)
    st.caption("Orden R-05 · probabilidad excluida · haz clic en una cuenta para abrir su detalle.")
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

    st.markdown(f'<span class="av big">{acct[-2:]}</span><span style="font-size:1.5rem;font-weight:700">{acct}</span> '
                f'<span style="color:#A9ACB0">· {r["plan"]} · {r["segmento"]}</span> &nbsp; '
                + chip(r["regla"] if pd.notna(r["regla"]) else "SIN REGLA") + " " + chip(r["estado_efectivo"]),
                unsafe_allow_html=True)
    c = st.columns(5)
    kpi(c[0], r["plan"], "Plan", f"{r['segmento']} · {r['pais']}")
    kpi(c[1], f"{r['days_tenure'] // 30} meses", "Antigüedad", r["industria"])
    kpi(c[2], L.fmt_usd(r["mrr_usd"]), "MRR USD/mes (exposición)", "fin de mes")
    kpi(c[3], L.fmt_pct(r["cambio_pct"]), "Cambio de mensajes", "sep vs ago")
    kpi(c[4], f"{r['churn_probability']:.1%}", "Prob. 30d", "baseline preliminar · no es éxito de intervención")

    izq, der = st.columns([3, 2])
    with izq.container(border=True):
        st.subheader("Uso de los últimos 4 meses")
        msgs = [r[f"msg_{m}"] for m in L.MESES]
        fig = go.Figure()
        fig.add_scatter(x=L.MESES, y=msgs, name="Mensajes", mode="lines+markers",
                        line=dict(color=VIOLETA, width=3))
        fig.add_scatter(x=L.MESES, y=[r[f"chats_{m}"] for m in L.MESES], name="Chats", mode="lines+markers",
                        line=dict(color="#A9ACB0", width=2, dash="dot"))
        fig.add_shape(type="line", x0="ago", x1="ago", y0=0, y1=1, yref="paper",
                      line=dict(color="#A9ACB0", dash="dot"))
        fig.add_annotation(x="ago", y=1, yref="paper", text="mes base", showarrow=False, yshift=10,
                           font=dict(size=11, color="#A9ACB0"))
        fig.add_annotation(x="sep", y=msgs[-1] if pd.notna(msgs[-1]) else 0, text=L.fmt_pct(r["cambio_pct"]),
                           showarrow=True, arrowcolor="#F66F6F", font=dict(color="#F66F6F", size=13), ay=-30)
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=30, b=10), template="simple_white",
                          legend=dict(orientation="h", y=-0.2), font=dict(family="DM Sans"))
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Mes base de la comparación: ago. Valores faltantes se muestran vacíos, no como 0.")
    with der.container(border=True):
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
    nuevo_esc = st.radio("Escenario", list(L.ESCENARIOS), index=list(L.ESCENARIOS).index(esc),
                         horizontal=True, key="esc_sel")
    if nuevo_esc != esc:
        st.session_state["esc"] = nuevo_esc
        st.rerun()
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
    fig = go.Figure(go.Bar(x=por_resp.index.astype(str), y=por_resp.values, marker_color=VIOLETA))
    fig.update_layout(height=280, margin=dict(l=10, r=10, t=10, b=10), template="simple_white",
                      yaxis_title="Alertas", font=dict(family="DM Sans"))
    st.plotly_chart(fig, use_container_width=True)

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
    fig = go.Figure([go.Bar(x=piv.index, y=piv["Con caída"], name="Con caída", marker_color=VIOLETA),
                     go.Bar(x=piv.index, y=piv["Sin caída"], name="Sin caída", marker_color=LAVANDA)])
    fig.update_layout(barmode="group", height=320, margin=dict(l=10, r=10, t=10, b=10), template="simple_white",
                      yaxis_title="% de baja a 30 días", legend=dict(orientation="h", y=-0.2),
                      font=dict(family="DM Sans"))
    st.plotly_chart(fig, use_container_width=True)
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

st.markdown('<div class="foot">Datos del paquete v3 · IDs seudonimizados · asociación, no causalidad · MRR = exposición, no pérdida ni CLV · '
            'Costos y capacidad HIPOTÉTICOS</div>', unsafe_allow_html=True)
