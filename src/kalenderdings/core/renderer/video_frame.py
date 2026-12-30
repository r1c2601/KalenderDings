from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


def find_ffmpeg_binary(custom_path: str = "") -> str | None:
    """Sucht ffmpeg (zuerst benutzerdefinierter Pfad, dann System-PATH)."""
    if custom_path.strip():
        p = Path(custom_path.strip())
        if p.exists() and p.is_file():
            return str(p)
    return shutil.which("ffmpeg")


def find_ffprobe_binary(ffmpeg_bin: str | None = None) -> str | None:
    if ffmpeg_bin:
        cand = Path(ffmpeg_bin).with_name("ffprobe.exe" if ffmpeg_bin.lower().endswith(".exe") else "ffprobe")
        if cand.exists():
            return str(cand)
    return shutil.which("ffprobe")


def probe_video_duration_sec(video_path: Path, ffmpeg_bin: str | None = None) -> float:
    """Ermittelt die Videolänge in Sekunden (Fallback: 60.0s falls ffprobe fehlt)."""
    probe = find_ffprobe_binary(ffmpeg_bin)
    if not probe or not video_path.exists():
        return 60.0
    try:
        res = subprocess.run(
            [probe, "-v", "quiet", "-print_format", "json", "-show_format", str(video_path)],
            capture_output=True,
            text=True,
            timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if res.returncode == 0:
            data = json.loads(res.stdout)
            dur = float((data.get("format") or {}).get("duration", 60.0))
            return max(0.5, dur)
    except Exception:
        pass
    return 60.0


def extract_video_frame(
    video_path: Path,
    timestamp_sec: float,
    output_png: Path,
    ffmpeg_bin: str | None = None,
    max_width: int | None = None,
) -> Path:
    """Extrahiert exakt ein Einzelbild (PNG) an timestamp_sec aus einem Video via ffmpeg."""
    ff = ffmpeg_bin or find_ffmpeg_binary()
    if not ff:
        raise RuntimeError(
            "ffmpeg wurde nicht gefunden. Bitte ffmpeg installieren (z. B. `winget install Gyan.FFmpeg`) "
            "und im System-PATH verfügbar machen."
        )
    if not video_path.exists():
        raise FileNotFoundError(f"Videodatei nicht gefunden: {video_path}")

    output_png.parent.mkdir(parents=True, exist_ok=True)
    ts = max(0.0, float(timestamp_sec))
    cmd = [ff, "-y", "-ss", f"{ts:.3f}", "-i", str(video_path), "-frames:v", "1"]
    if max_width and max_width > 64:
        cmd.extend(["-vf", f"scale='min({int(max_width)},iw)':-2"])
    cmd.append(str(output_png))

    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=20,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if res.returncode != 0 or not output_png.exists():
        err = (res.stderr or "").strip().splitlines()[-1:] or ["Unbekannter ffmpeg-Fehler"]
        raise RuntimeError(f"Frame-Extraktion fehlgeschlagen: {err[0]}")
    return output_png
