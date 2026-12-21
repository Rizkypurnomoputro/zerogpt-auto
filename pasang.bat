@echo off
cd /d "%~dp0"
pip install -r requirements.txt
python -m playwright install chromium
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Cek ZeroGPT.lnk');$s.TargetPath='%~dp0app_pc.pyw';$s.WorkingDirectory='%~dp0.';$s.IconLocation='%~dp0ikon.ico';$s.Save()"
pause
