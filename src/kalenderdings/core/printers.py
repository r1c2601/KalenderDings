from __future__ import annotations

import subprocess
import sys

SYSTEM_DEFAULT_PRINTER = "(Systemstandarddrucker)"


def list_installed_printers() -> list[str]:
    """Ermittelt installierte Drucker (Windows via PowerShell, sonst Systemstandard)."""
    printers = [SYSTEM_DEFAULT_PRINTER]
    if sys.platform != "win32":
        return printers
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-Printer | Select-Object -ExpandProperty Name"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if res.returncode == 0:
            for line in res.stdout.splitlines():
                name = line.strip()
                if name and name not in printers:
                    printers.append(name)
    except Exception:
        pass
    return printers
