import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _cargar_env():
    """Carga un .env sencillo (CLAVE=valor) sin dependencias externas."""
    f = RAIZ / ".env"
    if not f.exists():
        return
    for linea in f.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        k, v = linea.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_cargar_env()


def get(nombre, defecto=None):
    v = os.environ.get(nombre)
    return v if v not in (None, "") else defecto


DATABASE_URL = get("DATABASE_URL", "postgresql://corrupcion:corrupcion@localhost:5434/corrupcion")
