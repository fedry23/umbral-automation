"""Strict, dependency-free transport for Instagram Reel caption polls.

Never return raw engagement metrics to a workflow log or a public file.
"""
import datetime as dt
import json
import math
import secrets


def options(row):
    meta = row.get("interactive")
    if meta is None:
        return None
    if not isinstance(meta, dict) or type(meta.get("parts")) is not int or meta["parts"] not in (3, 4):
        raise ValueError("Número de partes inválido")
    path = meta.get("path")
    if (not isinstance(path, str) or set(path) - set("AB") or len(path) >= meta["parts"]
            or not meta.get("id") or row.get("series", "history") != "history"):
        raise ValueError("Ruta de ficción inválida")
    if len(path) + 1 == meta["parts"]:
        if "options" in meta:
            raise ValueError("El desenlace no lleva encuesta")
        return None
    pair = meta.get("options")
    if (not isinstance(pair, list) or len(pair) != 2 or any(
        not isinstance(label, str) or not 1 <= len(label) <= 25
        or " ".join(label.split()) != label for label in pair)
            or pair[0].casefold() == pair[1].casefold() or "¿" not in row.get("caption", "")):
        raise ValueError("La encuesta requiere dos opciones distintas de 1 a 25 caracteres")
    return dict(zip(("option_a", "option_b"), pair))


def attachment(row):
    pair = options(row)
    if pair is None:
        return {}
    encoded = json.dumps(pair, separators=(",", ":"), ensure_ascii=False)
    if len(encoded.encode("utf-8")) > 200:
        raise ValueError("Encuesta demasiado larga")
    return {"poll_attachment": encoded}


def unpack(document, expected):
    if not isinstance(document, dict) or "error" in document or not expected:
        raise ValueError("No hay lectura válida de la encuesta")
    data = document.get("data", document)
    if isinstance(data, list) and len(data) == 1:
        data = data[0]
    if isinstance(data, dict) and "poll_attachment" in data:
        if "error" in data or any(k in data for k in expected):
            raise ValueError("Encuesta ambigua")
        data = data["poll_attachment"]
        if isinstance(data, str):
            if len(data) > 4096:
                raise ValueError("Respuesta de encuesta demasiado larga")
            data = json.loads(data)
    if (not isinstance(data, dict) or "error" in data
            or any(data.get(k) != v for k, v in expected.items())
            or data.get("option_c") or data.get("option_d")):
        raise ValueError("Encuesta ausente o de otro episodio")
    return data


def expiration(value):
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        value = int(value)
    if type(value) is int:
        return dt.datetime.fromtimestamp(value, dt.timezone.utc)
    if isinstance(value, str):
        result = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        if result.tzinfo:
            return result
    raise ValueError("Caducidad no verificable")


def verdict(response, expected, published, now, choose=secrets.choice, *, count_from=None):
    """Resolve after native expiry or an explicitly announced snapshot window."""
    data = unpack(response, expected)
    expires = expiration(data.get("expiration_timestamp"))
    if not published.tzinfo or not now.tzinfo or expires <= published:
        raise ValueError("Reloj incoherente")
    if count_from is not None:
        if not count_from.tzinfo or count_from <= published:
            raise ValueError("Ventana de recuento incoherente")
        if now < count_from:
            return None
    elif now < expires + dt.timedelta(minutes=2):
        return None
    n = data.get("total_votes")
    if type(n) is not int or n < 0:
        raise ValueError("Falta recuento")
    a, b = [data.get("option_" + name + "_votes_percentage") for name in "ab"]
    if n == 0:
        if any(x is not None and (type(x) not in (float, int) or x != 0) for x in (a, b)):
            raise ValueError("El total contradice el reparto")
        return choose("AB"), "draw"
    if (any(type(x) not in (float, int) or not math.isfinite(x) or not 0 <= x <= 1
            for x in (a, b)) or not math.isclose(a + b, 1, abs_tol=.0001)):
        raise ValueError("Reparto incompleto")
    if a == b:
        if n % 2:
            raise ValueError("Empate incompatible con el total")
        return choose("AB"), "draw"
    if abs(a - b) * n < .5:
        raise ValueError("Ventaja incompatible con el total")
    return ("A" if a > b else "B"), "vote"
