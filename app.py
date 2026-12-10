from pathlib import Path
from tempfile import TemporaryDirectory
import geopandas as gpd
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="InMAP Bogotá | Explorador fuente–receptor", layout="wide")
st.title("InMAP Bogotá")
st.caption("TESIS DE MAESTRÍA · PM₂.₅ primario · Escenario base 2018")
st.header("Explorador fuente–receptor")
st.write("Selecciona una celda emisora para estimar dónde y cuánto disminuiría el PM₂.₅ ambiental al reducir sus emisiones.")

@st.cache_data
def load_data(gpkg_bytes, csv_bytes):
    from io import BytesIO
    with TemporaryDirectory() as tmp:
        p = Path(tmp) / "malla.gpkg"
        p.write_bytes(gpkg_bytes)
        g = gpd.read_file(p)
    g = g.loc[g["Bogota"].eq(1)].to_crs(4326).set_index("celda_id")
    s = pd.read_csv(BytesIO(csv_bytes), index_col="celda_id_receptora")
    s.index = s.index.astype(int)
    s.columns = s.columns.astype(int)
    if not (g.index.is_unique and s.index.is_unique and s.columns.is_unique):
        raise ValueError("Hay identificadores duplicados.")
    if set(g.index) != set(s.index) or set(g.index) != set(s.columns):
        raise ValueError("Las celdas urbanas y la matriz no coinciden.")
    s = s.loc[g.index, g.index].astype(float)
    g = g[["PM2_5_E_base_2018", "PM25_base", "pob_sc_bog", "geometry"]].copy()
    if not np.isfinite(s.to_numpy()).all() or (s.to_numpy() < 0).any():
        raise ValueError("La matriz contiene valores inválidos para esta versión.")
    a = g.drop(columns="geometry").to_numpy(float)
    if not np.isfinite(a).all() or (a < 0).any() or g.pob_sc_bog.sum() <= 0:
        raise ValueError("Las variables de la malla no son válidas.")
    return g, s

with st.sidebar:
    st.subheader("Datos de entrada")
    gf = st.file_uploader("Malla de modelación (GPKG)", type=["gpkg"])
    sf = st.file_uploader("Matriz de sensibilidad (CSV)", type=["csv"])
    base = Path(__file__).parent / "data"
    gp = base / "MALLA_VARIABLES.gpkg"
    sp = base / "S_PM25_PM2_5_RED_05.csv"
    gb = gf.getvalue() if gf is not None else (gp.read_bytes() if gp.exists() else None)
    sb = sf.getvalue() if sf is not None else (sp.read_bytes() if sp.exists() else None)
if gb is None or sb is None:
    st.info("Carga MALLA_VARIABLES.gpkg y S_PM25_PM2_5_RED_05.csv en la barra lateral.")
    st.stop()
try:
    g, s = load_data(gb, sb)
except Exception as exc:
    st.error(f"No fue posible validar los archivos: {exc}")
    st.stop()

with st.sidebar:
    st.divider()
    st.subheader("Escenario")
    source = st.selectbox("Celda emisora", sorted(g.index), index=sorted(g.index).index(2590) if 2590 in g.index else 0)
    pct = st.slider("Reducción de emisiones en la fuente (%)", 0, 100, 5)
    metric = st.radio("Variable del mapa", ["Reducción de PM₂.₅", "Sensibilidad por tonelada", "Concentración resultante"])
    st.caption("Solo se modifica la celda seleccionada. Las demás emisiones permanecen constantes.")
    if pct > 5:
        st.warning("Extrapolación lineal de la matriz de referencia del 5%. Interpretar según las pruebas de proporcionalidad.")

e = float(g.loc[source, "PM2_5_E_base_2018"])
x = e * pct / 100
r = g.copy()
r["sensibilidad"] = s[source]
r["reduccion"] = r.sensibilidad * x
r["concentracion"] = r.PM25_base - r.reduccion
r["celda_id"] = r.index.astype(str)
weighted = np.average(r.reduccion, weights=r.pob_sc_bog)
c = st.columns(4)
c[0].metric("Emisión base de la fuente", f"{e:,.2f} t/año")
c[1].metric("Emisiones reducidas", f"{x:,.2f} t/año")
c[2].metric("Máxima reducción receptora", f"{r.reduccion.max():.4f} µg/m³")
c[3].metric("Reducción ponderada por población", f"{weighted:.4f} µg/m³")
st.caption(f"{len(s.columns)} fuentes · {len(s.index)} receptoras · Reducción media no ponderada: {r.reduccion.mean():.4f} µg/m³")
if (r.concentracion < 0).any():
    st.error("La extrapolación produjo concentraciones negativas. No interpretar este escenario como físicamente válido.")

col = {"Reducción de PM₂.₅": "reduccion", "Sensibilidad por tonelada": "sensibilidad", "Concentración resultante": "concentracion"}[metric]
unit = "(µg/m³)/(t/año)" if col == "sensibilidad" else "µg/m³"
scale = "YlOrRd" if col == "concentracion" else "YlGnBu"
geo = r.reset_index(drop=True).__geo_interface__
fig = go.Figure(go.Choroplethmapbox(
    geojson=geo, locations=r.celda_id, featureidkey="properties.celda_id",
    z=r[col], colorscale=scale, zmin=0, zmax=max(float(r[col].max()), 1e-12),
    marker_opacity=0.82, marker_line_width=0.7, marker_line_color="#64748b",
    colorbar=dict(title=unit, thickness=12),
    customdata=np.column_stack([r.sensibilidad, r.reduccion, r.concentracion, r.PM2_5_E_base_2018]),
    hovertemplate="Celda %{location}<br>S: %{customdata[0]:.6f}<br>Reducción: %{customdata[1]:.4f} µg/m³<br>Concentración resultante: %{customdata[2]:.3f} µg/m³<br>Emisión base: %{customdata[3]:.2f} t/año<extra></extra>"
))
geom = r.loc[source, "geometry"]
polygons = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
for k, poly in enumerate(polygons):
    lon, lat = poly.exterior.xy
    fig.add_trace(go.Scattermapbox(lon=list(lon), lat=list(lat), mode="lines",
        line=dict(width=4, color="#e11d48"), name="Celda emisora", showlegend=k == 0, hoverinfo="skip"))
bounds = r.total_bounds
fig.update_layout(mapbox_style="carto-positron",
    mapbox_center=dict(lon=float((bounds[0]+bounds[2])/2), lat=float((bounds[1]+bounds[3])/2)),
    mapbox_zoom=10, height=620, margin=dict(l=0,r=0,t=0,b=0),
    legend=dict(orientation="h", y=0.01, bgcolor="rgba(255,255,255,0.9)"))
left, right = st.columns([2, 1])
with left:
    st.subheader(metric)
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Contorno rojo: fuente seleccionada. Los colores representan exclusivamente las 77 receptoras modeladas; se reescalan para cada escenario.")
with right:
    st.subheader("Receptoras más beneficiadas")
    top = r.sort_values("reduccion", ascending=False).head(10)
    if x > 0:
        chart = go.Figure(go.Bar(x=top.reduccion[::-1], y=["Celda "+v for v in top.celda_id[::-1]],
            orientation="h", marker_color="#147d92", hovertemplate="%{x:.5f} µg/m³<extra></extra>"))
        chart.update_layout(height=340, margin=dict(l=0,r=0,t=0,b=0), xaxis_title="Reducción de PM₂.₅ (µg/m³)")
        st.plotly_chart(chart, use_container_width=True)
    else:
        st.info("No hay reducción de concentración con 0% de intervención.")
    st.write(f"Fuente seleccionada: **{source}**")
    st.write(f"Reducción en la propia fuente: **{r.loc[source,'reduccion']:.4f} µg/m³**")
    st.write(f"Mayor sensibilidad: celda **{r.sensibilidad.idxmax()}**")
    export = r.drop(columns="geometry").copy()
    export["celda_emisora"] = source
    export["reduccion_emisiones_t_anio"] = x
    export["reduccion_emisiones_pct"] = pct
    st.download_button("Descargar resultados CSV", export.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"fuente_{source}_red_{pct}.csv", mime="text/csv")

with st.expander("Metodología y alcance"):
    st.latex(r"d_i = S_{ij} E_j^0 q,\qquad C_i^{esc}=C_i^0-d_i")
    st.markdown("S tiene filas receptoras y columnas emisoras, en (µg/m³)/(t/año). q es la fracción reducida; d es una disminución positiva de concentración. La matriz corresponde a perturbaciones del 5% de PM₂.₅ primario. Las concentraciones son medias anuales de PM₂.₅ total. No se simulan efectos fuera de las receptoras disponibles ni se ejecuta InMAP en tiempo real. Versión exploratoria, no constituye una predicción validada para toda Bogotá.")
