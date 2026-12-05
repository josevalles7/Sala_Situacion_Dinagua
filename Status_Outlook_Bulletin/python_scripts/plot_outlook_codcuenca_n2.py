
import os
import argparse
from pathlib import Path
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import seaborn as sns
from scipy.stats import mstats

sns.set()


# Ruta para notebooks
# BASE_DIR = Path("..").resolve()
# Ruta para bat files
BASE_DIR = Path(__file__).resolve().parent.parent

PATH_CUENCA_N3 = BASE_DIR / "waterbalance/balance_hidrico_regional/output_modelo/cuenca_nivel3.csv"
PATH_OUT_PNG = BASE_DIR / "waterbalance/output_png"


# ---------------------------------------------------------
# 1. CONFIGURACIÓN Y PARÁMETROS
# ---------------------------------------------------------
MESES_ES = {
    1: "ENE", 2: "FEB", 3: "MAR", 4: "ABR", 5: "MAY", 6: "JUN",
    7: "JUL", 8: "AGO", 9: "SEP", 10: "OCT", 11: "NOV", 12: "DIC"
}

# Descomentar para ejecución por línea de comandos:
parser = argparse.ArgumentParser(prog='calculate_hydrological_status', description='Plot ESP outlook')
parser.add_argument('codcuenca_n2')
parser.add_argument('end_date')
parser.add_argument('forecast_folder')
args = parser.parse_args()
"""
args = argparse.Namespace(
    codcuenca_n2="60",
    end_date="2026-11-01",
    forecast_folder="D:/Documentos/MATLAB/Modelación Temez DINAGUA/BH/Calculos/ecmwf_caudal",
)
"""
codcuenca_n2 = int(args.codcuenca_n2)
end_date = pd.to_datetime(args.end_date)
start_date = end_date - pd.DateOffset(months=9)

folder_path = (BASE_DIR / args.forecast_folder.strip(' "\'')).resolve()
file_list = sorted(folder_path.glob("*.csv"))

if not file_list:
    raise FileNotFoundError(f"[ERROR] No se encontraron archivos .csv en la ruta: {folder_path}")


# ---------------------------------------------------------
# 2. FUNCIONES AUXILIARES DE CÁLCULO Y GRAFICACIÓN
# ---------------------------------------------------------
def group_quantiles_mstats(series, probs=(0.10, 0.25, 0.50, 0.75, 0.90), alphap=0.4, betap=0.4):
    """Calcula cuantiles de Cunnane para una serie."""
    q = mstats.mquantiles(series.dropna().values, probs, alphap=alphap, betap=betap)
    return pd.Series(q, index=probs)


def asignar_status(serie_caudal, p10, p25, p75, p90):
    """Clasifica el caudal en estados hidrológicos del 1 (Bajo) al 5 (Alto)."""
    condiciones = [
        serie_caudal <= p10,
        (serie_caudal > p10) & (serie_caudal <= p25),
        (serie_caudal > p25) & (serie_caudal <= p75),
        (serie_caudal > p75) & (serie_caudal <= p90),
        serie_caudal > p90,
    ]
    return np.select(condiciones, [1, 2, 3, 4, 5], default=np.nan)


def formatear_mes_anio(serie_fechas):
    """Convierte una Serie de fechas a formato 'MES-AÑO' en español (ej. MAR-2026)."""
    return serie_fechas.dt.month.map(MESES_ES) + "-" + serie_fechas.dt.year.astype(str)


def dibujar_bandas_hidrologicas(ax, x_vals, df_stats, y_max):
    """Dibuja las 5 bandas de estado hidrológico y devuelve sus handles para leyenda."""
    h1 = ax.fill_between(x_vals, 0, df_stats["10th_percentile"], color="#CD233F", alpha=0.3, label="Bajo")
    h2 = ax.fill_between(x_vals, df_stats["10th_percentile"], df_stats["25th_percentile"], color="#FFA885", alpha=0.3, label="Inferior a lo normal")
    h3 = ax.fill_between(x_vals, df_stats["25th_percentile"], df_stats["75th_percentile"], color="#E7E2BC", alpha=0.3, label="Normal")
    h4 = ax.fill_between(x_vals, df_stats["75th_percentile"], df_stats["90th_percentile"], color="#8ECEEE", alpha=0.3, label="Superior a lo normal")
    h5 = ax.fill_between(x_vals, df_stats["90th_percentile"], max(y_max, 3000), color="#2C7DCD", alpha=0.3, label="Alto")
    return [h1, h2, h3, h4, h5]


def estandarizar_ejes_fecha(ax, titulo, x_limits, ylabel="Caudal (m$^3$/s)", xlabel="Mes-Año", y_max=None):
    """Aplica tipografía, formato de fecha MES-AÑO (horizontal) y elimina márgenes grises laterales."""
    ax.set_xlim(x_limits[0], x_limits[1])
    if y_max is not None:
        ax.set_ylim(0, y_max)
    ax.set_title(titulo, fontsize=18, pad=14)
    ax.set_xlabel(xlabel, fontsize=16)
    ax.set_ylabel(ylabel, fontsize=16)
    ax.tick_params(axis="y", labelsize=13)
    ax.tick_params(axis="x", labelsize=11.5)
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=1))
    ax.xaxis.set_major_formatter(
        plt.FuncFormatter(lambda x, pos: f"{MESES_ES[mdates.num2date(x).month]}-{mdates.num2date(x).year}")
    )
    plt.setp(ax.get_xticklabels(), rotation=0)


def leyenda_blanca(ax, **kwargs):
    """Crea una leyenda con fondo blanco sólido y tipografía estandarizada."""
    defaults = dict(
        facecolor="white",
        edgecolor="#CCCCCC",
        framealpha=1.0,
        fancybox=True,
        fontsize=13,
        title_fontproperties={"weight": "bold", "size": 14},
    )
    defaults.update(kwargs)
    return ax.legend(**defaults)


# ---------------------------------------------------------
# 3. LECTURA Y PROCESAMIENTO DE DATOS
# ---------------------------------------------------------
prefix = str(codcuenca_n2)
basin_level3 = pd.read_csv(PATH_CUENCA_N3, usecols=lambda col: col.startswith(prefix))
areas_m2 = basin_level3.values * 1000.0

folder_path = (BASE_DIR / args.forecast_folder).resolve()
file_list = sorted(folder_path.glob("*.csv"))

df_list = []
aggregate_discharge = None

for idx, file_path in enumerate(file_list):
    year_analogue = file_path.stem[-4:]
    df = pd.read_csv(file_path, usecols=lambda col: col.startswith((prefix, "-1")))
    df = df.rename(columns={"-1": "year", "-1.1": "month"})
    df["date"] = pd.to_datetime(dict(year=df["year"], month=df["month"], day=1))
    df = df.set_index("date")

    cols_sub = [c for c in df.columns if c not in ("year", "month")]
    segundos_mes = df.index.days_in_month.values[:, None] * 86400.0
    caudal_total = ((df[cols_sub].values * areas_m2) / segundos_mes).sum(axis=1)

    agg = pd.DataFrame(
        {
            "year": df["year"].values,
            "month": df["month"].values,
            "discharge": caudal_total,
            "year_analogue": year_analogue,
            "group": idx,
        },
        index=df.index,
    )
    """ 
    df_list.append(agg.iloc[-7:])
    if aggregate_discharge is None:
        aggregate_discharge = agg.iloc[:-6]
    """
    df_list.append(agg.loc[end_date:])  # Incluye end_date (t0) + todo el pronóstico
    if aggregate_discharge is None:
        aggregate_discharge = agg.loc[:end_date]  # Todo el histórico hasta end_date inclusive

concat_df = pd.concat(df_list).reset_index()


# ---------------------------------------------------------
# 4. CLIMATOLOGÍA HISTÓRICA (1981-2010) Y CLASIFICACIÓN
# ---------------------------------------------------------
clim_hist = aggregate_discharge.loc[
    (aggregate_discharge["year"] >= 1981) & (aggregate_discharge["year"] <= 2010)
]

pivoted_percentiles = (
    clim_hist.groupby("month")["discharge"]
    .apply(lambda s: group_quantiles_mstats(s, [0.10, 0.25, 0.75, 0.90]))
    .unstack()
    .rename(
        columns={
            0.10: "10th_percentile",
            0.25: "25th_percentile",
            0.75: "75th_percentile",
            0.90: "90th_percentile",
        }
    )
)

# Datos observados para graficar + asignación vectorizada de percentiles y Status
discharge_plot = aggregate_discharge.loc[start_date:end_date].reset_index()
discharge_plot = discharge_plot.merge(pivoted_percentiles, on="month", how="left")
discharge_plot["minimum"] = discharge_plot["10th_percentile"]
discharge_plot["Status"] = asignar_status(
    discharge_plot["discharge"],
    discharge_plot["10th_percentile"],
    discharge_plot["25th_percentile"],
    discharge_plot["75th_percentile"],
    discharge_plot["90th_percentile"],
)

# Bandas climatológicas para todo el horizonte (histórico + pronóstico)
df_stats = pd.DataFrame(
    {"date": pd.date_range(start=discharge_plot["date"].min(), end=concat_df["date"].max(), freq="MS")}
)
df_stats["month"] = df_stats["date"].dt.month
df_stats = df_stats.merge(pivoted_percentiles, on="month", how="left")

# Rango exacto del eje X para eliminar márgenes grises laterales
rango_x = (df_stats["date"].min(), df_stats["date"].max())

# Estadísticos del ensamble por fecha de pronóstico
stats_fcst = (
    concat_df.groupby("date")["discharge"]
    .apply(lambda s: group_quantiles_mstats(s, [0.10, 0.25, 0.50, 0.75, 0.90]))
    .unstack()
    .rename(columns={0.10: "q10", 0.25: "q25", 0.50: "q50", 0.75: "q75", 0.90: "q90"})
    .reset_index()
)

# Límite superior común del eje Y
discharge_max_plot = max(concat_df["discharge"].max(), discharge_plot["discharge"].max())
discharge_max_plot = np.ceil(discharge_max_plot / 100.0) * 100.0


# ---------------------------------------------------------
# 5. GRÁFICA 1: BOXPLOT DE PRONÓSTICO (CON CUNNANE)
# ---------------------------------------------------------
concat_df_pron = concat_df[concat_df["date"] > end_date].copy()
begin = discharge_plot["date"].min()

discharge_plot["linepos"] = (discharge_plot["date"] - begin).dt.days
concat_df_pron["boxpos"] = (concat_df_pron["date"] - begin).dt.days
df_stats["linepos"] = (df_stats["date"] - begin).dt.days

# Filtrar estadísticos de Cunnane solo al horizonte de pronóstico (> end_date)
stats_fcst_pron = stats_fcst[stats_fcst["date"] > end_date].copy()
stats_fcst_pron["boxpos"] = (stats_fcst_pron["date"] - begin).dt.days

# Calcular extremos (min y max) del ensamble por fecha para los bigotes
extremos_pron = (
    concat_df_pron.groupby("date")["discharge"]
    .agg(whislo="min", whishi="max")
    .reset_index()
)
stats_fcst_pron = stats_fcst_pron.merge(extremos_pron, on="date", how="left")

# Construir estructura de cajas usando exactamente los cuantiles de Cunnane
bxp_stats = []
for _, row in stats_fcst_pron.iterrows():
    bxp_stats.append(
        {
            "med": row["q50"],
            "q1": row["q25"],
            "q3": row["q75"],
            "whislo": row["q10"],  # Cambia a row["q10"] si prefieres bigotes en P10-P90
            "whishi": row["q90"],  # Cambia a row["q90"] si prefieres bigotes en P10-P90
        }
    )

# Definir límites horizontales exactos (primer punto - 2 días, última caja + 8 días)
x_min_box = discharge_plot["linepos"].min() - 2
x_max_box = stats_fcst_pron["boxpos"].max() + 8

# Extender las bandas climatológicas a ambos bordes para eliminar franjas grises
df_stats_box = df_stats.copy()

primera_fila = df_stats_box.iloc[[0]].copy()
primera_fila["linepos"] = x_min_box

ultima_fila = df_stats_box.iloc[[-1]].copy()
ultima_fila["linepos"] = x_max_box

df_stats_box = pd.concat([primera_fila, df_stats_box, ultima_fila], ignore_index=True)

# Crear figura y graficar boxplot personalizado con Cunnane
fig1, ax1 = plt.subplots(figsize=(20, 7))
ax1.bxp(
    bxp_stats,
    positions=stats_fcst_pron["boxpos"].values,
    widths=15,
    showfliers=False,
    patch_artist=True,
    boxprops=dict(facecolor="white", edgecolor="#111111", linewidth=1.5, zorder=3),
    medianprops=dict(color="#111111", linewidth=2, zorder=4),
    whiskerprops=dict(color="#111111", linewidth=1.5, zorder=3),
    capprops=dict(color="#111111", linewidth=1.5, zorder=3),
)

# Graficar serie observada
ax1.plot(
    discharge_plot["linepos"],
    discharge_plot["discharge"],
    label="_nolegend_",
    color="black",
    linewidth=2,
    marker="o",
    mfc="white",
    mec="k",
    zorder=4,
)

# Dibujar bandas de estado hidrológico extendidas
dibujar_bandas_hidrologicas(ax1, df_stats_box["linepos"], df_stats_box, discharge_max_plot)

# Configuración de ejes y etiquetas
ax1.set_xlim(x_min_box, x_max_box)
ax1.set_ylim(0, discharge_max_plot)

fechas_unicas = pd.concat([discharge_plot["date"], stats_fcst_pron["date"]]).drop_duplicates().sort_values()
ax1.set_xticks((fechas_unicas - begin).dt.days)
ax1.set_xticklabels(formatear_mes_anio(fechas_unicas), fontsize=11.5, rotation=0)
ax1.tick_params(axis="y", labelsize=13)

ax1.set_xlabel("Mes-Año", fontsize=16)
ax1.set_ylabel("Caudal (m$^3$/s)", fontsize=16)
ax1.set_title(f"Pronóstico hidrológico para los próximos 6 meses en la subcuenca: {codcuenca_n2}", fontsize=18, pad=14)
leyenda_blanca(ax1, loc="upper left", title="Estado Hidrológico")
plt.savefig(PATH_OUT_PNG / "01_boxplot_outlook.png", dpi=300, bbox_inches="tight")
# plt.show()


# ---------------------------------------------------------
# 6. GRÁFICA 2: PERCENTILES DEL PRONÓSTICO
# ---------------------------------------------------------
fig2, ax2 = plt.subplots(figsize=(20, 7))

# Serie observada
ax2.plot(
    discharge_plot["date"],
    discharge_plot["discharge"],
    color="black",
    linewidth=2,
    marker="o",
    mfc="white",
    mec="k",
    label="_nolegend_",
)

# 1. Bandas de Estado Hidrológico (guardamos sus handles para la leyenda izquierda)
band_handles = dibujar_bandas_hidrologicas(ax2, df_stats["date"], df_stats, discharge_max_plot)

# 2. Curvas de percentiles (guardamos sus handles para la leyenda derecha)
percentile_handles = []
curvas_perc = [
    ("q10", "red", "P10"),
    ("q25", "orange", "P25"),
    ("q50", "blue", "P50"),
    ("q75", "gray", "P75"),
    ("q90", "black", "P90"),
]

for col, color, etiqueta in curvas_perc:
    line, = ax2.plot(
        stats_fcst["date"],
        stats_fcst[col],
        color=color,
        linestyle="--",
        linewidth=2,
        label=etiqueta,
    )
    percentile_handles.append(line)

# Línea vertical de fecha actual (opcionalmente la incluimos en la leyenda derecha)
# line_now = ax2.axvline(x=end_date, color="r", label="Actual", linestyle=":", linewidth=2)
# percentile_handles.append(line_now)

estandarizar_ejes_fecha(
    ax2,
    titulo=f"Pronóstico hidrológico (percentiles) para los próximos 6 meses en la subcuenca: {codcuenca_n2}",
    x_limits=rango_x,
    y_max=discharge_max_plot,
)

# 3. Crear ambas leyendas con fondo blanco sólido
legend1 = leyenda_blanca(ax2, handles=band_handles, loc="upper left", title="Estado Hidrológico")
leyenda_blanca(ax2, handles=percentile_handles, loc="upper right", title="Percentiles")

# Volver a añadir la primera leyenda para que Matplotlib no la sobrescriba
ax2.add_artist(legend1)

plt.savefig(PATH_OUT_PNG / "02_percentile_outlook.png", dpi=300, bbox_inches="tight")
# plt.show()


# ---------------------------------------------------------
# 7. GRÁFICA 3: SPAGHETTI DE MIEMBROS DEL ENSAMBLE
# ---------------------------------------------------------
fig3, ax3 = plt.subplots(figsize=(20, 7))
for _, data in concat_df.groupby("group"):
    ax3.plot(data["date"], data["discharge"], color="gray", linewidth=1.2, alpha=0.7, marker="o", mfc="white", mec="k", label="_nolegend_")

ax3.plot(discharge_plot["date"], discharge_plot["discharge"], color="black", linewidth=2.5, marker="o", mfc="white", mec="k", label="Observado", zorder=4)
dibujar_bandas_hidrologicas(ax3, df_stats["date"], df_stats, discharge_max_plot)

# Incluir linea divisoria entre datos observados y pronóstico
# ax3.axvline(x=end_date, color="r", label="Actual", linestyle=":", linewidth=2)
estandarizar_ejes_fecha(
    ax3,
    titulo=f"Pronóstico hidrológico (ensambles) para los próximos 6 meses en la subcuenca: {codcuenca_n2}",
    x_limits=rango_x,
    y_max=discharge_max_plot,
)
leyenda_blanca(ax3, loc="upper left", title="Estado Hidrológico")
plt.savefig(PATH_OUT_PNG / "03_spaguetti_outlook.png", dpi=300, bbox_inches="tight")
# plt.show()


# ---------------------------------------------------------
# 8. CÁLCULO DE PROBABILIDADES Y GRÁFICA 4: BARRAS APILADAS
# ---------------------------------------------------------

MOSTRAR_ETIQUETAS_BARRAS = True  # True para mostrar porcentajes, False para ocultarlos


df_eval = concat_df_pron.merge(pivoted_percentiles, on="month", how="left")
df_eval["status"] = asignar_status(
    df_eval["discharge"],
    df_eval["10th_percentile"],
    df_eval["25th_percentile"],
    df_eval["75th_percentile"],
    df_eval["90th_percentile"],
)

df_probabilidades = (
    df_eval.groupby(["date", "status"])
    .size()
    .unstack(fill_value=0)
    .reindex(columns=[1, 2, 3, 4, 5], fill_value=0)
)
df_probabilidades = df_probabilidades.div(df_probabilidades.sum(axis=1), axis=0)
df_probabilidades.columns = [f"status_{c}" for c in df_probabilidades.columns]
df_probabilidades = df_probabilidades.reset_index()

# Unir histórico (100% en su Status) + pronóstico (0 a 100%)
df_hist_bar = discharge_plot[["date", "Status"]].copy()
for s in [1, 2, 3, 4, 5]:
    df_hist_bar[f"status_{s}"] = (df_hist_bar["Status"] == s).astype(float) * 100.0
df_hist_bar = df_hist_bar.drop(columns=["Status"])

df_fore_bar = df_probabilidades.copy()
cols_status = [f"status_{s}" for s in [1, 2, 3, 4, 5]]
df_fore_bar[cols_status] *= 100.0

df_barras = pd.concat([df_hist_bar, df_fore_bar], ignore_index=True).sort_values("date").reset_index(drop=True)
df_barras["label_x"] = formatear_mes_anio(df_barras["date"])

# (columna, etiqueta, color_barra, color_texto)
config_barras = [
    ("status_1", "Bajo", "#CD233F", "white"),
    ("status_2", "Inferior a lo normal", "#FFA885", "#111111"),
    ("status_3", "Normal", "#E7E2BC", "#111111"),
    ("status_4", "Superior a lo normal", "#8ECEEE", "#111111"),
    ("status_5", "Alto", "#2C7DCD", "white"),
]

fig4, ax4 = plt.subplots(figsize=(20, 7))
x_bar = np.arange(len(df_barras))
bottom = np.zeros(len(df_barras))

for col, etiqueta, color, text_color in config_barras:
    valores = df_barras[col].values
    bars = ax4.bar(x_bar, valores, bottom=bottom, width=0.72, color=color, label=etiqueta, edgecolor="none", zorder=3)
    # Etiquetar solo segmentos >= 5% con 0 decimales y mostrarlo en todas las barras 
    # etiquetas_seg = [f"{v:.0f}%" if v >= 5 else "" for v in valores]
    # Mostrar el valor de barras solo en pronosticos
    etiquetas_seg = [f"{v:.0f}%" if (v >= 5 and i >= len(df_hist_bar)) else "" for i, v in enumerate(valores)]
    if MOSTRAR_ETIQUETAS_BARRAS:
        etiquetas_seg = [f"{v:.0f}%" if (v >= 5 and i >= len(df_hist_bar)) else "" for i, v in enumerate(valores)]
        ax4.bar_label(
            bars,
            labels=etiquetas_seg,
            label_type="center",
            color=text_color,
            fontsize=10,
            fontweight="bold",
            zorder=4,
        )
    bottom += valores

ax4.set_ylim(0, 100)
ax4.set_xlim(-0.38, len(df_barras) - 1 + 0.38)
ax4.set_yticks([0, 20, 40, 60, 80, 100])
ax4.tick_params(axis="y", labelsize=13)
ax4.set_ylabel("Probabilidad (%)", fontsize=16)
ax4.set_title(
    f"Estado Hidrológico y Perspectiva para los próximos 6 meses en la subcuenca: {codcuenca_n2}",
    fontsize=18,
    pad=46,
)
ax4.yaxis.grid(True, linestyle="-", alpha=0.5, color="white", zorder=0)
ax4.spines["top"].set_visible(False)
ax4.spines["right"].set_visible(False)

t0_label = f"{MESES_ES[end_date.month]}-{end_date.year}"
idx_t0 = df_barras.index[df_barras["label_x"] == t0_label].tolist()

xticks_pos = [i for i, lab in enumerate(df_barras["label_x"]) if not (idx_t0 and i == idx_t0[0])]
xticks_lab = [lab for i, lab in enumerate(df_barras["label_x"]) if not (idx_t0 and i == idx_t0[0])]
ax4.set_xticks(xticks_pos)
ax4.set_xticklabels(xticks_lab, fontsize=11.5, rotation=0)

if idx_t0:
    pos_t0 = idx_t0[0]
    ax4.annotate(
        t0_label,
        xy=(pos_t0, 0),
        xytext=(pos_t0, -9),
        ha="center",
        va="top",
        fontsize=11.5,
        fontweight="bold",
        arrowprops=dict(arrowstyle="->", color="#333333", lw=1.6),
        annotation_clip=False,
    )

ax4.set_xlabel("Estado -------------------------------------------> Perspectiva", fontsize=16, labelpad=30)
leyenda_blanca(ax4, loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=5)
plt.tight_layout()
plt.savefig(PATH_OUT_PNG / "11_bars_status_outlook.png", dpi=300, bbox_inches="tight")
# plt.show()


# ---------------------------------------------------------
# 8.a CÁLCULO DE PROBABILIDADES Y GRÁFICA 4a: BARRAS APILADAS (3 CATEGORÍAS)
# ---------------------------------------------------------
def asignar_status_3cat(serie_caudal, p25, p75):
    """Clasifica el caudal en 3 estados hidrológicos: 1 (Bajo), 2 (Normal), 3 (Alto)."""
    condiciones = [
        serie_caudal <= p25,
        (serie_caudal > p25) & (serie_caudal <= p75),
        serie_caudal > p75,
    ]
    return np.select(condiciones, [1, 2, 3], default=np.nan)


# 1. Clasificación del pronóstico (3 categorías)
df_eval_3cat = concat_df_pron.merge(pivoted_percentiles[["25th_percentile", "75th_percentile"]], on="month", how="left")
df_eval_3cat["status_3"] = asignar_status_3cat(
    df_eval_3cat["discharge"],
    df_eval_3cat["25th_percentile"],
    df_eval_3cat["75th_percentile"],
)

df_prob_3cat = (
    df_eval_3cat.groupby(["date", "status_3"])
    .size()
    .unstack(fill_value=0)
    .reindex(columns=[1, 2, 3], fill_value=0)
)
df_prob_3cat = df_prob_3cat.div(df_prob_3cat.sum(axis=1), axis=0) * 100.0
df_prob_3cat.columns = [f"status_{c}" for c in df_prob_3cat.columns]
df_prob_3cat = df_prob_3cat.reset_index()

# 2. Clasificación del histórico observado (100% en su categoría correspondiente)
status_hist_3 = asignar_status_3cat(
    discharge_plot["discharge"],
    discharge_plot["25th_percentile"],
    discharge_plot["75th_percentile"],
)

df_hist_bar_3 = pd.DataFrame({"date": discharge_plot["date"]})
for s in [1, 2, 3]:
    df_hist_bar_3[f"status_{s}"] = (status_hist_3 == s).astype(float) * 100.0

# 3. Unir histórico + pronóstico
df_barras_3 = (
    pd.concat([df_hist_bar_3, df_prob_3cat], ignore_index=True)
    .sort_values("date")
    .reset_index(drop=True)
)
df_barras_3["label_x"] = formatear_mes_anio(df_barras_3["date"])

# (columna, etiqueta, color_barra, color_texto)
config_barras_3 = [
    ("status_1", "Bajo (< P25)", "#CD233F", "white"),
    ("status_2", "Normal (P25 - P75)", "#E7E2BC", "#111111"),
    ("status_3", "Alto (> P75)", "#2C7DCD", "white"),
]

# 4. Graficación
fig4a, ax4a = plt.subplots(figsize=(20, 7))
x_bar_3 = np.arange(len(df_barras_3))
bottom_3 = np.zeros(len(df_barras_3))

for col, etiqueta, color, text_color in config_barras_3:
    valores = df_barras_3[col].values
    bars = ax4a.bar(x_bar_3, valores, bottom=bottom_3, width=0.72, color=color, label=etiqueta, edgecolor="none", zorder=3)
    # Mostrar el valor en todas las barras
    # etiquetas_seg = [f"{v:.0f}%" if v >= 5 else "" for v in valores]
    # Mostrar el valor de barras solo en pronosticos
    etiquetas_seg = [f"{v:.0f}%" if (v >= 5 and i >= len(df_hist_bar_3)) else "" for i, v in enumerate(valores)]
    if MOSTRAR_ETIQUETAS_BARRAS:
        etiquetas_seg = [f"{v:.0f}%" if (v >= 5 and i >= len(df_hist_bar_3)) else "" for i, v in enumerate(valores)]
        ax4a.bar_label(
            bars,
            labels=etiquetas_seg,
            label_type="center",
            color=text_color,
            fontsize=10,
            fontweight="bold",
            zorder=4,
        )
    bottom_3 += valores

ax4a.set_ylim(0, 100)
ax4a.set_xlim(-0.38, len(df_barras_3) - 1 + 0.38)
ax4a.set_yticks([0, 20, 40, 60, 80, 100])
ax4a.tick_params(axis="y", labelsize=13)
ax4a.set_ylabel("Probabilidad (%)", fontsize=16)
ax4a.set_title(
    f"Estado Hidrológico y Perspectiva para los próximos 6 meses en la subcuenca: {codcuenca_n2}",
    fontsize=18,
    pad=46,
)
ax4a.yaxis.grid(True, linestyle="-", alpha=0.5, color="white", zorder=0)
ax4a.spines["top"].set_visible(False)
ax4a.spines["right"].set_visible(False)

t0_label = f"{MESES_ES[end_date.month]}-{end_date.year}"
idx_t0 = df_barras_3.index[df_barras_3["label_x"] == t0_label].tolist()

xticks_pos = [i for i, lab in enumerate(df_barras_3["label_x"]) if not (idx_t0 and i == idx_t0[0])]
xticks_lab = [lab for i, lab in enumerate(df_barras_3["label_x"]) if not (idx_t0 and i == idx_t0[0])]
ax4a.set_xticks(xticks_pos)
ax4a.set_xticklabels(xticks_lab, fontsize=11.5, rotation=0)

if idx_t0:
    pos_t0 = idx_t0[0]
    ax4a.annotate(
        t0_label,
        xy=(pos_t0, 0),
        xytext=(pos_t0, -9),
        ha="center",
        va="top",
        fontsize=11.5,
        fontweight="bold",
        arrowprops=dict(arrowstyle="->", color="#333333", lw=1.6),
        annotation_clip=False,
    )

ax4a.set_xlabel("Estado -------------------------------------------> Perspectiva", fontsize=16, labelpad=30)
leyenda_blanca(ax4a, loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=3)
plt.tight_layout()
plt.savefig(PATH_OUT_PNG / "12_bars_status_3cat_outlook.png", dpi=300, bbox_inches="tight")
# plt.show()


# ---------------------------------------------------------
# 9. GRÁFICA 5: AÑOS ANÁLOGOS SELECCIONADOS
# ---------------------------------------------------------
selected_years = [1982, 1991, 1997, 2015, 2023]
concat_df["year_analogue"] = concat_df["year_analogue"].astype(int)
filtered_concat_df = concat_df[concat_df["year_analogue"].isin(selected_years)]

fig5, ax5 = plt.subplots(figsize=(20, 7))
analogue_handles = []

ax5.plot(discharge_plot["date"], discharge_plot["discharge"], color="black", linewidth=2, marker="o", mfc="white", mec="k", label="_nolegend_")

for _, data in filtered_concat_df.groupby("group"):
    year_str = str(data["year_analogue"].iloc[0])
    line, = ax5.plot(data["date"], data["discharge"], linestyle="-", linewidth=3, marker="o", mfc="white", mec="k", label=year_str)
    ax5.text(
        data["date"].iloc[-1],
        data["discharge"].iloc[-1],
        f" {year_str}",
        fontsize=11,
        fontweight="bold",
        va="bottom",
        ha="right",  # Alineado hacia adentro para que no se corte en el borde derecho sin margen
    )
    analogue_handles.append(line)

band_handles = dibujar_bandas_hidrologicas(ax5, df_stats["date"], df_stats, discharge_max_plot)
# Apagar o encender linea divisoria entre pronostico y simulaciones
# ax5.axvline(x=end_date, color="r", linestyle=":", linewidth=2)

estandarizar_ejes_fecha(
    ax5,
    titulo=f"Pronóstico condicional (años análogos) en la subcuenca: {codcuenca_n2}",
    x_limits=rango_x,
    y_max=discharge_max_plot,
)

legend1 = leyenda_blanca(ax5, handles=band_handles, loc="upper left", title="Estado Hidrológico")
leyenda_blanca(ax5, handles=analogue_handles, loc="upper right", title="Años Análogos")
ax5.add_artist(legend1)

plt.savefig(PATH_OUT_PNG / "04_conditional_outlook.png", dpi=300, bbox_inches="tight")
#plt.show()


