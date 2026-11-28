"""Prototipo Dash · Caída de uso como señal temprana de churn (LeadSales, Equipo 6 Luxxos).
Ejecutar:  python app.py   -> http://127.0.0.1:8050
"""
from datetime import datetime
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
from dash import Dash, no_update, Input, Output, State, ctx, dcc, html, dash_table
import logic as L

INDIGO, VIOLETA, LAVANDA = "#3E3FC1", "#4E45E4", "#D5DBF6"
ESTILO_FILA = {"display": "flex", "gap": "12px", "flexWrap": "wrap", "margin": "10px 0"}
ESTILO_TARJETA = {
    "flex": "1",
    "minWidth": "190px",
    "backgroundColor": "white",
    "border": "1px solid #E3E4E5",
    "borderRadius": "24px",
    "padding": "14px 18px",
    "boxShadow": "0 4px 18px rgba(32,43,55,.05)",
}
ESTILO_AVISO = {"backgroundColor": "#FFF4E0", "color": "#A35E00", "padding": "12px 16px",
                "borderRadius": "6px", "margin": "10px 0", "fontWeight": "600"}
CHIP = {"ELIGIBLE": ("#E8F6EF", "#348465"), "REVIEW_REQUIRED": ("#FFF1E6", "#C2641A"),
        "CAPACITY_BLOCKED": (LAVANDA, "#3438B5"), "ALREADY_IN_PROGRESS": (LAVANDA, "#3438B5")}
LOG = Path(__file__).parent / "registro"; LOG.mkdir(exist_ok=True)
DEC, EXE = LOG / "decisiones.csv", LOG / "ejecuciones.csv"
DEC_COLS = ["decision_id", "account_id", "regla", "recomendada", "decidida", "estado",
            "override_humano", "motivo", "rol", "fecha"]
EXE_COLS = ["execution_id", "decision_id", "account_id", "accion", "fecha_limite", "estado", "fecha"]
base, ev, met = L.load()


def leer(p, cols): return pd.read_csv(p) if p.exists() else pd.DataFrame(columns=cols)
def agregar(p, cols, fila): pd.DataFrame([fila], columns=cols).to_csv(p, mode="a", header=not p.exists(), index=False)
def now(): return datetime.now().strftime("%Y-%m-%d %H:%M")
def chip(t):
    bg, fg = CHIP.get(t, ("#F1F2F4", "#2E353E"))
    return html.Span(t, className="chip", style={"background": bg, "color": fg})
def kpi(v, l, s=""): return html.Div([html.Div(l, className="l"), html.Div(v, className="v"), html.Div(s, className="s")], className="kpi", style=ESTILO_TARJETA)
def estados(esc): return L.aplicar_capacidad(base, esc)

app = Dash(__name__, suppress_callback_exceptions=True, title="LeadSales · Caída de uso")
app.layout = html.Div(className="wrap", children=[
    html.Div("Versión candidata v0.1 · No autorizada para producción · Piloto supervisado", className="banner"),
    html.H2("leadsales · INTELLIGENCE", style={"color": INDIGO, "margin": "0 0 8px"}),
    html.Div(className="ctl", children=[
        html.Div([html.Label("Rol simulado"), dcc.Dropdown(
            ["Supervisor CS", "Agente CS", "Soporte", "Dirección comercial/Finanzas", "Analítica"],
            "Supervisor CS", id="rol", clearable=False)]),
        html.Div([html.Label("Escenario de capacidad (HIPOTÉTICO)"),
                  dcc.Dropdown(list(L.ESCENARIOS), "Media", id="esc", clearable=False)]),
        html.Div("Corte 30 sep 2026 · evaluación 3 oct 2026", className="note")]),
    dcc.Store(id="cuenta"), dcc.Store(id="tick", data=0),
    dcc.Tabs(id="tabs", value="cola", children=[
        dcc.Tab(label="Cuentas en riesgo", value="cola"), dcc.Tab(label="Detalle de cuenta", value="detalle"),
        dcc.Tab(label="Tareas y capacidad", value="tareas"), dcc.Tab(label="Evidencia y resultados", value="evid"),
        dcc.Tab(label="Registro y auditoría", value="audit")]),
    html.Div(id="msg"), html.Div(id="contenido", style={"marginTop": "12px"}),
    html.P("Asociación, no causalidad · MRR = exposición, no pérdida ni CLV · Costos y capacidad HIPOTÉTICOS",
           className="note", style={"marginTop": "32px"})])


# ---------------- render por pantalla ----------------
@app.callback(Output("contenido", "children"), Input("tabs", "value"), Input("rol", "value"),
              Input("esc", "value"), Input("cuenta", "data"), Input("tick", "data"))
def render(tab, rol, esc, cuenta, _):
    df = estados(esc)
    alertas = df[df["estado_efectivo"].isin(["ELIGIBLE", "CAPACITY_BLOCKED"])]
    bloq = int((df["estado_efectivo"] == "CAPACITY_BLOCKED").sum())
    dias = L.dias_restantes(pd.Timestamp("2026-10-15"))

    if tab == "cola":
        return html.Div([
            html.H3("Cuentas en riesgo"),
            html.Div(style=ESTILO_FILA, children=[
                kpi(f"{len(df):,}", "Cuentas activas", "corte 30 sep"),
                kpi(f"{len(alertas):,}", "Alertas abiertas", "R-01 y R-02"),
                kpi(L.fmt_usd(alertas["mrr_usd"].sum()), "MRR expuesto en alertas",
                    f"USD/mes · {int(alertas['mrr_usd'].isna().sum())} MRR ausente"),
                kpi(f"{(alertas['regla']=='R-01').sum()} R-01", "Plazo por vencer",
                    f"15 oct · quedan {dias} d · {bloq} bloqueadas")]),
            html.Label("Elegibilidad"),
            dcc.Dropdown(L.ESTADOS, ["ELIGIBLE", "CAPACITY_BLOCKED"], multi=True, id="f-est"),
            html.Div(id="aviso-vacio"),
            dash_table.DataTable(
                id="tbl", row_selectable="single", page_size=20, sort_action="native", filter_action="native",
                columns=[{"name": n, "id": i} for i, n in [
                    ("account_id", "Cuenta"), ("plan", "Plan"), ("regla", "Regla"), ("msg_jun", "Jun"),
                    ("msg_jul", "Jul"), ("msg_ago", "Ago"), ("msg_sep", "Sep"), ("cambio", "Cambio"),
                    ("mrr", "MRR USD/mes (exposición)"), ("prob", "Prob. 30d (baseline prelim.)"),
                    ("estado_efectivo", "Elegibilidad"), ("plazo_txt", "Plazo"), ("responsable", "Responsable")]],
                style_header={"background": LAVANDA, "fontWeight": "700", "color": "#3438B5"},
                style_cell={"fontFamily": "DM Sans", "fontSize": "13px", "padding": "6px"},
                style_data_conditional=[{"if": {"filter_query": '{estado_efectivo} = "ELIGIBLE"', "column_id": "estado_efectivo"},
                                         "color": "#348465", "fontWeight": "700"}]),
            html.P("Orden R-05 · la probabilidad no ordena ni filtra. Elige una fila para abrir el detalle.", className="note")])

    if tab == "detalle":
        ids = df.sort_values(["r05_rank", "account_id"], na_position="last")["account_id"].tolist()
        acct = cuenta if cuenta in ids else ids[0]
        r = df[df["account_id"] == acct].iloc[0]
        rec = L.accion_recomendada(r); nombre, quien, costo, nota = L.CATALOGO[rec]
        ok, razon = L.puede_ejecutar(r)
        regla = r["regla"] if pd.notna(r["regla"]) else "—"
        fig = go.Figure()
        fig.add_scatter(x=L.MESES, y=[r[f"msg_{m}"] for m in L.MESES], name="Mensajes", line_color=VIOLETA)
        fig.add_scatter(x=L.MESES, y=[r[f"chats_{m}"] for m in L.MESES], name="Chats", line_color="#A9ACB0")
        fig.update_layout(height=280, margin=dict(l=10, r=10, t=10, b=10), template="simple_white")
        dec = leer(DEC, DEC_COLS); prev = dec[dec["account_id"] == acct]
        puede_dec, puede_prop = rol == "Supervisor CS", rol in ("Supervisor CS", "Agente CS")
        botones = []
        if puede_dec:
            botones = [html.Button("Autorizar", id="b-aut", className="btn"),
                       html.Button("Modificar", id="b-mod", className="btn sec"),
                       html.Button("Rechazar", id="b-rec", className="btn sec")]
        elif puede_prop:
            botones = [html.Button("Proponer", id="b-prop", className="btn")]
        return html.Div([
            html.H3([acct, " "]), html.Div([chip(regla), chip(r["estado_efectivo"])]),
            html.Div(style=ESTILO_FILA, children=[
                kpi(r["plan"], "Plan", f"{r['segmento']} · {r['pais']}"),
                kpi(f"{r['days_tenure'] // 30} meses", "Antigüedad", r["industria"]),
                kpi(L.fmt_usd(r["mrr_usd"]), "MRR USD/mes (exposición)", "fin de mes"),
                kpi(L.fmt_pct(r["cambio_pct"]), "Cambio de mensajes", "sep vs ago"),
                kpi(f"{r['churn_probability']:.1%}", "Prob. 30d", "baseline preliminar · no es éxito de intervención")]),
            dcc.Dropdown(ids, acct, id="dd-cuenta", clearable=False),
            html.H4("Uso de los últimos 4 meses"), dcc.Graph(figure=fig, config={"displayModeBar": False}),
            html.H4("Por qué esta alerta"),
            html.P(f"{regla} v0.1 · corte 30 sep 2026 · m0–m3: " +
                   " · ".join(f"{int(r[f'msg_{m}']):,}" for m in reversed(L.MESES)) + " · 4 de 4 meses comparables"),
            html.P("Fórmula R-01: (mensajes mes actual − mes previo) / mes previo ≤ −50%, base > 0.", className="note"),
            html.H4("Antes de actuar"),
            dcc.Checklist(["Estacionalidad del negocio", "Falla técnica temporal", "Cambio de operación del cliente"],
                          id="alt", inline=True),
            dcc.Checklist(["Revisé las explicaciones alternativas"], id="revisada"),
            html.P("Causa: hipótesis, no confirmada · fuente: — · incertidumbre: —", className="note"),
            html.H4("Acción recomendada"),
            html.P(f"{rec} · {nombre} · {quien} · costo ${costo:,.1f} (HIPOTÉTICO) · {nota}"),
            html.Div(f"Ejecución deshabilitada: {razon}", className="warn") if not ok else None,
            dcc.Input(id="motivo", placeholder="Motivo (obligatorio al modificar o rechazar)", style={"width": "380px"}),
            dcc.Dropdown(list(L.CATALOGO), rec, id="nueva", clearable=False, style={"width": "120px", "display": "inline-block"}),
            html.Div(botones, style={"marginTop": "10px"})
            if (puede_dec or puede_prop) else html.Div("Este rol es de solo lectura.", className="note"),
            dcc.Store(id="ctx", data={"acct": acct, "rec": rec, "regla": regla, "ok": ok,
                                      "plazo": str(r["plazo"].date()) if pd.notna(r["plazo"]) else "—",
                                      "n": len(prev)}),
            html.H4("Historial de decisiones (solo se agrega)"),
            dash_table.DataTable(data=prev.drop(columns=["account_id"]).to_dict("records"),
                                 columns=[{"name": c, "id": c} for c in DEC_COLS if c != "account_id"],
                                 style_cell={"fontFamily": "DM Sans", "fontSize": "13px"}) if len(prev)
            else html.P("Sin decisiones registradas", className="note")])

    if tab == "tareas":
        cupo, horas, reserva = L.ESCENARIOS[esc]
        usados = min(int((df["estado_efectivo"] == "ELIGIBLE").sum()), L.cupo_ciclo(esc))
        exe = leer(EXE, EXE_COLS)
        ult = exe.sort_values("fecha").groupby("execution_id").tail(1) if len(exe) else exe
        por = alertas.groupby("responsable").size().sort_values(ascending=False)
        fig = go.Figure(go.Bar(x=por.index, y=por.values, marker_color=VIOLETA))
        fig.update_layout(height=260, margin=dict(l=10, r=10, t=10, b=10), template="simple_white")
        blk = df[df["estado_efectivo"] == "CAPACITY_BLOCKED"].sort_values("r05_rank").head(50)
        return html.Div([
            html.H3("Tareas y capacidad"), html.H4("Ejecuciones del piloto"),
            dash_table.DataTable(id="tbl-exe", data=ult.to_dict("records"), row_selectable="single",
                                 columns=[{"name": c, "id": c} for c in EXE_COLS],
                                 style_cell={"fontFamily": "DM Sans", "fontSize": "13px"})
            if len(ult) else html.P("Aún no hay ejecuciones; se crean al autorizar o modificar.", className="note"),
            html.Div([dcc.Dropdown(["STARTED", "COMPLETED", "FAILED", "CANCELLED"], "STARTED", id="nuevo-est",
                                   clearable=False, style={"width": "180px", "display": "inline-block"}),
                      html.Button("Registrar estado", id="b-est", className="btn")])
            if len(ult) and rol in ("Supervisor CS", "Agente CS") else None,
            html.H4("Capacidad del equipo · HIPOTÉTICO"),
            html.P("No es capacidad real. Cupo semanal × 2 semanas de ciclo (3–15 oct). "
                   "Las cuentas con contacto KAM en curso no consumen cupo.", className="note"),
            html.Div(style=ESTILO_FILA, children=[
                kpi(cupo, "Cupo semanal", f"ciclo: {L.cupo_ciclo(esc)}"), kpi(horas, "Horas CS / semana", "HIPOTÉTICO"),
                kpi(reserva, "Reserva urgente R-01", "las R-01 van primero en R-05"),
                kpi(bloq, "Cola bloqueada", "CAPACITY_BLOCKED")]),
            html.P(f"Uso del cupo del ciclo: {usados} de {L.cupo_ciclo(esc)}"),
            html.H4("Alertas por responsable"), dcc.Graph(figure=fig, config={"displayModeBar": False}),
            html.H4("Cola CAPACITY_BLOCKED (reevaluar semanal)"),
            dash_table.DataTable(data=blk[["account_id", "regla", "r05_rank", "mrr_usd", "responsable"]].to_dict("records"),
                                 columns=[{"name": c, "id": c} for c in ["account_id", "regla", "r05_rank", "mrr_usd", "responsable"]],
                                 page_size=10, style_cell={"fontFamily": "DM Sans", "fontSize": "13px"}),
            html.P(f"Se muestran 50 de {bloq:,}.", className="note")])

    if tab == "evid":
        t = met["evidencia_total"]
        piv = ev.pivot(index="mes", columns="caida", values="tasa_pct")
        fig = go.Figure([go.Bar(x=piv.index, y=piv[True], name="Con caída", marker_color=VIOLETA),
                         go.Bar(x=piv.index, y=piv[False], name="Sin caída", marker_color=LAVANDA)])
        fig.update_layout(barmode="group", height=300, yaxis_title="% baja a 30 días",
                          margin=dict(l=10, r=10, t=10, b=10), template="simple_white")
        dec, exe = leer(DEC, DEC_COLS), leer(EXE, EXE_COLS)
        return html.Div([
            html.H3("Evidencia y resultados"),
            html.P("EXPLORATORIO · SOLO LECTURA · asociación descriptiva · sin ajuste por plan/MRR/antigüedad", className="note"),
            html.Div(style=ESTILO_FILA, children=[
                kpi(f"{t['True']['tasa']:.1%}", "Baja a 30 días CON caída ≥50%", f"{t['True']['bajas']:,}/{t['True']['n']:,}"),
                kpi(f"{t['False']['tasa']:.1%}", "Baja a 30 días SIN caída", f"{t['False']['bajas']:,}/{t['False']['n']:,}")]),
            dcc.Graph(figure=fig, config={"displayModeBar": False}),
            html.P(f"Modelo de apoyo (baseline, entrenado may–ago): ROC-AUC {met['sep_roc_auc']:.2f} · "
                   f"PR-AUC {met['sep_pr_auc']:.2f} · Brier {met['sep_brier']:.3f}. Preliminar.", className="note"),
            html.H4("Resultados del piloto"),
            html.Div(style=ESTILO_FILA, children=[kpi("UNKNOWN", n, "Pendiente · piloto sin resultados") for n in
                     ["Retención a 30 días", "Retención de ingresos", "Lift incremental", "Costo por cuenta retenida"]]),
            html.Div("El efecto de las intervenciones no es medible sin grupo de comparación y piloto aleatorizado.", className="warn"),
            html.Div(style=ESTILO_FILA, children=[
                kpi(len(alertas), "Alerta", "abiertas"),
                kpi(dec["account_id"].nunique() if len(dec) else 0, "Revisada", "con decisión"),
                kpi(int((exe["estado"] != "NOT_STARTED").sum()) if len(exe) else 0, "En curso", "ejecuciones iniciadas")])])

    # auditoría
    if rol not in ("Supervisor CS", "Analítica"):
        return html.Div("Sin acceso para este rol.", className="warn")
    dec = leer(DEC, DEC_COLS)
    return html.Div([
        html.H3("Registro y auditoría"),
        html.Div(style=ESTILO_FILA, children=[
            kpi(len(dec), "Decisiones", "registradas"), kpi("—", "Abstenciones R-04", "no derivable con v3"),
            kpi(int((df["estado_efectivo"] == "REVIEW_REQUIRED").sum()), "Por revisar", "REVIEW_REQUIRED"),
            kpi(int((df["estado_efectivo"] == "INSUFFICIENT_DATA").sum()), "Datos insuficientes", "INSUFFICIENT_DATA")]),
        dash_table.DataTable(data=dec.to_dict("records"), columns=[{"name": c, "id": c} for c in DEC_COLS],
                             page_size=15, style_cell={"fontFamily": "DM Sans", "fontSize": "13px"})
        if len(dec) else html.P("Sin decisiones registradas", className="note"),
        html.P("Registro de solo agregar: las decisiones nunca se sobrescriben. "
               "R-04 no se puede derivar: el texto de Intercom llega solo hasta el 16-ago. "
               "R-01 / R-02 sin suspensión registrada.", className="note")])


# ---------------- interacciones ----------------
@app.callback(Output("tbl", "data"), Output("aviso-vacio", "children"),
              Input("f-est", "value"), Input("esc", "value"), Input("rol", "value"))
def tabla_cola(est, esc, _):
    v = estados(esc)
    v = v[v["estado_efectivo"].isin(est or [])].sort_values(["r05_rank", "account_id"], na_position="last")
    if v.empty:
        return [], html.Div("No hay cuentas con esos filtros. Amplia la seleccion de elegibilidad.", style=ESTILO_AVISO)
    return pd.DataFrame({
        "account_id": v["account_id"], "plan": v["plan"], "regla": v["regla"].fillna("—"),
        "msg_jun": v["msg_jun"], "msg_jul": v["msg_jul"], "msg_ago": v["msg_ago"], "msg_sep": v["msg_sep"],
        "cambio": v["cambio_pct"].map(L.fmt_pct), "mrr": v["mrr_usd"].round(0),
        "prob": (v["churn_probability"] * 100).round(1).astype(str) + "%",
        "estado_efectivo": v["estado_efectivo"],
        "plazo_txt": v["plazo"].dt.strftime("%d %b").fillna("—"), "responsable": v["responsable"].fillna("—"),
    }).to_dict("records"), None


@app.callback(Output("cuenta", "data", allow_duplicate=True), Output("tabs", "value", allow_duplicate=True),
              Input("tbl", "selected_rows"), State("tbl", "derived_virtual_data"), prevent_initial_call=True)
def abrir_detalle(sel, data):
    if not sel or not data: return no_update, no_update
    return data[sel[0]]["account_id"], "detalle"


@app.callback(Output("cuenta", "data", allow_duplicate=True), Input("dd-cuenta", "value"), prevent_initial_call=True)
def cambiar_cuenta(v): return v


@app.callback(Output("msg", "children"), Output("tick", "data"),
              Input("b-aut", "n_clicks"), Input("b-mod", "n_clicks"), Input("b-rec", "n_clicks"),
              Input("b-prop", "n_clicks"), Input("b-est", "n_clicks"),
              State("ctx", "data"), State("motivo", "value"), State("nueva", "value"), State("revisada", "value"),
              State("rol", "value"), State("tick", "data"), State("tbl-exe", "selected_rows"),
              State("tbl-exe", "data"), State("nuevo-est", "value"), prevent_initial_call=True)
def accion(a, m, r, p, e, c, motivo, nueva, revisada, rol, tick, sel, exe_data, nuevo_est):
    quien = ctx.triggered_id
    if not ctx.triggered[0]["value"]: return "", tick
    err = lambda t: (html.Div(t, className="warn"), tick)
    if quien == "b-est":
        if not sel: return err("Selecciona una ejecución.")
        f = exe_data[sel[0]]
        agregar(EXE, EXE_COLS, {**f, "estado": nuevo_est, "fecha": now()})
        return html.Div("Estado registrado.", className="ok"), tick + 1
    motivo = (motivo or "").strip()
    estado = {"b-aut": "APPROVED", "b-mod": "MODIFIED", "b-rec": "REJECTED", "b-prop": "PENDING"}[quien]
    if estado in ("APPROVED", "MODIFIED") and not c["ok"]: return err("Ejecución deshabilitada para esta cuenta.")
    if estado == "APPROVED" and not revisada: return err("Marca la revisión de explicaciones alternativas antes de autorizar.")
    if estado in ("MODIFIED", "REJECTED") and not motivo: return err("El motivo es obligatorio.")
    if estado == "MODIFIED" and nueva == "A02": return err("A02 requiere Dirección comercial y Finanzas.")
    decidida = {"APPROVED": c["rec"], "MODIFIED": nueva, "REJECTED": "A06", "PENDING": c["rec"]}[estado]
    did = f"DEC-{c['acct']}-{c['n'] + 1:03d}"
    agregar(DEC, DEC_COLS, dict(decision_id=did, account_id=c["acct"], regla=c["regla"] + " v0.1", recomendada=c["rec"],
            decidida=decidida, estado=estado, override_humano="Sí" if decidida != c["rec"] else "No",
            motivo=motivo or ("Revisión preventiva autorizada" if estado == "APPROVED" else "Revisión humana pendiente"),
            rol=rol, fecha=now()))
    if estado in ("APPROVED", "MODIFIED"):
        agregar(EXE, EXE_COLS, dict(execution_id=f"EXE-{c['acct']}-{c['n'] + 1:03d}", decision_id=did, account_id=c["acct"],
                accion=decidida, fecha_limite=c["plazo"], estado="NOT_STARTED", fecha=now()))
    return html.Div(f"Decisión {did} registrada ({estado}).", className="ok"), tick + 1


if __name__ == "__main__":
    app.run(debug=True, port=8050)
