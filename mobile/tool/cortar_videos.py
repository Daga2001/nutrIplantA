#!/usr/bin/env python3
"""Saca de la grabación del robot un video por historia y las capturas.

Uso: python3 tool/cortar_videos.py CARPETA

La CARPETA la llena tool/robot_android.sh con EVIDENCIA=1: los tramos grabados
(robot_N.mp4), la hora en que empezó cada uno (tramos.txt) y el registro de la
prueba (robot.log), con la hora en que empieza cada historia y en que se pide
cada captura (integration_test/evidencia.dart). Necesita ffmpeg y ffprobe.
"""
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path


def duracion(video: Path) -> float:
    salida = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
        capture_output=True, text=True, check=True)
    return float(salida.stdout)


def main(carpeta: Path) -> None:
    registro = (carpeta / "robot.log").read_text(errors="replace")
    avisos = [(int(ms) / 1000, codigo) for ms, codigo in re.findall(r"EVIDENCIA (\d+) (\w+)", registro)]
    tramos = []
    for linea in (carpeta / "tramos.txt").read_text().splitlines():
        nombre, inicio = linea.split()
        video = carpeta / nombre
        if video.exists() and video.stat().st_size:
            tramos.append((video, float(inicio), float(inicio) + duracion(video)))

    partes = defaultdict(list)
    for (desde, codigo), (hasta, _) in zip(avisos, avisos[1:]):
        if codigo == "FIN":
            continue
        for video, inicio, fin in tramos:
            a, b = max(desde, inicio), min(hasta, fin)
            if b - a > 0.2:
                partes[codigo].append((video, a - inicio, b - inicio))

    for codigo, cortes in sorted(partes.items()):
        entradas, filtros = [], []
        for i, (video, a, b) in enumerate(cortes):
            entradas += ["-i", str(video)]
            filtros.append(f"[{i}:v]fps=30,trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS,scale=720:-2[v{i}]")
        union = "".join(f"[v{i}]" for i in range(len(cortes))) + f"concat=n={len(cortes)}:v=1[v]"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", *entradas, "-filter_complex", ";".join([*filtros, union]),
             "-map", "[v]", "-c:v", "libx264", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
             str(carpeta / f"{codigo}.mp4")], check=True)
        print(f"{codigo}.mp4: {sum(b - a for _, a, b in cortes):.0f} segundos")

    # Medio segundo después del aviso la pantalla ya está quieta.
    capturas = carpeta / "capturas"
    capturas.mkdir(exist_ok=True)
    for ms, nombre in re.findall(r"CAPTURA (\d+) (\w+)", registro):
        momento = int(ms) / 1000 + 0.5
        for video, inicio, fin in tramos:
            if inicio <= momento <= fin:
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vf",
                                f"fps=30,trim=start={momento - inicio:.3f}", "-frames:v", "1",
                                str(capturas / f"{nombre}.png")], check=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
