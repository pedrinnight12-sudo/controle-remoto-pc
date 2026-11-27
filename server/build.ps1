# Gera dist\ControleRemotoPC\ControleRemotoPC.exe (pasta pronta, sem precisar de Python).
# Uso: powershell -ExecutionPolicy Bypass -File server\build.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python -m pip install -q -r requirements.txt
python -m PyInstaller --noconfirm --clean --onedir --noconsole --name ControleRemotoPC `
  --icon icone.ico --add-data "..\web;web" --distpath ..\dist --workpath ..\build main.py
# FFmpeg fica ao lado do .exe (é grande demais para ir dentro).
$ff = Get-Command ffmpeg -ErrorAction SilentlyContinue
if (-not $ff) { throw "FFmpeg não encontrado. Instale com: winget install Gyan.FFmpeg" }
$alvo = (Get-Item $ff.Source).Target
if (-not $alvo) { $alvo = $ff.Source }
Copy-Item $alvo ..\dist\ControleRemotoPC\ffmpeg.exe -Force
Write-Host "Pronto: dist\ControleRemotoPC\ControleRemotoPC.exe"
