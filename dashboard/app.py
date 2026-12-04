"""Dashboard de Olist en Streamlit. Lee los CSV que genera el ETL en output/.

Uso:
    streamlit run dashboard/app.py
"""

from pathlib import Path

import pandas as pd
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
    "Ocultar meses incompletos",
    value=True,
    help=f"Meses con menos de {MIN_PEDIDOS_MES} pedidos en total (inicio y final del dataset).",
)

if not sel_anios:
    st.warning("Selecciona al menos un año.")
    st.stop()

meses_completos = pedidos["anio_mes"].value_counts()
meses_completos = set(meses_completos[meses_completos >= MIN_PEDIDOS_MES].index)


def filtrar(df: pd.DataFrame, col_estado: str = "estado_cliente") -> pd.DataFrame:
    mask = df["anio"].isin(sel_anios)
    if sel_estados:
        mask &= df[col_estado].isin(sel_estados)
    if solo_completos and "anio_mes" in df:
        mask &= df["anio_mes"].isin(meses_completos)
    return df[mask]


cat_f = filtrar(catalogo)
if sel_categorias:
    cat_f = cat_f[cat_f["categoria"].isin(sel_categorias)]
    ped_f = filtrar(pedidos)
    ped_f = ped_f[ped_f["order_id"].isin(cat_f["order_id"])]
else:
    ped_f = filtrar(pedidos)
ent_f = filtrar(entregas)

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

