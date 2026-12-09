param(
    [Parameter(Mandatory=$true)][ValidatePattern('^COM[1-9][0-9]*$')][string]$Puerto,
    [ValidateSet(115200,230400,460800,921600)][int]$Baudios=460800,
    [ValidateSet("Manual","Automatico")][string]$Modo="Automatico",
    [switch]$Comprobar
)
# v1.4.135: ESP32 de la R1 (HW 3.0) con la base GENERICA 5.0 (TQT-R1-V30-XXXX, sin clave), una tarjeta tras otra.
# Igual que la base generica de la R2: despues, en la web, «Actualizar ESP32 por Bluetooth» le asigna su nombre y su clave.
$ErrorActionPreference='Stop'

function Test-BaseDownloadBootText {
    param([string]$Texto)
    # Solo el mensaje ROM completo; un reset normal o un fragmento no autorizan la grabacion.
    return ($Texto -match '(?m)^boot:0x3\b|(?m)^rst:[^\r\n]*\bboot:0x3\b') -and
        ($Texto -match '(?m)^waiting for download\r?$')
}

function Wait-BaseDownloadBoot {
    param([string]$NombrePuerto)
    $bootPort=New-Object System.IO.Ports.SerialPort $NombrePuerto,115200,([System.IO.Ports.Parity]::None),8,([System.IO.Ports.StopBits]::One)
    $bootPort.DtrEnable=$false
    $bootPort.RtsEnable=$false
    $bootPort.Handshake=[System.IO.Ports.Handshake]::None
    $bootPort.ReadTimeout=250
    try {
        $bootPort.Open()
        # No reutilizar el mensaje que quedo de la tarjeta anterior.
        $bootPort.DiscardInBuffer()
        Write-Host ('Esperando NUEVO BOOT en '+$NombrePuerto+' (115200). Conecta UNA R1 y pulsa BOOT+RESET. Ctrl+C para salir.')
        $bootText=''
        while ($true) {
            try { $bootText += $bootPort.ReadLine()+"`n" }
            catch [System.TimeoutException] { continue }
            if (Test-BaseDownloadBootText $bootText) {
                Write-Host 'DOWNLOAD_BOOT detectado. Comenzando grabacion automaticamente...'
                return
            }
            if ($bootText.Length -gt 8192) { $bootText=$bootText.Substring($bootText.Length-4096) }
        }
    } finally {
        # esptool necesita acceso exclusivo: liberar incluso al cancelar o desconectar el USB.
        if ($bootPort.IsOpen) { $bootPort.Close() }
        $bootPort.Dispose()
    }
}

$manifest=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'MANIFIESTO_HW30.json') -Raw | ConvertFrom-Json
$baseImage=Join-Path $PSScriptRoot $manifest.esp32.archivo
if (-not (Test-Path -LiteralPath $baseImage)) {throw ('No se encontro '+$manifest.esp32.archivo+' junto a este script.')}
if ((Get-FileHash -LiteralPath $baseImage -Algorithm SHA256).Hash.ToLower() -ne $manifest.esp32.sha256) {throw 'El BIN cambio; no se graba una base distinta a la del manifiesto.'}
$baseTools=Join-Path $env:USERPROFILE 'AppData\Local\Arduino15\packages\esp32\tools\esptool_py'
$baseTool=Get-ChildItem -LiteralPath $baseTools -Directory | Sort-Object {[version]$_.Name} -Descending |
    ForEach-Object {Join-Path $_.FullName 'esptool.exe'} | Where-Object {Test-Path -LiteralPath $_} | Select-Object -First 1
if (-not $baseTool) {throw 'Falta esptool; instala las herramientas ESP32 de Arduino antes de trabajar offline.'}
Write-Host ('Base generica R1 '+$manifest.esp32.nombre+' FW '+$manifest.esp32.fw+' verificada. Puerto: '+$Puerto+'; velocidad: '+$Baudios+'; modo: '+$Modo)
if ($Comprobar) {Write-Host 'Comprobacion terminada sin abrir el puerto ni grabar hardware.';return}
$ok=0
while ($true) {
    if ($Modo -eq 'Automatico') {
        Wait-BaseDownloadBoot -NombrePuerto $Puerto
    } else {
        $baseAnswer=Read-Host 'Conecta UNA R1 en BOOT+RESET. ENTER para grabar; S para salir'
        if ($baseAnswer -match '^(s|salir)$') {break}
    }
    # Borrado completo: quita la clave o el perfil que dejara un ESP32 anterior (NVS «tqt-enroll»).
    & $baseTool --chip esp32 --port $Puerto --baud $Baudios --before no-reset --after no-reset write-flash --erase-all 0x0 $baseImage
    if ($LASTEXITCODE -eq 0) {
        $ok++
        Write-Host ('Grabacion y hash verificados ('+$ok+' en esta sesion). Libera BOOT, reinicia y cambia a la siguiente R1.')
    } else {
        Write-Host 'Fallo la grabacion: no se confirma esta tarjeta. Revisa contactos y modo BOOT antes de reintentar.'
        if ($Modo -eq 'Automatico') {
            Write-Host 'La sesion sigue abierta. Corrige los contactos y genera un NUEVO BOOT+RESET para volver a intentar o cambiar de tarjeta.'
            continue
        }
    }
}
