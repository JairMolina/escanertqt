param([string]$Python='python')
$ErrorActionPreference='Stop'
$projectRoot=(Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
Push-Location $projectRoot
try {
    & $Python tools/build_base_catalog.py
    if ($LASTEXITCODE -ne 0) {throw 'Falló la generación del catálogo.'}
    & $Python -m PyInstaller --noconfirm --clean --onefile --windowed --name TQT_Programador_Bases `
        --paths $projectRoot --collect-all esptool --copy-metadata esptool `
        --add-data "$(Join-Path $PSScriptRoot 'bases');bases" `
        --distpath station/base_programmer/dist --workpath station/base_programmer/build `
        --specpath station/base_programmer station/base_programmer/app.py
    if ($LASTEXITCODE -ne 0) {throw 'Falló la compilación del ejecutable.'}
    $executable=Join-Path $PSScriptRoot 'dist\TQT_Programador_Bases.exe'
    $result=Join-Path $PSScriptRoot 'dist\self-test.json'
    $process=Start-Process -FilePath $executable -ArgumentList @('--self-test',('"'+$result+'"')) -WindowStyle Hidden -Wait -PassThru
    if ($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $result)) {throw 'Falló la autocomprobación del ejecutable.'}
    $check=Get-Content -LiteralPath $result -Raw | ConvertFrom-Json
    if (-not $check.ok -or $check.bases -ne 11 -or $check.hardware_writes -ne 0) {throw 'Autocomprobación incompleta.'}
    @{version=$check.version;bytes=(Get-Item -LiteralPath $executable).Length;sha256=(Get-FileHash -LiteralPath $executable -Algorithm SHA256).Hash.ToLower()} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'dist\release.json') -Encoding utf8
    Get-FileHash -LiteralPath $executable -Algorithm SHA256
    Get-Content -LiteralPath $result
} finally {Pop-Location}
