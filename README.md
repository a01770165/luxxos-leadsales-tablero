# LeadSales · Caída de uso como señal temprana de churn

Equipo 6 Luxxos. Tablero del Churn Engine y Decision Engine del sCRMCIF, hecho en Streamlit. También hay una versión en Dash con los mismos datos.

## Cómo correrlo

Desde la raíz del repositorio, con el entorno virtual activado:

    pip install -r requirements.txt
    streamlit run app/app.py
    python dash/app.py

Streamlit abre en http://localhost:8501 y Dash en http://localhost:8050.

## Cortes de datos

El selector de fecha de corte del tablero tiene dos cortes del paquete v3:

- **31 oct 2026** (abre por defecto): último corte completo. Coincide con la presentación ejecutiva: 184 cuentas con caída de uso ≥50%, 160 con MRR positivo por USD 29,134 al mes, evidencia de 19.04% contra 4.55% de baja a 30 días, razón de momios ajustada 4.83 y modelo con ROC-AUC 0.726.
- **30 sep 2026** (histórico): el corte del prototipo original; lo que pasó en octubre con esas cuentas ya se conoce.

`scripts/generar_corte.py` reproduce los archivos de `datos/` a partir del paquete v3:

    python scripts/generar_corte.py ruta/reto-tec-leadsales-datos-v3.zip 2026-10-31

Capacidad, costos y resultados del piloto son supuestos o están pendientes: el tablero no muestra impacto demostrado.
