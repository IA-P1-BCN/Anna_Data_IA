"""Carga los CSV de Kaggle (Olist) en MySQL con los nombres de tabla acordados.

Uso:
    python scripts/cargar_datos.py

Lee la conexión del .env y los CSV de la carpeta KAGGLE_DIR (por defecto kaggle/).
Las columnas de texto se crean como VARCHAR para poder indexar las claves.
"""

import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.types import Text, VARCHAR

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import get_settings  # noqa: E402

TABLAS = {
    "olist_customers_dataset.csv": "customers",
    "olist_orders_dataset.csv": "orders",
    "olist_order_items_dataset.csv": "order_items",
    "olist_order_payments_dataset.csv": "order_payments",
    "olist_order_reviews_dataset.csv": "order_reviews",
    "olist_products_dataset.csv": "products",
    "olist_sellers_dataset.csv": "sellers",
    "olist_geolocation_dataset.csv": "geolocation",
    "product_category_name_translation.csv": "categoria_traduccion",
}

INDICES = {
    "customers": ["customer_id", "customer_unique_id"],
    "orders": ["order_id", "customer_id"],
    "order_items": ["order_id", "product_id", "seller_id"],
    "order_payments": ["order_id"],
    "order_reviews": ["order_id"],
    "products": ["product_id"],
    "sellers": ["seller_id"],
    "geolocation": ["geolocation_zip_code_prefix"],
    "categoria_traduccion": ["product_category_name"],
}


def tipos_texto(df: pd.DataFrame) -> dict:
    """VARCHAR ajustado para columnas cortas y TEXT para las largas."""
    tipos = {}
    for col in df.select_dtypes(include=["object", "string"]).columns:
        largo = int(df[col].dropna().astype(str).str.len().max() or 1)
        tipos[col] = VARCHAR(max(largo, 1)) if largo <= 255 else Text()
    return tipos


def main() -> int:
    settings = get_settings()
    if not settings.kaggle_dir.exists():
        print(f"No existe la carpeta {settings.kaggle_dir}. Descarga el dataset de Kaggle.")
        return 1

    engine = create_engine(settings.database_url)
    for archivo, tabla in TABLAS.items():
        df = pd.read_csv(settings.kaggle_dir / archivo)
        for c in df.columns:
            if c.endswith(("_date", "_timestamp", "_at")):
                df[c] = pd.to_datetime(df[c])  # las fechas llegan como texto
        df.to_sql(
            tabla,
            engine,
            if_exists="replace",
            index=False,
            chunksize=10000,
            dtype=tipos_texto(df),
        )
        with engine.begin() as conn:
            for col in INDICES.get(tabla, []):
                conn.execute(text(f"CREATE INDEX ix_{tabla}_{col} ON {tabla} ({col})"))
        print(f"{tabla:<22} {len(df):>9,} filas")

    with engine.connect() as conn:
        total = conn.execute(text("SELECT COUNT(*) FROM orders")).scalar()
    print(f"\nComprobación: orders tiene {total:,} filas (deben ser 99.441)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
