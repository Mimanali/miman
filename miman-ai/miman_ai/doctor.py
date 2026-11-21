"""Phase 1 - environment inspection. Run on the target PC:  python -m miman_ai.doctor

Reports Archicad installations, the running Archicad (JSON API + Tapir), Python, NVIDIA GPU / CUDA / VRAM,
RAM, disk space, Ollama and its models. Writes the report to <app dir>/doctor_report.json. Installs nothing.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from .config import app_dir


def _run(cmd: list[str], timeout=8) -> str | None:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout.strip()
    except Exception:
        return None


def _http_json(url: str, body: dict | None = None, timeout=3):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def archicad_installs() -> list[dict]:
    found = []
    roots = [Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "GRAPHISOFT",
             Path("/Applications/GRAPHISOFT")]
    for root in roots:
        if root.is_dir():
            for d in sorted(root.iterdir()):
                if "archicad" in d.name.lower():
                    exe = next((p for p in (d / "Archicad.exe", d / "ARCHICAD.exe") if p.exists()), None)
                    addons = d / "Add-Ons"
                    tapir = [p.name for p in addons.rglob("*apir*")] if addons.is_dir() else []
                    found.append({"folder": str(d), "exe": str(exe) if exe else None, "tapir_files": tapir[:5]})
    return found


def running_archicad() -> list[dict]:
    out = []
    for port in range(19723, 19744):
        try:
            _http_json(f"http://127.0.0.1:{port}", {"command": "API.IsAlive"}, timeout=0.5)
        except Exception:
            continue
        info = {"port": port}
        try:
            info["product"] = _http_json(f"http://127.0.0.1:{port}", {"command": "API.GetProductInfo"})["result"]
        except Exception as e:
            info["product_error"] = str(e)
        try:
            r = _http_json(f"http://127.0.0.1:{port}", {"command": "API.ExecuteAddOnCommand", "parameters": {
                "addOnCommandId": {"commandNamespace": "TapirCommand", "commandName": "GetAddOnVersion"},
                "addOnCommandParameters": {}}})
            info["tapir"] = r.get("result", {}).get("addOnCommandResponse")
        except Exception as e:
            info["tapir_error"] = f"Tapir not answering: {e}"
        out.append(info)
    return out


def gpu() -> dict:
    smi = shutil.which("nvidia-smi")
    if not smi:
        return {"nvidia_smi": False}
    q = _run([smi, "--query-gpu=name,memory.total,memory.used,driver_version", "--format=csv,noheader,nounits"])
    cuda = _run([smi])
    cv = None
    if cuda and "CUDA Version" in cuda:
        cv = cuda.split("CUDA Version:")[1].split()[0]
    gpus = []
    for line in (q or "").splitlines():
        name, tot, used, drv = [x.strip() for x in line.split(",")]
        gpus.append({"name": name, "vram_total_mb": int(tot), "vram_used_mb": int(used), "driver": drv})
    return {"nvidia_smi": True, "cuda_version": cv, "gpus": gpus}


def memory_disk() -> dict:
    res = {}
    try:
        import psutil
        vm = psutil.virtual_memory()
        res["ram_total_gb"] = round(vm.total / 2**30, 1)
        res["ram_available_gb"] = round(vm.available / 2**30, 1)
    except ImportError:
        res["ram"] = "install psutil for RAM info"
    du = shutil.disk_usage(Path.home())
    res["disk_free_gb"] = round(du.free / 2**30, 1)
    return res


def ollama() -> dict:
    exe = shutil.which("ollama")
    res = {"installed": bool(exe)}
    try:
        tags = _http_json("http://127.0.0.1:11434/api/tags")
        res["server_running"] = True
        res["models"] = [{"name": m["name"], "size_gb": round(m.get("size", 0) / 2**30, 1)} for m in tags.get("models", [])]
    except Exception:
        res["server_running"] = False
    return res


def report() -> dict:
    r = {
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "python": sys.version.split()[0],
        "python_exe": sys.executable,
        "archicad_installs": archicad_installs(),
        "archicad_running": running_archicad(),
        "gpu": gpu(),
        "memory_disk": memory_disk(),
        "ollama": ollama(),
    }
    advice = []
    if not r["archicad_running"]:
        advice.append("Open Archicad with a project (its JSON API answers on port 19723+).")
    elif not any("tapir" in a and a["tapir"] for a in r["archicad_running"]):
        advice.append("Install the free Tapir add-on (Tapir Installer) and restart Archicad: creating elements needs it.")
    if not r["ollama"]["installed"]:
        advice.append("Install Ollama (free, https://ollama.com/download) for the local AI models.")
    elif not r["ollama"].get("models"):
        advice.append("No local model yet: in MIMAN AI open Models and download the recommended ones.")
    g = r["gpu"]
    if g.get("gpus"):
        vram = g["gpus"][0]["vram_total_mb"]
        advice.append(f"GPU {g['gpus'][0]['name']} with {vram} MB VRAM: recommended profile "
                      + ("'8 GB' (7B models, Q4)." if vram >= 7500 else "'small' (3-4B models)."))
    else:
        advice.append("No NVIDIA GPU detected: models will run on CPU (slower). Use the 'small' profile.")
    r["advice"] = advice
    return r


def main():
    r = report()
    out = app_dir() / "doctor_report.json"
    out.write_text(json.dumps(r, indent=2), encoding="utf-8")
    print(json.dumps(r, indent=2))
    print(f"\nReport saved to {out}")


if __name__ == "__main__":
    main()
