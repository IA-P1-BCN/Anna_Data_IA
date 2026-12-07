"""Punto de entrada del ETL: genera los CSV de output/ a partir de MySQL.

Uso:
    python main.py
"""

import logging
import sys
import time

from sqlalchemy.exc import OperationalError, ProgrammingError

from src.config import get_settings
from src.olist_ETL import ConexionError, ValidacionError, ejecutar


def configurar_logs() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stdout,
    )
    logging.getLogger("mysql.connector").setLevel(logging.WARNING)


def main() -> int:
    configurar_logs()
    log = logging.getLogger("main")
    inicio = time.perf_counter()

    try:
        settings = get_settings()
        rutas = ejecutar(settings)
    except RuntimeError as e:
        log.error("Configuración incompleta: %s", e)
        return 2
    except ConexionError as e:
        log.error(
            "No se puede conectar a MySQL. Revisa que el servidor esté arrancado "
            "y los datos del .env (host, puerto, usuario, contraseña y base de datos).\n%s",
            e,
        )
        return 3
    except OperationalError as e:
        log.error("Se ha perdido la conexión con MySQL durante el ETL:\n%s", e.orig)
        return 3
    except ProgrammingError as e:
        log.error("Error en una consulta SQL (¿están cargadas las tablas de Olist?):\n%s", e.orig)
        return 4
    except FileNotFoundError as e:
        log.error(str(e))
        return 5
    except ValidacionError as e:
        log.error("Validación fallida, no se ha escrito ningún CSV:\n  %s", e)
        return 6

    log.info("ETL terminado: %d CSV en %.1f s", len(rutas), time.perf_counter() - inicio)
    return 0


if __name__ == "__main__":
    sys.exit(main())
