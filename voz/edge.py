"""Voz gratuita de Microsoft (edge-tts, p. ej. es-ES-AlvaroNeural) para el servidor de voz.

Se configura en edge.json:  {"activo": true, "voz": "es-ES-AlvaroNeural", "volumen": 0.9}
Apagar y volver a Piper: "activo": false (se lee en cada frase). Necesita internet; si la
petición falla ANTES del primer trozo, el servidor cae a Piper (igual que con ElevenLabs).
edge-tts va en el entorno de la voz (voz\\.venv); el audio MP3 se pasa a PCM con ffmpeg a la frecuencia de Piper (sin remuestrear después).
Orden en el servidor: ElevenLabs (si activo) -> Edge (si activo) -> Piper.
"""
import json
import re
import shutil
import subprocess
import threading
from pathlib import Path

import numpy as np

import pronunciacion

RAIZ = Path(__file__).parent
CONFIG = RAIZ / "edge.json"
PY_EDGE = RAIZ / ".venv" / "Scripts" / "python.exe"
TROZO = 4410
PAUSA_MAX = 0.38  # s: silencio máximo dentro de un trozo de Edge (27-nov)
SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def config():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8-sig"))  # tolera BOM de PowerShell
    except (OSError, ValueError):
        return {"activo": False}


def _ffmpeg():
    return shutil.which("ffmpeg") or str(Path.home() / "AppData/Local/Microsoft/WinGet/Links/ffmpeg.exe")


def activo():
    return bool(config().get("activo")) and PY_EDGE.exists()


def _partir(texto):
    """Frases sueltas: la primera suena antes de pedir el resto."""
    partes = [p.strip() for p in re.split(r"(?<=[.!?:;])\s+", texto) if p.strip()]
    return partes or [texto]


def _unir(partes, primera=35, resto=110):
    """23-nov: cada frase tarda ~1 s en sintetizarse; si suena menos que eso, hay hueco
    antes de la siguiente. Se juntan frases cortas: la 1ª pide >=35 caracteres (arranque
    rápido) y las demás >=110 (suenan más de lo que tardan en generarse)."""
    salida, acum = [], ""
    for p in partes:
        acum = (acum + " " + p).strip()
        if len(acum) >= (primera if not salida else resto):
            salida.append(acum)
            acum = ""
    if acum:
        if salida and len(acum) < 40:
            salida[-1] += " " + acum
        else:
            salida.append(acum)
    return salida or partes


class _Servicio:
    """Proceso edge-tts que se queda vivo entre frases (23-nov). Si falla o tarda, se
    mata y _una cae al método de siempre (un proceso por frase)."""
    lock = threading.Lock()
    proc = None

    @classmethod
    def _leer(cls, n):
        buf = b""
        while len(buf) < n:
            trozo = cls.proc.stdout.read(n - len(buf))
            if not trozo:
                raise RuntimeError("servicio edge cerrado")
            buf += trozo
        return buf

    @classmethod
    def _con_timeout(cls, funcion, espera):
        res = {}

        def hilo():
            try:
                res["v"] = funcion()
            except Exception as exc:  # noqa: BLE001
                res["e"] = exc
        t = threading.Thread(target=hilo, daemon=True)
        t.start()
        t.join(espera)
        if t.is_alive():
            cls.matar()
            raise RuntimeError("servicio edge: timeout")
        if "e" in res:
            cls.matar()
            raise res["e"]
        return res["v"]

    @classmethod
    def matar(cls):
        p, cls.proc = cls.proc, None
        if p is not None:
            try:
                p.kill()
            except OSError:
                pass

    @classmethod
    def _arrancar(cls, espera):
        cls.proc = subprocess.Popen([str(PY_EDGE), str(RAIZ / "edge_servicio.py")], stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    creationflags=SIN_VENTANA)
        cab = cls._con_timeout(lambda: cls._leer(5), espera)
        if cab[:1] != b"R":
            cls.matar()
            raise RuntimeError("servicio edge: arranque raro")

    @classmethod
    def mp3(cls, texto, voz, tono, espera):
        with cls.lock:
            if cls.proc is None or cls.proc.poll() is not None:
                cls._arrancar(max(espera, 10))
            cls.proc.stdin.write((json.dumps({"t": texto, "v": voz, "p": tono}) + "\n").encode("utf-8"))
            cls.proc.stdin.flush()

            def respuesta():
                cab = cls._leer(5)
                datos = cls._leer(int.from_bytes(cab[1:], "big"))
                return cab[:1], datos
            estado, datos = cls._con_timeout(respuesta, espera)
            if estado != b"O" or not datos:
                raise RuntimeError("servicio edge: " + datos.decode("utf-8", "replace")[:160])
            return datos


def calentar():
    """Arranca el servicio sin hablar (para que la primera frase no pague el arranque)."""
    try:
        with _Servicio.lock:
            if _Servicio.proc is None or _Servicio.proc.poll() is not None:
                _Servicio._arrancar(15)
    except Exception:  # noqa: BLE001
        pass


def _mp3(texto, voz, espera, tono):
    try:
        return _Servicio.mp3(texto, voz, tono, espera)
    except Exception:  # noqa: BLE001  - cae al método clásico
        r = subprocess.run([str(PY_EDGE), "-m", "edge_tts", "--voice", voz, f"--pitch={tono}", "--text", texto],
                           capture_output=True, timeout=espera, creationflags=SIN_VENTANA)
        if r.returncode != 0 or not r.stdout:
            raise RuntimeError("edge-tts: " + r.stderr.decode("utf-8", "replace")[-160:])
        return r.stdout


def _una(texto, voz, sr, espera, tono="+0Hz"):
    mp3 = subprocess.CompletedProcess([], 0, _mp3(texto, voz, espera, tono), b"")
    pcm = subprocess.run([_ffmpeg(), "-v", "error", "-i", "pipe:0", "-f", "s16le", "-ar", str(sr), "-ac", "1", "pipe:1"],
                         input=mp3.stdout, capture_output=True, timeout=espera, creationflags=SIN_VENTANA)
    if pcm.returncode != 0 or not pcm.stdout:
        raise RuntimeError("ffmpeg: " + pcm.stderr.decode("utf-8", "replace")[-160:])
    return pcm.stdout


def frases(texto, sr=22050):
    """Generador de trozos (audio float32,). Lanza excepción si falla ANTES del primer trozo."""
    cfg = config()
    voz = cfg.get("voz", "es-ES-AlvaroNeural")
    espera = float(cfg.get("espera", 15))
    vol = float(cfg.get("volumen", 0.9))
    partes = _unir(_partir(pronunciacion.para_eleven(texto)))
    # 23-nov 14:50: las frases se sintetizaban una a una al ir sonando (1 s de hueco entre
    # frases). Ahora se piden todas ya, en orden, y la siguiente se genera mientras suena la anterior.
    from concurrent.futures import ThreadPoolExecutor
    pool = ThreadPoolExecutor(max_workers=1)
    futuros = [pool.submit(_una, p, voz, sr, espera, cfg.get("tono", "+0Hz")) for p in partes]
    pool.shutdown(wait=False)
    for fut in futuros:
        datos = fut.result()
        datos = datos[: len(datos) - len(datos) % 2]
        todo = _recortar(np.frombuffer(datos, dtype="<i2").astype("float32") / 32768, sr)
        for i in range(0, len(todo), TROZO // 2):
            yield (todo[i:i + TROZO // 2] * vol,)


def _recortar(audio, sr, umbral=0.01, antes=0.05, despues=0.28):
    """27-nov: cada MP3 de Edge trae ~0,25 s de silencio delante y ~0,9 s detrás: entre
    trozo y trozo sonaba un hueco de ~1,15 s ("va a trompicones"). Se deja 0,05 s delante
    y 0,28 s detrás (pausa natural de fin de frase)."""
    v = int(sr * 0.02)
    n = len(audio) // v
    if n < 3:
        return audio
    r = np.sqrt((audio[: n * v].reshape(n, v) ** 2).mean(1))
    on = np.where(r > umbral)[0]
    if not len(on):
        return audio
    ini = max(0, on[0] * v - int(sr * antes))
    fin = min(len(audio), (on[-1] + 1) * v + int(sr * despues))
    # Edge mete ~1,1 s de silencio tras cada punto (medido 27-nov): suena a parones.
    # Silencios internos de más de PAUSA_MAX se dejan en PAUSA_MAX (mitad y mitad).
    callado = r <= umbral
    trozos, desde, i = [], ini, on[0]
    while i <= on[-1]:
        if callado[i]:
            j = i
            while j <= on[-1] and callado[j]:
                j += 1
            if (j - i) * v > PAUSA_MAX * sr:
                medio = int(PAUSA_MAX * sr / 2)
                trozos.append(audio[desde:i * v + medio])
                desde = j * v - medio
            i = j
        else:
            i += 1
    trozos.append(audio[desde:fin])
    return np.concatenate(trozos)
