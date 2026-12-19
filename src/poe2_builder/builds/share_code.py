"""Encodage/décodage des codes de partage Path of Building (zlib + base64 url-safe)."""
import base64
import zlib


def decode_pob_code(code: str) -> str:
    code = code.strip().replace("-", "+").replace("_", "/")
    code += "=" * (-len(code) % 4)
    return zlib.decompress(base64.b64decode(code)).decode("utf-8")


def encode_pob_code(xml: str) -> str:
    raw = base64.b64encode(zlib.compress(xml.encode("utf-8"), 9)).decode("ascii")
    return raw.replace("+", "-").replace("/", "_")
