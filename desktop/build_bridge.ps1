# Собирает автономный bridge.exe (Python + myai.core + зависимости) для Tauri-установщика.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$resources = Join-Path $PSScriptRoot "src-tauri\resources"
$work = Join-Path $PSScriptRoot "target\bridge_build"

if (Test-Path (Join-Path $resources "bridge")) {
  Remove-Item (Join-Path $resources "bridge") -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $resources | Out-Null

python -m PyInstaller `
  --noconfirm --clean --onedir --windowed `
  --name bridge `
  --distpath $resources `
  --workpath $work `
  --specpath $work `
  --paths $root `
  --hidden-import myai.bridge.server `
  --hidden-import myai.config `
  --hidden-import myai.core.database `
  --hidden-import myai.core.ollama `
  --hidden-import myai.core.diagnostics `
  --hidden-import myai.core.memory `
  --hidden-import myai.core.documents `
  --hidden-import myai.core.voice `
  --hidden-import myai.core.backup `
  --hidden-import myai.core.chat_archive `
  --hidden-import myai.core.chat_export `
  --hidden-import myai.core.updater `
  --hidden-import myai.capabilities `
  --hidden-import psutil `
  --hidden-import PIL.ImageGrab `
  --hidden-import vosk `
  --hidden-import sounddevice `
  --hidden-import tkinter `
  --hidden-import sqlite3 `
  --exclude-module PySide6 `
  --exclude-module matplotlib `
  --exclude-module scipy `
  --exclude-module pandas `
  --exclude-module IPython `
  --exclude-module numpy `
  --exclude-module qtpy `
  --exclude-module PyQt6 `
  (Join-Path $PSScriptRoot "bridge_entry.py")

$exe = Join-Path $resources "bridge\bridge.exe"
if (!(Test-Path $exe)) { throw "bridge.exe was not produced: $exe" }
Write-Host "Built autonomous Python bridge: $exe"
