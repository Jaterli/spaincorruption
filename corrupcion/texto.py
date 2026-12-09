import re
import unicodedata


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes, solo letras/números y espacios simples."""
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"[^a-z0-9ñ ]+", " ", texto.lower())
    return re.sub(r"\s+", " ", texto).strip()


_VACIAS = set("""el la los las un una unos unas de del al a en y o que por para con sin su sus
se lo le les es ha han tras sobre ante entre como mas pero the of to in and for on by with
is at from as""".split())


def clave_historia(titulo: str) -> str:
    """Clave aproximada para agrupar el mismo titular publicado en varios medios."""
    palabras = [p for p in normalizar(titulo).split() if p not in _VACIAS and len(p) > 2]
    return " ".join(sorted(set(palabras[:10])))
