"""Tests de validación y transformación (no necesitan MySQL)."""

import pandas as pd
import pytest

from src.olist_ETL import (
    DATASETS,
    Comprobacion,
    ValidacionError,
    transformar,
    validar_grano,
    validar_totales,
)


def test_cada_dataset_tiene_su_consulta():
    for ds in DATASETS:
        assert ds.sql_path.exists(), f"falta {ds.sql_path.name}"


def test_grano_correcto_no_lanza_error():
    df = pd.DataFrame({"order_id": ["a", "b", "c"], "valor": [1, 2, 3]})
    validar_grano(df, ["order_id"])


def test_grano_detecta_duplicados():
    df = pd.DataFrame({"order_id": ["a", "a", "b"]})
    with pytest.raises(ValidacionError, match="duplicadas"):
        validar_grano(df, ["order_id"])


def test_grano_detecta_claves_vacias():
    df = pd.DataFrame({"order_id": ["a", None]})
    with pytest.raises(ValidacionError, match="vacía"):
        validar_grano(df, ["order_id"])


def test_grano_compuesto():
    df = pd.DataFrame({"order_id": ["a", "a"], "order_item_id": [1, 2]})
    validar_grano(df, ["order_id", "order_item_id"])
    with pytest.raises(ValidacionError):
        validar_grano(df, ["order_id"])


def test_trampa_del_grano_infla_la_facturacion():
    """Unir artículos y pagos sin agregar repite cada pago por cada artículo."""
    items = pd.DataFrame({"order_id": ["p1", "p1", "p1"], "price": [10, 20, 30]})
    pagos = pd.DataFrame({"order_id": ["p1", "p1"], "payment_value": [40, 30]})
    unido = items.merge(pagos, on="order_id")
    assert len(unido) == 6
    assert unido["payment_value"].sum() == 210  # en vez de 70

    with pytest.raises(ValidacionError):
        validar_grano(unido, ["order_id"])

    comp = Comprobacion("facturación", lambda d: float(d["payment_value"].sum()), "total")
    with pytest.raises(ValidacionError, match="facturación"):
        validar_totales(unido, [comp], {"total": 70.0})


def test_totales_dentro_de_tolerancia():
    df = pd.DataFrame({"v": [10.004, 20.0]})
    comp = Comprobacion("suma", lambda d: float(d["v"].sum()), "total", tolerancia=0.01)
    validar_totales(df, [comp], {"total": 30.0})


def test_transformar_pedidos_no_cambia_filas_y_marca_retrasos():
    df = pd.DataFrame(
        {
            "order_id": ["a", "b", "c"],
            "estado_pedido": ["delivered", "delivered", "shipped"],
            "fecha_compra": pd.to_datetime(["2018-01-01", "2018-01-01", "2018-02-01"]),
            "fecha_entrega": pd.to_datetime(["2018-01-05", "2018-01-20", None]),
            "fecha_entrega_estimada": pd.to_datetime(["2018-01-10", "2018-01-10", "2018-02-20"]),
        }
    )
    out = transformar(df, "pedidos")
    assert len(out) == len(df)
    assert out["retrasado"].tolist() == [False, True, False]
    assert out["entregado"].tolist() == [True, True, False]
    assert out["dias_entrega"].iloc[0] == 4.0
    assert pd.isna(out["dias_entrega"].iloc[2])
    assert out["anio_mes"].tolist() == ["2018-01", "2018-01", "2018-02"]


def test_transformar_pct_retraso_sin_division_por_cero():
    df = pd.DataFrame({"seller_id": ["s1", "s2"], "n_entregados": [10, 0], "n_retrasados": [2, 0]})
    out = transformar(df, "vendedores")
    assert out["pct_retraso"].iloc[0] == 20.0
    assert pd.isna(out["pct_retraso"].iloc[1])
