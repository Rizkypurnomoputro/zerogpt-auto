import os, sys
from pathlib import Path

base = Path(__file__).parent
os.chdir(base)
if sys.stdout is None:  # tanpa terminal, catat ke file
    sys.stdout = sys.stderr = open(base / "log.txt", "a", encoding="utf-8", buffering=1)

import webview
from app import app

webview.settings["ALLOW_DOWNLOADS"] = True
webview.create_window("Cek ZeroGPT", app, width=720, height=780)
webview.start()
