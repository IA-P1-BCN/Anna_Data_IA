"""Dashboard de Olist en Streamlit. Lee los CSV que genera el ETL en output/.

Uso:
    streamlit run dashboard/app.py
"""

import subprocess
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output"

AZUL = "#257de0"
CATEGORICOS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
SECUENCIAL = ["#cce3fd", "#84b9f3", "#338ced", "#2370cd", "#0f4a96"]
MIN_PEDIDOS_MES = 100  # meses con menos pedidos se consideran incompletos

st.set_page_config(page_title="Olist · Dashboard", page_icon="📊", layout="wide")


# --------------------------------------------------------------------------- #
# Carga de datos
# --------------------------------------------------------------------------- #

FECHAS = {
    "pedidos": ["fecha_compra", "fecha_entrega", "fecha_entrega_estimada"],
    "clientes_actividad": ["primera_compra", "ultima_compra"],
    "catalogo_productos": ["fecha_compra"],
}
ARCHIVOS = ["pedidos", "clientes_actividad", "catalogo_productos",
            "vendedores", "entregas_retrasos", "geo_estados"]


@st.cache_data(show_spinner="Cargando datos…")
def cargar(nombre: str) -> pd.DataFrame:
    return pd.read_csv(OUTPUT / f"{nombre}.csv", parse_dates=FECHAS.get(nombre, []))


faltan = [n for n in ARCHIVOS if not (OUTPUT / f"{n}.csv").exists()]
if faltan:
    st.error(
        "Faltan CSV en `output/`: " + ", ".join(faltan)
        + ". Ejecuta primero `python main.py`."
    )
    st.stop()

pedidos = cargar("pedidos")
catalogo = cargar("catalogo_productos")
vendedores = cargar("vendedores")
entregas = cargar("entregas_retrasos")
geo = cargar("geo_estados")


# --------------------------------------------------------------------------- #
# Barra lateral: filtros y acciones
# --------------------------------------------------------------------------- #

st.sidebar.header("Filtros")

anios = sorted(pedidos["anio"].unique())
sel_anios = st.sidebar.multiselect("Año", anios, default=anios)

estados = sorted(pedidos["estado_cliente"].unique())
sel_estados = st.sidebar.multiselect(
    "Estado del cliente", estados, placeholder="Todos los estados"
)

categorias = sorted(catalogo["categoria"].unique())
sel_categorias = st.sidebar.multiselect(
    "Categoría de producto", categorias, placeholder="Todas las categorías"
)

solo_completos = st.sidebar.checkbox(
    "Ocultar meses incompletos en la evolución temporal",
    value=True,
    help=f"Quita de los gráficos mensuales los meses con menos de {MIN_PEDIDOS_MES} pedidos "
         "en total (inicio y final del dataset). Los KPIs y el resto de gráficos "
         "incluyen siempre todos los pedidos.",
)

st.sidebar.divider()
if st.sidebar.button("🔄 Volver a ejecutar el ETL", width="stretch"):
    with st.spinner("Ejecutando python main.py…"):
        res = subprocess.run(
            [sys.executable, "main.py"], cwd=ROOT, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
    if res.returncode == 0:
        st.cache_data.clear()
        st.sidebar.success("CSV actualizados.")
        st.rerun()
    else:
        st.sidebar.error(f"El ETL ha fallado (código {res.returncode}).")
        st.sidebar.code(res.stdout[-2000:] + res.stderr[-2000:])

if not sel_anios:
    st.warning("Selecciona al menos un año.")
    st.stop()

meses_completos = pedidos["anio_mes"].value_counts()
meses_completos = set(meses_completos[meses_completos >= MIN_PEDIDOS_MES].index)


def filtrar(df: pd.DataFrame, col_estado: str = "estado_cliente") -> pd.DataFrame:
    mask = df["anio"].isin(sel_anios)
    if sel_estados:
        mask &= df[col_estado].isin(sel_estados)
    return df[mask]


def solo_meses_completos(df: pd.DataFrame) -> pd.DataFrame:
    """Para los gráficos mensuales: quita los meses incompletos si el filtro está activo."""
    return df[df["anio_mes"].isin(meses_completos)] if solo_completos else df


cat_f = filtrar(catalogo)
if sel_categorias:
    cat_f = cat_f[cat_f["categoria"].isin(sel_categorias)]
    ped_f = filtrar(pedidos)
    ped_f = ped_f[ped_f["order_id"].isin(cat_f["order_id"])]
else:
    ped_f = filtrar(pedidos)
ent_f = solo_meses_completos(filtrar(entregas))

if ped_f.empty:
    st.warning("No hay pedidos con estos filtros.")
    st.stop()


# --------------------------------------------------------------------------- #
# Cabecera y KPIs
# --------------------------------------------------------------------------- #

def eur(v: float) -> str:
    """Formato R$ con separadores españoles."""
    if v >= 1_000_000:
        return f"R$ {v / 1_000_000:,.2f} M".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {v:,.0f}".replace(",", ".")


def num(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


st.title("📊 Olist · Marketplace brasileño")
st.caption(
    "Pedidos 2016-2018 · Datos generados automáticamente por el ETL (MySQL → Python → CSV). "
    "Importes en reales brasileños (R$)."
)

entregados = ped_f[ped_f["entregado"]]
facturacion = ped_f["valor_pagado"].sum()
n_pedidos = len(ped_f)
n_clientes = ped_f["customer_unique_id"].nunique()
pct_retraso = entregados["retrasado"].mean() * 100 if len(entregados) else float("nan")
nota = ped_f["nota_resena"].mean()

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Facturación", eur(facturacion), help="Suma de los pagos (order_payments).")
k2.metric("Pedidos", num(n_pedidos))
k3.metric("Ticket medio", eur(facturacion / n_pedidos), help="Facturación / nº de pedidos.")
k4.metric("Entregas con retraso", f"{pct_retraso:.1f} %".replace(".", ","),
          help="Pedidos entregados después de la fecha estimada.")
k5.metric("Nota media", f"{nota:.2f} ★".replace(".", ","), help="Media de reseñas (1-5).")
k6.metric("Clientes únicos", num(n_clientes), help="Personas distintas (customer_unique_id).")

if sel_categorias:
    st.caption(
        "Con filtro de categoría, los KPIs incluyen los pedidos completos que contienen "
        "algún artículo de esas categorías."
    )


def estilo(fig, alto: int = 360):
    fig.update_layout(
        height=alto,
        margin=dict(l=10, r=10, t=40, b=10),
        hoverlabel=dict(font_size=13),
        legend_title_text="",
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="rgba(128,128,128,0.18)", zeroline=False)
    return fig


# --------------------------------------------------------------------------- #
# 1. Tiempo
# --------------------------------------------------------------------------- #

st.header("📈 Evolución temporal")
mensual = (
    solo_meses_completos(ped_f).groupby("anio_mes")
    .agg(facturacion=("valor_pagado", "sum"), pedidos=("order_id", "count"))
    .reset_index()
)
ret_mes = (
    ent_f.groupby("anio_mes")[["n_entregados", "n_retrasados"]].sum().reset_index()
    .assign(pct_retraso=lambda d: d["n_retrasados"] / d["n_entregados"] * 100)
)

c1, c2 = st.columns(2)
fig = px.bar(mensual, x="anio_mes", y="facturacion", title="Facturación mensual (R$)",
             labels={"anio_mes": "Mes", "facturacion": "Facturación (R$)"},
             color_discrete_sequence=[AZUL])
fig.update_traces(marker_cornerradius=4, hovertemplate="%{x}<br>R$ %{y:,.0f}<extra></extra>")
c1.plotly_chart(estilo(fig), width="stretch")

fig = px.line(ret_mes, x="anio_mes", y="pct_retraso", markers=True,
              title="% de entregas con retraso por mes de compra",
              labels={"anio_mes": "Mes", "pct_retraso": "% con retraso"},
              color_discrete_sequence=[CATEGORICOS[1]])
fig.update_traces(line_width=2, marker_size=8,
                  hovertemplate="%{x}<br>%{y:.1f} % con retraso<extra></extra>")
c2.plotly_chart(estilo(fig), width="stretch")


# --------------------------------------------------------------------------- #
# 2. Geografía
# --------------------------------------------------------------------------- #

st.header("🗺️ Distribución geográfica")
por_estado = (
    ped_f.groupby("estado_cliente")
    .agg(facturacion=("valor_pagado", "sum"), pedidos=("order_id", "count"))
    .reset_index()
    .sort_values("facturacion", ascending=False)
)
por_estado["ticket_medio"] = por_estado["facturacion"] / por_estado["pedidos"]

c1, c2 = st.columns([3, 2])
mapa = por_estado.merge(geo, left_on="estado_cliente", right_on="estado", how="inner")
fig = px.scatter_geo(
    mapa, lat="lat", lon="lng", size="facturacion", color="facturacion",
    hover_name="estado_cliente",
    hover_data={"facturacion": ":,.0f", "pedidos": ":,", "lat": False, "lng": False},
    color_continuous_scale=SECUENCIAL, size_max=45,
    title="Facturación por estado del cliente",
    labels={"facturacion": "Facturación (R$)", "pedidos": "Pedidos"},
)
fig.update_traces(marker_line_width=1, marker_line_color="white")
fig.update_geos(
    projection_type="mercator", lataxis_range=[-34, 6], lonaxis_range=[-75, -33],
    showcountries=True, showland=True, landcolor="rgba(128,128,128,0.08)",
    countrycolor="rgba(128,128,128,0.5)", showocean=False, showframe=False,
    bgcolor="rgba(0,0,0,0)",
)
c1.plotly_chart(estilo(fig, 460), width="stretch")

top_ciudades = (
    ped_f.groupby(["ciudad_cliente", "estado_cliente"])["valor_pagado"].sum()
    .nlargest(10).reset_index()
    .assign(ciudad=lambda d: d["ciudad_cliente"].str.title() + " (" + d["estado_cliente"] + ")")
)
fig = px.bar(top_ciudades.iloc[::-1], x="valor_pagado", y="ciudad", orientation="h",
             title="Top 10 ciudades por facturación",
             labels={"valor_pagado": "Facturación (R$)", "ciudad": ""},
             color_discrete_sequence=[AZUL])
fig.update_traces(marker_cornerradius=4, hovertemplate="%{y}<br>R$ %{x:,.0f}<extra></extra>")
c2.plotly_chart(estilo(fig, 460), width="stretch")


# --------------------------------------------------------------------------- #
# 3. Clientes
# --------------------------------------------------------------------------- #

st.header("👥 Comportamiento de clientes")
c1, c2 = st.columns(2)

pedidos_por_cliente = ped_f.groupby("customer_unique_id").size()
grupos = pd.cut(pedidos_por_cliente, bins=[0, 1, 2, 3, float("inf")],
                labels=["1 pedido", "2 pedidos", "3 pedidos", "4 o más"])
dist = grupos.value_counts().reindex(grupos.cat.categories).reset_index()
dist.columns = ["grupo", "clientes"]
dist["pct"] = dist["clientes"] / dist["clientes"].sum() * 100
fig = px.bar(dist, x="grupo", y="clientes", text=dist["pct"].map(lambda v: f"{v:.1f} %"),
             title="Clientes según número de pedidos", log_y=True,
             labels={"grupo": "", "clientes": "Clientes (escala log)"},
             color_discrete_sequence=[AZUL])
fig.update_traces(marker_cornerradius=4, textposition="outside",
                  hovertemplate="%{x}<br>%{y:,} clientes<extra></extra>")
fig.update_yaxes(dtick=1)
c1.plotly_chart(estilo(fig), width="stretch")

pagos = (
    ped_f.dropna(subset=["tipo_pago"])
    .groupby("tipo_pago")["valor_pagado"].sum()
    .sort_values().reset_index()
)
nombres_pago = {"credit_card": "Tarjeta de crédito", "boleto": "Boleto bancario",
                "voucher": "Vale", "debit_card": "Tarjeta de débito", "not_defined": "Sin definir"}
pagos["tipo"] = pagos["tipo_pago"].map(nombres_pago).fillna(pagos["tipo_pago"])
pagos["pct"] = pagos["valor_pagado"] / pagos["valor_pagado"].sum() * 100
fig = px.bar(pagos, x="valor_pagado", y="tipo", orientation="h",
             text=pagos["pct"].map(lambda v: f"{v:.1f} %"),
             title="Facturación por método de pago principal",
             labels={"valor_pagado": "Facturación (R$)", "tipo": ""},
             color_discrete_sequence=[AZUL])
fig.update_traces(marker_cornerradius=4, textposition="outside", cliponaxis=False,
                  hovertemplate="%{y}<br>R$ %{x:,.0f}<extra></extra>")
fig.update_xaxes(range=[0, pagos["valor_pagado"].max() * 1.18])
c2.plotly_chart(estilo(fig), width="stretch")


# --------------------------------------------------------------------------- #
# 4. Vendedores y categorías
# --------------------------------------------------------------------------- #

st.header("🏪 Vendedores y categorías")
c1, c2 = st.columns(2)

top_cat = (
    cat_f.groupby("categoria")
    .agg(facturacion=("precio", "sum"), articulos=("order_item_id", "count"))
    .nlargest(10, "facturacion").reset_index()
)
top_cat["categoria"] = top_cat["categoria"].str.replace("_", " ").str.capitalize()
fig = px.bar(top_cat.iloc[::-1], x="facturacion", y="categoria", orientation="h",
             title="Top 10 categorías por ventas de producto",
             labels={"facturacion": "Ventas (R$, sin envío)", "categoria": ""},
             hover_data={"articulos": ":,"}, color_discrete_sequence=[AZUL])
fig.update_traces(marker_cornerradius=4)
c1.plotly_chart(estilo(fig, 420), width="stretch")

ventas_vendedor = (
    cat_f.groupby("seller_id")
    .agg(ventas=("precio", "sum"), articulos=("order_item_id", "count"),
         pedidos=("order_id", "nunique"))
    .reset_index()
    .merge(vendedores[["seller_id", "ciudad_vendedor", "estado_vendedor",
                       "nota_media", "pct_retraso"]], on="seller_id", how="left")
)
estado_vend = (
    ventas_vendedor.groupby("estado_vendedor")
    .agg(ventas=("ventas", "sum"), vendedores=("seller_id", "count"))
    .nlargest(8, "ventas").reset_index()
)
fig = px.bar(estado_vend.iloc[::-1], x="ventas", y="estado_vendedor", orientation="h",
             title="Ventas por estado del vendedor (top 8)",
             labels={"ventas": "Ventas (R$, sin envío)", "estado_vendedor": ""},
             hover_data={"vendedores": ":,"}, color_discrete_sequence=[AZUL])
fig.update_traces(marker_cornerradius=4)
c2.plotly_chart(estilo(fig, 420), width="stretch")


# --------------------------------------------------------------------------- #
# Tabla resumen descargable
# --------------------------------------------------------------------------- #

st.header("📋 Ranking de vendedores")
st.caption(
    "Ventas y artículos según los filtros; nota media y % de retraso son históricos "
    "de cada vendedor (dataset vendedores). Haz clic en una columna para ordenar."
)
ranking = (
    ventas_vendedor.sort_values("ventas", ascending=False)
    .rename(columns={
        "seller_id": "Vendedor", "ciudad_vendedor": "Ciudad", "estado_vendedor": "Estado",
        "ventas": "Ventas (R$)", "articulos": "Artículos", "pedidos": "Pedidos",
        "nota_media": "Nota media", "pct_retraso": "% retraso",
    })
    [["Vendedor", "Ciudad", "Estado", "Ventas (R$)", "Pedidos", "Artículos",
      "Nota media", "% retraso"]]
)
st.dataframe(
    ranking, width="stretch", hide_index=True, height=380,
    column_config={
        "Ventas (R$)": st.column_config.NumberColumn(format="%.2f"),
        "Nota media": st.column_config.NumberColumn(format="%.2f ★"),
        "% retraso": st.column_config.NumberColumn(format="%.1f %%"),
    },
)
st.download_button(
    "⬇️ Descargar ranking (CSV)",
    ranking.to_csv(index=False).encode("utf-8"),
    file_name="ranking_vendedores.csv",
    mime="text/csv",
)
