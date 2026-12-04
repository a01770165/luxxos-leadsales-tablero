"""Genera los archivos del tablero para un corte mensual a partir del paquete v3 de LeadSales.

Uso:  python scripts/generar_corte.py ruta/reto-tec-leadsales-datos-v3.zip 2026-10-31

Nota: el corte del 30 sep del tablero conserva su probabilidad original (modelo entrenado may–ago);
este script calcula la probabilidad con el modelo del HO8 (entrenado may–jul, probado ago–sep).

Escribe en datos/:
  cuentas_corte_<corte>.csv        una fila por cuenta activa al corte, con regla, estado, orden R-05,
                                   responsable y probabilidad del modelo baseline
  evidencia_mensual_<corte>.csv    baja a 30 días con y sin caída de mensajes, por mes de corte
  metricas_<corte>.json            totales de la evidencia, razón de momios, modelo y línea base

Misma lógica que produjo cuentas_corte_2026-09-30.csv (se verificó fila por fila) y mismas
definiciones que el análisis del HO8 (08_Visualizaciones_y_reproduccion/analyze.py).
Requiere pandas, numpy, scikit-learn y statsmodels.
"""
import json, sys, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, confusion_matrix, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ZIP, CORTE = sys.argv[1], pd.Timestamp(sys.argv[2] if len(sys.argv) > 2 else "2026-10-31")
OUT = Path(__file__).resolve().parent.parent / "datos"
Z = zipfile.ZipFile(ZIP)
read = lambda n: pd.read_csv(Z.open("paquete-v3/datos/" + n + ".csv"))
Q, P, K = read("perfil_cuentas"), read("panel_mensual"), read("intervenciones_kam")
ABR = {1: "ene", 2: "feb", 3: "mar", 4: "abr", 5: "may", 6: "jun", 7: "jul", 8: "ago", 9: "sep", 10: "oct", 11: "nov", 12: "dic"}
NUM = ["n_mensajes", "dias_activos", "n_chats", "n_leads", "mrr_usd", "days_tenure", "decline", "n_eventos_morosidad", "morosity"]
CAT = ["plan", "segmento"]

p = P.merge(Q[["account_id", "fecha_inicio", "fecha_baja"]], on="account_id", validate="many_to_one")
p["cut"] = pd.to_datetime(p.mes) + pd.offsets.MonthEnd(0)
p["alta"], p["baja"] = pd.to_datetime(p.fecha_inicio), pd.to_datetime(p.fecha_baja)
p = p.sort_values(["account_id", "cut"])
p["prev"] = p.groupby("account_id").n_mensajes.shift()
p["decline"] = np.where(p.prev > 0, (p.prev - p.n_mensajes) / p.prev, np.nan)
p["y"] = ((p.baja > p.cut) & (p.baja <= p.cut + pd.Timedelta(days=30))).astype(int)
p["days_tenure"] = (p.cut - p.alta).dt.days
p["morosity"] = p.en_morosidad.astype(str).str.lower().eq("true").astype(int)

# ---------- cuentas del corte ----------
meses = [(CORTE - pd.DateOffset(months=k)).to_period("M") for k in (3, 2, 1, 0)]
tags = [ABR[m.month] for m in meses]
cur = p[(p.cut == CORTE) & (p.estado_en_mes == "activa")].copy()
wide = p[p.mes.isin([str(m) for m in meses])].pivot(index="account_id", columns="mes", values=["n_mensajes", "n_chats"])
d = cur[["account_id", "plan", "segmento", "industria", "pais", "days_tenure", "mrr_usd"]].copy()
for m, t in zip(meses, tags):
    d["msg_" + t] = d.account_id.map(wide[("n_mensajes", str(m))])
for m, t in zip(meses, tags):
    d["chats_" + t] = d.account_id.map(wide[("n_chats", str(m))])
m0, m1, m2, m3 = [d["msg_" + t] for t in tags]
d["cambio_pct"] = np.where(m2 > 0, (m3 - m2) / m2 * 100, np.nan)
r01 = (m2 > 0) & (m3 <= 0.5 * m2)
r02 = (m1 < m0) & (m2 < m1) & (m3 < m2) & ~r01
d["regla"] = np.where(r01, "R-01", np.where(r02, "R-02", "—"))

k = K.copy(); k["f"] = pd.to_datetime(k.fecha_utc).dt.tz_localize(None)
kam = set(k[(k.f > CORTE - pd.Timedelta(days=14)) & (k.f <= CORTE + pd.Timedelta(hours=23, minutes=59, seconds=59))].account_id)
flag = d.regla.isin(["R-01", "R-02"])
mrr0, en_kam, sin_base = flag & (d.mrr_usd == 0), flag & d.account_id.isin(kam), d.cambio_pct.isna()
d["eligibility_status"] = np.select([mrr0, en_kam, flag, sin_base],
                                    ["REVIEW_REQUIRED", "ALREADY_IN_PROGRESS", "ELIGIBLE", "REVIEW_REQUIRED"], "NOT_APPLICABLE")
d["motivo"] = np.select(
    [mrr0, en_kam, d.regla == "R-01", d.regla == "R-02", sin_base],
    ["MRR 0: el cliente paga por otro workspace; revisar cuenta principal.",
     "Toque KAM reciente (15 días); no duplicar.",
     "Caída de mensajes ≥50% frente al mes previo; revisión de CS en ≤15 días.",
     "Tres caídas consecutivas (umbral candidato; evidencia exploratoria respalda dos).",
     "Uso previo en cero; no se imputa. Revisar."], "Sin señal de caída de uso.")
e = d[d.eligibility_status == "ELIGIBLE"].assign(_o=lambda x: (x.regla != "R-01").astype(int))
e = e.sort_values(["_o", "mrr_usd", "account_id"], ascending=[True, False, True])
d["r05_rank"] = d.account_id.map(dict(zip(e.account_id, range(1, len(e) + 1)))).astype(float)
d["plazo"] = np.where(d.regla == "R-01", (CORTE + pd.Timedelta(days=15)).strftime("%Y-%m-%d"), None)
resp = k[k.f <= CORTE + pd.Timedelta(days=1)].sort_values("f").groupby("account_id").responsable_id.last()
d["responsable"] = d.account_id.map(resp).fillna("Sin asignar")

base = p[(p.cut >= p.alta) & (p.baja.isna() | (p.baja > p.cut)) & p.estado_en_mes.isin(["activa", "reactivada"])].copy()
base = base[~((base.estado_en_mes == "reactivada") & base.baja.notna())]
train = base[base.cut.between("2026-05-31", "2026-07-31")]
test = base[base.cut.isin(pd.to_datetime(["2026-08-31", "2026-09-30"]))]
prep = ColumnTransformer([
    ("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), NUM),
    ("cat", Pipeline([("impute", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), CAT)])
model = Pipeline([("prep", prep), ("lr", LogisticRegression(max_iter=2000))]).fit(train[NUM + CAT], train.y)
pred_test = model.predict_proba(test[NUM + CAT])[:, 1]
score = p[p.cut == CORTE].set_index("account_id").loc[d.account_id]
d["churn_probability"] = model.predict_proba(score[NUM + CAT])[:, 1]
d["prob_status"] = "baseline preliminar"
d["en_morosidad"] = d.account_id.map(cur.set_index("account_id").en_morosidad)
d["cutoff_date"] = CORTE.strftime("%Y-%m-%d")
d["model_version"] = "HO8-baseline-LR (entrenado may-jul, probado ago-sep)"
d = d.sort_values(["r05_rank", "account_id"], na_position="last")
d.to_csv(OUT / f"cuentas_corte_{CORTE:%Y-%m-%d}.csv", index=False)

# ---------- evidencia (definiciones del HO8) ----------
p["eligible"] = (p.estado_en_mes == "activa") & (p.alta <= p.cut) & (p.baja.isna() | (p.baja > p.cut))
p["prev_cut"] = p.groupby("account_id").cut.shift()
p["prev_eligible"] = p.groupby("account_id").eligible.shift()
p["drop"] = (p.n_mensajes <= .5 * p.prev) & (p.prev > 0)
p["comparable"] = (p.prev > 0) & (p.prev_eligible == True) & (p.prev_cut.dt.to_period("M") == p.cut.dt.to_period("M") - 1)
ultimo_con_resultado = CORTE - pd.offsets.MonthEnd(1)
b = p[p.eligible & (p.cut <= ultimo_con_resultado) & p.comparable].copy()
b["drop_i"], b["tenure"], b["period"] = b["drop"].astype(int), b.meses_desde_inicio, b.mes
fit = smf.logit("y ~ drop_i + C(plan) + tenure + C(period)", data=b).fit(
    disp=False, cov_type="cluster", cov_kwds={"groups": b.account_id})
mes = b.groupby(["mes", "drop"]).y.agg(bajas="sum", n="count").reset_index().rename(columns={"drop": "caida"})
mes["tasa_pct"] = mes.bajas / mes.n * 100
mes.to_csv(OUT / f"evidencia_mensual_{CORTE:%Y-%m-%d}.csv", index=False)

s = p[(p.cut == ultimo_con_resultado) & p.eligible].merge(
    p[p.cut == CORTE][["account_id", "estado_en_mes", "mrr_usd"]], on="account_id", how="left", suffixes=("_0", "_1"))
s["lost"] = s.baja.notna() & (s.baja <= CORTE)
ss = s[s.lost | s.estado_en_mes_1.eq("activa")]
m = ss[(ss.mrr_usd_0 > 0) & (ss.lost | ss.mrr_usd_1.notna())].copy()
m["end"] = np.where(m.lost, 0, m.mrr_usd_1)
met = {
    "corte": f"{CORTE:%Y-%m-%d}",
    "evidencia_total": {str(bool(f)): {"bajas": int(g.y.sum()), "n": int(len(g)), "tasa": float(g.y.mean())}
                        for f, g in b.groupby("drop")},
    "evidencia_periodo": "cortes de abril a septiembre de 2026; cuentas activas comparables mes contra mes",
    "odds_ratio": [float(np.exp(fit.params.drop_i)), *np.exp(fit.conf_int().loc["drop_i"]).tolist()],
    "modelo": {"entrenamiento": "los cortes de mayo a julio", "prueba": "agosto y septiembre",
               "train_n": int(len(train)), "train_eventos": int(train.y.sum()),
               "test_n": int(len(test)), "test_eventos": int(test.y.sum()),
               "roc_auc": float(roc_auc_score(test.y, pred_test)), "pr_auc": float(average_precision_score(test.y, pred_test)),
               "brier": float(brier_score_loss(test.y, pred_test)), "prevalencia": float(test.y.mean()),
               "matriz_umbral_10": confusion_matrix(test.y, pred_test >= .1).tolist()},
    "linea_base": {"cuentas": int(len(ss)), "bajas": int(ss.lost.sum()), "retencion_cuentas": float(1 - ss.lost.mean()),
                   "mrr_inicial": float(m.mrr_usd_0.sum()), "mrr_retenido": float(np.minimum(m.mrr_usd_0, m.end).sum()),
                   "mrr_con_aumentos": float(m.end.sum()), "mrr_perdido": float(m.loc[m.lost, "mrr_usd_0"].sum()),
                   "grr": float(np.minimum(m.mrr_usd_0, m.end).sum() / m.mrr_usd_0.sum()),
                   "nrr": float(m.end.sum() / m.mrr_usd_0.sum())},
}
(OUT / f"metricas_{CORTE:%Y-%m-%d}.json").write_text(json.dumps(met, ensure_ascii=False, indent=1), encoding="utf-8")
print(d.eligibility_status.value_counts().to_dict(), d.regla.value_counts().to_dict())
