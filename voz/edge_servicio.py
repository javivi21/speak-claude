"""Servicio persistente de edge-tts (23-nov-2026). Se ejecuta con el python del entorno de la voz.
Evita arrancar Python + importar edge_tts (~0,8 s) en CADA frase. Protocolo por stdin/stdout:
entrada = una línea JSON {"t": texto, "v": voz, "p": tono}; salida = b"O"|b"E" + longitud
(4 bytes big-endian) + MP3 (O) o mensaje de error (E)."""
import asyncio
import json
import struct
import sys

import edge_tts


async def sintetizar(texto, voz, tono):
    datos = bytearray()
    async for trozo in edge_tts.Communicate(texto, voz, pitch=tono).stream():
        if trozo["type"] == "audio":
            datos += trozo["data"]
    return bytes(datos)


def main():
    entrada, salida = sys.stdin.buffer, sys.stdout.buffer
    bucle = asyncio.new_event_loop()
    salida.write(b"R" + struct.pack(">I", 0))  # listo
    salida.flush()
    while True:
        linea = entrada.readline()
        if not linea:
            break
        try:
            r = json.loads(linea)
            d = bucle.run_until_complete(sintetizar(r["t"], r["v"], r.get("p", "+0Hz")))
            salida.write(b"O" + struct.pack(">I", len(d)) + d)
        except Exception as exc:  # noqa: BLE001
            m = f"{type(exc).__name__}: {exc}".encode("utf-8", "replace")[:300]
            salida.write(b"E" + struct.pack(">I", len(m)) + m)
        salida.flush()


if __name__ == "__main__":
    main()
