# 📊 Guía del dashboard

Dashboard en Streamlit que lee los CSV generados por el ETL en `output/`.

## Cómo ejecutarlo

Desde la raíz del proyecto, con el entorno virtual activado:

```bash
python main.py                    # solo si output/ está vacío o quieres datos nuevos
streamlit run dashboard/app.py
```

Se abre en <http://localhost:8501>. Si faltan CSV, el dashboard lo indica y pide ejecutar `python main.py`.

## Filtros (barra lateral)

| Filtro | Qué hace |
| :--- | :--- |
| **Año** | Años de compra a incluir (2016, 2017, 2018) |
| **Estado del cliente** | Uno o varios estados de Brasil; vacío = todos |
| **Categoría de producto** | Limita categorías y vendedores a esas categorías; los KPIs pasan a contar los pedidos que contienen alguna de ellas |
| **Ocultar meses incompletos en la evolución temporal** | Quita de los dos gráficos mensuales los meses con menos de 100 pedidos (inicio y final del dataset), que distorsionan las tendencias. No afecta a los KPIs ni al resto de gráficos |

Todos los KPIs, gráficos y la tabla se recalculan con los filtros de año, estado y categoría.
Sin filtros, los KPIs coinciden con los totales del README principal (99.441 pedidos, R$ 16,01 M).

## KPIs

| KPI | Cálculo |
| :--- | :--- |
| Facturación | Suma de `valor_pagado` de los pedidos filtrados |
| Pedidos | Número de pedidos filtrados |
| Ticket medio | Facturación / pedidos |
| Entregas con retraso | % de pedidos entregados después de la fecha estimada |
| Nota media | Media de `nota_resena` (1-5) |
| Clientes únicos | `customer_unique_id` distintos |

## Gráficos

| Eje | Gráfico | Dataset |
| :--- | :--- | :--- |
| Tiempo | Facturación mensual | `pedidos` |
| Tiempo | % de entregas con retraso por mes de compra | `entregas_retrasos` |
| Geografía | Mapa de Brasil: facturación por estado del cliente | `pedidos` + `geo_estados` |
| Geografía | Top 10 ciudades por facturación | `pedidos` |
| Clientes | Clientes según número de pedidos (escala logarítmica) | `pedidos` |
| Clientes | Facturación por método de pago principal | `pedidos` |
| Categorías | Top 10 categorías por ventas | `catalogo_productos` |
| Vendedores | Ventas por estado del vendedor | `catalogo_productos` |

Al pasar el ratón por cada barra, punto o burbuja se ven los valores exactos.

## Ranking de vendedores

Tabla con las ventas, pedidos y artículos de cada vendedor según los filtros, junto a su nota media
y su % de retraso históricos (dataset `vendedores`). Se ordena haciendo clic en las columnas y se
descarga con el botón **Descargar ranking (CSV)**.

## Volver a ejecutar el ETL

El botón **🔄 Volver a ejecutar el ETL** lanza `python main.py`. Si termina bien, limpia la caché de
Streamlit y recarga los datos; si falla, muestra el final del log con el motivo (por ejemplo,
MySQL apagado o una validación del grano que no cuadra).

## Notas de lectura

- Importes en reales brasileños (R$).
- Las ventas por categoría y vendedor son el precio de los artículos **sin envío**; la facturación
  de los KPIs es la suma de pagos (incluye envío).
- El mes de los retrasos es el de la **compra**, no el de la entrega.
