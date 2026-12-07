"""ETL de Olist: extracción desde MySQL, validación del grano, transformación y exportación a CSV."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError

from src.config import QUERIES_DIR, Settings

log = logging.getLogger(__name__)

# Totales calculados directamente sobre las tablas de origen. Sirven de referencia
# para comprobar que ningún dataset ha inflado ni perdido filas o importes.
CONSULTAS_REFERENCIA = {
    "n_pedidos": "SELECT COUNT(*) FROM orders",
    "n_clientes": "SELECT COUNT(DISTINCT customer_unique_id) FROM customers",
    "n_articulos": "SELECT COUNT(*) FROM order_items",
    "n_vendedores": "SELECT COUNT(*) FROM sellers",
    "total_pagado": "SELECT SUM(payment_value) FROM order_payments",
    "total_productos": "SELECT SUM(price) FROM order_items",
    "n_entregados": (
        "SELECT COUNT(*) FROM orders "
        "WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL"
    ),
}


class ValidacionError(Exception):
    """El dataset no respeta su grano o no cuadra con los totales de origen."""


class ConexionError(Exception):
    """No se puede abrir la conexión con MySQL (servidor, credenciales o base de datos)."""


@dataclass(frozen=True)
class Comprobacion:
    """Compara un valor calculado sobre el dataset con un total de referencia."""

    descripcion: str
    calcular: Callable[[pd.DataFrame], float]
    referencia: str
    tolerancia: float = 0.01  # diferencia absoluta admitida (céntimos por redondeo)


@dataclass(frozen=True)
class Dataset:
    nombre: str
    grano: str
    clave: list[str]
    columnas_fecha: list[str] = field(default_factory=list)
    comprobaciones: list[Comprobacion] = field(default_factory=list)

    @property
    def sql_path(self) -> Path:
        return QUERIES_DIR / f"{self.nombre}.sql"


def _n_filas(df: pd.DataFrame) -> float:
    return float(len(df))


def _suma(columna: str) -> Callable[[pd.DataFrame], float]:
    return lambda df: float(df[columna].sum())


DATASETS: list[Dataset] = [
    Dataset(
        nombre="pedidos",
        grano="un pedido",
        clave=["order_id"],
        columnas_fecha=["fecha_compra", "fecha_entrega", "fecha_entrega_estimada"],
        comprobaciones=[
            Comprobacion("una fila por pedido de orders", _n_filas, "n_pedidos", 0),
            Comprobacion("facturación = total de order_payments", _suma("valor_pagado"), "total_pagado"),
            Comprobacion("valor productos = total de order_items", _suma("valor_productos"), "total_productos"),
        ],
    ),
    Dataset(
        nombre="clientes_actividad",
        grano="un cliente real (customer_unique_id)",
        clave=["customer_unique_id"],
        columnas_fecha=["primera_compra", "ultima_compra"],
        comprobaciones=[
            Comprobacion("una fila por cliente único", _n_filas, "n_clientes", 0),
            Comprobacion("los pedidos suman el total de orders", _suma("n_pedidos"), "n_pedidos", 0),
            Comprobacion("gasto = total de order_payments", _suma("gasto_total"), "total_pagado"),
        ],
    ),
    Dataset(
        nombre="catalogo_productos",
        grano="un artículo dentro de un pedido",
        clave=["order_id", "order_item_id"],
        columnas_fecha=["fecha_compra"],
        comprobaciones=[
            Comprobacion("una fila por fila de order_items", _n_filas, "n_articulos", 0),
            Comprobacion("precio = total de order_items", _suma("precio"), "total_productos"),
        ],
    ),
    Dataset(
        nombre="vendedores",
        grano="un vendedor",
        clave=["seller_id"],
        comprobaciones=[
            Comprobacion("una fila por vendedor de sellers", _n_filas, "n_vendedores", 0),
            Comprobacion("artículos = filas de order_items", _suma("n_articulos"), "n_articulos", 0),
            Comprobacion("facturación = total de order_items", _suma("facturacion"), "total_productos"),
        ],
    ),
    Dataset(
        nombre="entregas_retrasos",
        grano="un estado del cliente en un mes",
        clave=["estado_cliente", "anio_mes"],
        comprobaciones=[
            Comprobacion("entregados = pedidos entregados de orders", _suma("n_entregados"), "n_entregados", 0),
        ],
    ),
    Dataset(
        nombre="geo_estados",
        grano="un estado de Brasil",
        clave=["estado"],
    ),
]


# --------------------------------------------------------------------------- #
# Extracción
# --------------------------------------------------------------------------- #

def crear_engine(settings: Settings) -> Engine:
    return create_engine(settings.database_url, pool_pre_ping=True)


def probar_conexion(engine: Engine) -> None:
    """Abre una conexión de prueba. Cualquier fallo aquí es de conexión, no de las consultas.

    mysql-connector usa clases distintas según la causa (InterfaceError si el servidor
    no responde, ProgrammingError si la contraseña o la base de datos son incorrectas),
    así que se agrupan todas en ConexionError.
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except DBAPIError as e:
        raise ConexionError(str(e.orig or e)) from e


def leer_sql(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"No se encuentra la consulta {path}")
    return path.read_text(encoding="utf-8")


def extraer(engine: Engine, dataset: Dataset) -> pd.DataFrame:
    sql = leer_sql(dataset.sql_path)
    with engine.connect() as conn:
        df = pd.read_sql(text(sql), conn)
    for col in dataset.columnas_fecha:
        df[col] = pd.to_datetime(df[col])
    return df


def totales_referencia(engine: Engine) -> dict[str, float]:
    with engine.connect() as conn:
        return {
            nombre: float(conn.execute(text(sql)).scalar() or 0)
            for nombre, sql in CONSULTAS_REFERENCIA.items()
        }


# --------------------------------------------------------------------------- #
# Validación
# --------------------------------------------------------------------------- #

def validar_grano(df: pd.DataFrame, clave: list[str], nombre: str = "") -> None:
    """La clave del grano no puede tener nulos ni duplicados."""
    faltan = [c for c in clave if c not in df.columns]
    if faltan:
        raise ValidacionError(f"[{nombre}] faltan columnas de la clave: {faltan}")
    nulos = int(df[clave].isna().any(axis=1).sum())
    if nulos:
        raise ValidacionError(f"[{nombre}] {nulos} filas con la clave {clave} vacía")
    duplicados = int(df.duplicated(subset=clave).sum())
    if duplicados:
        raise ValidacionError(
            f"[{nombre}] {duplicados} filas duplicadas en la clave {clave}: el grano no se respeta"
        )


def validar_totales(
    df: pd.DataFrame,
    comprobaciones: list[Comprobacion],
    referencias: dict[str, float],
    nombre: str = "",
) -> None:
    """Cada comprobación debe coincidir con su total de origen."""
    for comp in comprobaciones:
        obtenido = comp.calcular(df)
        esperado = referencias[comp.referencia]
        diferencia = abs(obtenido - esperado)
        if diferencia > comp.tolerancia:
            pct = diferencia / esperado * 100 if esperado else float("inf")
            raise ValidacionError(
                f"[{nombre}] {comp.descripcion}: {obtenido:,.2f} frente a {esperado:,.2f} "
                f"(diferencia {pct:.2f}%)"
            )
        log.info("    ok  %s", comp.descripcion)


def validar(df: pd.DataFrame, dataset: Dataset, referencias: dict[str, float]) -> None:
    validar_grano(df, dataset.clave, dataset.nombre)
    log.info("    ok  grano '%s' sin duplicados en %s", dataset.grano, dataset.clave)
    validar_totales(df, dataset.comprobaciones, referencias, dataset.nombre)


# --------------------------------------------------------------------------- #
# Transformación
# --------------------------------------------------------------------------- #

def _pct(parte: pd.Series, total: pd.Series) -> pd.Series:
    return (parte / total.where(total > 0) * 100).round(2)


def transformar(df: pd.DataFrame, nombre: str) -> pd.DataFrame:
    """Columnas derivadas que usa el dashboard. No cambia el número de filas."""
    df = df.copy()

    if nombre == "pedidos":
        df["anio"] = df["fecha_compra"].dt.year
        df["anio_mes"] = df["fecha_compra"].dt.strftime("%Y-%m")
        entregado = df["fecha_entrega"].notna() & (df["estado_pedido"] == "delivered")
        horas = (df["fecha_entrega"] - df["fecha_compra"]).dt.total_seconds() / 3600
        df["dias_entrega"] = (horas / 24).where(entregado).round(1)
        df["entregado"] = entregado
        df["retrasado"] = entregado & (df["fecha_entrega"] > df["fecha_entrega_estimada"])

    elif nombre == "clientes_actividad":
        df["recurrente"] = df["n_pedidos"] > 1
        df["anio_primera_compra"] = df["primera_compra"].dt.year

    elif nombre == "catalogo_productos":
        df["anio"] = df["fecha_compra"].dt.year
        df["anio_mes"] = df["fecha_compra"].dt.strftime("%Y-%m")

    elif nombre == "vendedores":
        df["pct_retraso"] = _pct(df["n_retrasados"], df["n_entregados"])

    elif nombre == "entregas_retrasos":
        df["anio"] = df["anio_mes"].str[:4].astype(int)
        df["pct_retraso"] = _pct(df["n_retrasados"], df["n_entregados"])

    for col in df.select_dtypes(include="float").columns:
        df[col] = df[col].round(2)
    return df


# --------------------------------------------------------------------------- #
# Exportación y orquestación
# --------------------------------------------------------------------------- #

def exportar(df: pd.DataFrame, nombre: str, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{nombre}.csv"
    df.to_csv(path, index=False, encoding="utf-8")
    return path


def ejecutar(settings: Settings, datasets: list[Dataset] | None = None) -> dict[str, Path]:
    """Ejecuta el ETL completo. Si una validación falla, no se escribe ningún CSV."""
    datasets = datasets or DATASETS
    engine = crear_engine(settings)
    try:
        probar_conexion(engine)
        log.info("Conexión con MySQL correcta (%s)", settings.db_name)
        referencias = totales_referencia(engine)

        listos: dict[str, pd.DataFrame] = {}
        for ds in datasets:
            log.info("-> %s  (grano: %s)", ds.nombre, ds.grano)
            df = extraer(engine, ds)
            log.info("    %s filas extraídas", f"{len(df):,}")
            validar(df, ds, referencias)
            listos[ds.nombre] = transformar(df, ds.nombre)
    finally:
        engine.dispose()

    rutas = {}
    for nombre, df in listos.items():
        rutas[nombre] = exportar(df, nombre, settings.output_dir)
        log.info("Guardado %s", rutas[nombre].relative_to(settings.output_dir.parent))
    return rutas
