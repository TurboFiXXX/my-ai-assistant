# Копирует модель распознавания речи в ресурсы Tauri-установщика.
$ErrorActionPreference = "Stop"
$source = Join-Path $PSScriptRoot "models\vosk-model-small-ru-0.22"
$target = Join-Path $PSScriptRoot "src-tauri\resources\vosk-model-small-ru-0.22"

if (!(Test-Path (Join-Path $source "am"))) {
  throw "Vosk model source not found: $source"
}
New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
if (Test-Path $target) { Remove-Item $target -Recurse -Force }
Copy-Item -Path $source -Destination $target -Recurse -Force
Write-Host "Prepared Vosk model resource: $target"
