# 📊 Olist · Automatización MySQL → Python → Dashboard

Pipeline que extrae los datos del marketplace brasileño **Olist** desde MySQL, los valida,
genera varios CSV ya procesados y los muestra en un **dashboard interactivo en Streamlit**.
Todo se ejecuta con un único comando: si cambian los datos, se vuelve a lanzar y se actualiza todo.

```
MySQL (olist)  ──►  ETL en Python  ──►  output/*.csv  ──►  Dashboard Streamlit
                    extrae · valida
                    transforma · exporta
```

## 🏗️ Estructura del proyecto

```
Anna_Data_IA/
├── main.py                     ⭐ Ejecuta el ETL (genera los CSV)
├── src/
│   ├── __init__.py
│   ├── config.py               Configuración desde .env
│   └── olist_ETL.py            Extracción, validación, transformación y exportación
├── queries/                    Una consulta SQL por dataset
│   ├── pedidos.sql
│   ├── clientes_actividad.sql
│   ├── catalogo_productos.sql
│   ├── vendedores.sql
│   ├── entregas_retrasos.sql
│   └── geo_estados.sql
├── output/                     CSV generados por el ETL (no se suben a Git)
├── dashboard/
│   ├── app.py                  Dashboard Streamlit (lee output/*.csv)
│   └── README.md               Guía del dashboard
├── scripts/
│   └── cargar_datos.py         Carga los CSV de Kaggle en MySQL (solo la primera vez)
├── tests/
│   └── test_olist_etl.py       Tests de validación y transformación
├── requirements.txt
├── .env.example                Plantilla de credenciales
└── .gitignore
```

## ⚙️ Instalación

### Requisitos

- Python 3.10 o superior
- MySQL 8 (instalado en local o con Docker)
- Una cuenta gratuita de Kaggle para descargar el dataset

### 1. Clonar el repositorio y crear el entorno virtual

```bash
git clone https://github.com/IA-P1-BCN/Anna_Data_IA.git
cd Anna_Data_IA

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configurar las credenciales

```bash
cp .env.example .env     # en Windows: copy .env.example .env
```

Edita `.env` con los datos de tu MySQL. El archivo `.env` está en `.gitignore` y **nunca se sube a Git**.

| Variable | Para qué sirve | Por defecto |
| :--- | :--- | :--- |
| `DB_HOST`, `DB_PORT` | Servidor MySQL | `localhost`, `3306` |
| `DB_USER`, `DB_PASSWORD` | Usuario y contraseña | `root`, *(obligatoria)* |
| `DB_NAME` | Base de datos | `olist` |
| `OUTPUT_DIR` | Carpeta de los CSV generados | `output` |
| `KAGGLE_DIR` | Carpeta con los CSV de Kaggle | `kaggle` |

### 3. Preparar MySQL

Si ya tienes MySQL instalado, crea la base de datos:

```sql
CREATE DATABASE olist CHARACTER SET utf8mb4;
```

Si prefieres no instalar nada, con Docker basta con:

```bash
docker run -d --name olist-mysql -e MYSQL_ROOT_PASSWORD=TU_PASSWORD \
  -e MYSQL_DATABASE=olist -p 3306:3306 mysql:8.4 --character-set-server=utf8mb4
```

### 4. Descargar y cargar el dataset

1. Descarga [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
   y descomprime el `.zip` en la carpeta `kaggle/` del proyecto.
2. Carga los 9 CSV en MySQL con los nombres de tabla acordados:

   ```bash
   python scripts/cargar_datos.py
   ```

   El script convierte las columnas de fecha, crea las claves como `VARCHAR` y añade índices
   para que las consultas sean rápidas. Al terminar comprueba que `orders` tiene **99.441** filas.

| Archivo CSV | Tabla en MySQL | Filas |
| :--- | :--- | ---: |
| `olist_customers_dataset.csv` | `customers` | 99.441 |
| `olist_orders_dataset.csv` | `orders` | 99.441 |
| `olist_order_items_dataset.csv` | `order_items` | 112.650 |
| `olist_order_payments_dataset.csv` | `order_payments` | 103.886 |
| `olist_order_reviews_dataset.csv` | `order_reviews` | 99.224 |
| `olist_products_dataset.csv` | `products` | 32.951 |
| `olist_sellers_dataset.csv` | `sellers` | 3.095 |
| `olist_geolocation_dataset.csv` | `geolocation` | 1.000.163 |
| `product_category_name_translation.csv` | `categoria_traduccion` | 71 |

> [!NOTE]
> Licencia del dataset: CC BY-NC-SA 4.0 (uso no comercial, con atribución a Olist).

## 🚀 Uso

```bash
python main.py                      # genera los CSV en output/
streamlit run dashboard/app.py      # abre el dashboard en http://localhost:8501
```

## 🧰 Tecnologías

Python · MySQL · pandas · SQLAlchemy · mysql-connector-python · python-dotenv · Streamlit · Plotly · pytest

## 📄 Licencia

Código bajo licencia MIT (ver [LICENSE](LICENSE)). Datos de Olist bajo CC BY-NC-SA 4.0.
