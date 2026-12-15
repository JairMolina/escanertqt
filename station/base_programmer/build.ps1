param([string]$Python='python',[string]$JLinkInstaller='')
$ErrorActionPreference='Stop'
$projectRoot=(Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
Push-Location $projectRoot
try {
    $bundleExtra=@()
    $distFolder=Join-Path $PSScriptRoot 'dist'
    if ($JLinkInstaller) {
        $jlinkPath=(Resolve-Path -LiteralPath $JLinkInstaller).Path
        $validate='import sys,json; from pathlib import Path; from station.base_programmer.setup_support import verified_installer; print(json.dumps(verified_installer(Path(sys.argv[1]))))'
        & $Python -c $validate $jlinkPath
        if ($LASTEXITCODE -ne 0) {throw 'El instalador J-Link no pasó la validación de firma.'}
        $jlinkHash=(Get-FileHash -LiteralPath $jlinkPath -Algorithm SHA256).Hash.ToLower()
        $vendorFolder=Join-Path $PSScriptRoot ('vendor\'+$jlinkHash)
        New-Item -ItemType Directory -Path $vendorFolder -Force | Out-Null
        Copy-Item -LiteralPath $jlinkPath -Destination (Join-Path $vendorFolder 'JLink_Windows_x86_64.exe')
        $bundleExtra=@('--add-data',($vendorFolder+';jlink'))
        $distFolder=Join-Path $PSScriptRoot 'private-dist'
    }
    & $Python tools/build_base_catalog.py
    if ($LASTEXITCODE -ne 0) {throw 'Falló la generación del catálogo.'}
    & $Python -m PyInstaller --noconfirm --clean --onefile --windowed --name TQT_Programador_Bases `
        --paths $projectRoot --collect-all esptool --copy-metadata esptool `
        --add-data "$(Join-Path $PSScriptRoot 'bases');bases" `
        --distpath $distFolder --workpath station/base_programmer/build `
        --specpath station/base_programmer @bundleExtra station/base_programmer/app.py
    if ($LASTEXITCODE -ne 0) {throw 'Falló la compilación del ejecutable.'}
    $executable=Join-Path $distFolder 'TQT_Programador_Bases.exe'
    $result=Join-Path $distFolder 'self-test.json'
    $process=Start-Process -FilePath $executable -ArgumentList @('--self-test',('"'+$result+'"')) -WindowStyle Hidden -Wait -PassThru
    if ($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $result)) {throw 'Falló la autocomprobación del ejecutable.'}
    $check=Get-Content -LiteralPath $result -Raw | ConvertFrom-Json
    if (-not $check.ok -or $check.bases -ne 11 -or $check.hardware_writes -ne 0) {throw 'Autocomprobación incompleta.'}
    @{version=$check.version;setup=$true;private_payload=[bool]$JLinkInstaller;bytes=(Get-Item -LiteralPath $executable).Length;sha256=(Get-FileHash -LiteralPath $executable -Algorithm SHA256).Hash.ToLower()} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $distFolder 'release.json') -Encoding utf8
    Get-FileHash -LiteralPath $executable -Algorithm SHA256
    Get-Content -LiteralPath $result
} finally {Pop-Location}
