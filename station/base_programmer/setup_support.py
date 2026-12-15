"""Preparación Windows por usuario y descarga oficial con consentimiento explícito."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

JLINK_URL='https://www.segger.com/downloads/jlink/JLink_Windows_x86_64.exe'
MAX_INSTALLER=256*1024*1024


def windows_shell(script,extra_env,**options):
    native=Path(os.environ.get('SystemRoot','C:/Windows'))/'System32/WindowsPowerShell/v1.0'
    env=dict(os.environ,**extra_env)
    # A PowerShell 7 parent may export incompatible modules to Windows PowerShell 5.1.
    env['PSModulePath']=str(native/'Modules')
    if options.get('text'):
        options.setdefault('encoding','utf-8');options.setdefault('errors','replace')
    prefix="$ErrorActionPreference='Stop';[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding;$OutputEncoding=[Console]::OutputEncoding;"
    return subprocess.run([str(native/'powershell.exe'),'-NoProfile','-NonInteractive','-Command',prefix+script],
        env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),**options)


def find_jlink():
    from firmware.r1_base_generica import programar_stm32 as stm
    try:return Path(stm.buscar_jlink())
    except SystemExit:pass
    root=Path(os.environ.get('USERPROFILE',str(Path.home())))/'SEGGER'
    paths=sorted(root.glob('JLink*/JLink.exe'),reverse=True)
    return paths[0] if paths else None


def require_official_url(url):
    parsed=urllib.parse.urlsplit(url)
    host=(parsed.hostname or '').lower()
    if parsed.scheme!='https' or parsed.username or parsed.password or parsed.port not in (None,443) or not (host=='segger.com' or host.endswith('.segger.com')):
        raise ValueError('La descarga debe permanecer en HTTPS y en un dominio oficial de SEGGER.')


class OfficialRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        require_official_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def signature(path):
    script="$s=Get-AuthenticodeSignature -LiteralPath $env:TQT_SIGNATURE_PATH; @{status=[string]$s.Status;subject=[string]$s.SignerCertificate.Subject} | ConvertTo-Json -Compress"
    result=windows_shell(script,dict(TQT_SIGNATURE_PATH=str(Path(path).resolve())),capture_output=True,text=True,timeout=60)
    if result.returncode:raise ValueError('Windows no pudo comprobar la firma del instalador.')
    data=json.loads(result.stdout.lstrip('\ufeff'))
    if data.get('status')!='Valid' or not re.search(r'(?:^|,)\s*(?:CN|O)=SEGGER Microcontroller GmbH(?:\s*&\s*Co\.?\s*KG)?(?:,|$)',data.get('subject',''),re.I):
        raise ValueError('El instalador no presenta una firma Windows válida de SEGGER. No se ejecutó.')
    return data


def verified_installer(path):
    path=Path(path)
    with path.open('rb') as f:
        if f.read(2)!=b'MZ':raise ValueError('El archivo no es un instalador ejecutable de Windows.')
    if not 1024*1024<path.stat().st_size<=MAX_INSTALLER:raise ValueError('Tamaño de instalador inválido.')
    signing=signature(path)
    return dict(bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),**signing)


def download_jlink(folder,accepted=False,progress=lambda text:None,opener=None):
    if accepted is not True:raise ValueError('Lee y acepta los términos de descarga de SEGGER antes de continuar.')
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    opener=opener or urllib.request.build_opener(OfficialRedirect())
    request=urllib.request.Request(JLINK_URL,data=urllib.parse.urlencode({'accept_license_agreement':'accepted','submit':'Download software'}).encode(),
        headers={'User-Agent':'TQT-Base-Setup/1.1.0','Content-Type':'application/x-www-form-urlencoded'})
    fd,temp=tempfile.mkstemp(prefix='segger-',suffix='.part',dir=folder);part=Path(temp)
    try:
        with os.fdopen(fd,'wb') as out,opener.open(request,timeout=45) as response:
            require_official_url(response.url)
            size=int(response.headers.get('Content-Length','0'))
            if size>MAX_INSTALLER:raise ValueError('El instalador excede el tamaño permitido.')
            total=0
            while True:
                data=response.read(256*1024)
                if not data:break
                if not total and not data.startswith(b'MZ'):raise ValueError('SEGGER devolvió una página en lugar del instalador; utiliza la descarga manual oficial.')
                total+=len(data)
                if total>MAX_INSTALLER:raise ValueError('El instalador excede el tamaño permitido.')
                out.write(data);progress('Descargando J-Link: '+str(total//(1024*1024))+' MB'+(' / '+str(size//(1024*1024))+' MB' if size else ''))
        progress('Comprobando la firma de SEGGER…')
        metadata=verified_installer(part)
        target=folder/'JLink_Windows_x86_64.exe'
        if target.exists():
            if hashlib.sha256(target.read_bytes()).hexdigest()==metadata['sha256']:part.unlink()
            else:target=folder/('JLink_Windows_x86_64_'+metadata['sha256'][:12]+'.exe');os.replace(part,target)
        else:os.replace(part,target)
        target.with_suffix('.json').write_text(json.dumps(dict(url=JLINK_URL,**metadata),indent=2),encoding='utf-8')
        return target
    finally:part.unlink(missing_ok=True)


def launch_jlink_installer(path):
    verified_installer(path)
    # Installer remains interactive: license, UAC and driver decisions belong to the operator.
    script="$p=Start-Process -FilePath $env:TQT_INSTALLER_PATH -ArgumentList @('-InstUSBDriver=1','-StartDLLUpdater=0','-UpdateExisting=0') -Wait -PassThru; exit $p.ExitCode"
    result=windows_shell(script,dict(TQT_INSTALLER_PATH=str(Path(path).resolve())),timeout=1800)
    if result.returncode not in (0,3010):raise RuntimeError('La instalación de J-Link no se completó (código '+str(result.returncode)+').')
    return result.returncode


def install_program(source,base,version):
    if not re.fullmatch(r'\d+\.\d+\.\d+',version):raise ValueError('Versión de instalación inválida.')
    source=Path(source).resolve();directory=Path(base)/'apps'/version;directory.mkdir(parents=True,exist_ok=True)
    target=directory/'TQT_Programador_Bases.exe';digest=hashlib.sha256(source.read_bytes()).hexdigest()
    if target.exists():
        if hashlib.sha256(target.read_bytes()).hexdigest()!=digest:raise ValueError('Ya existe otra compilación de esa versión; se conservó intacta.')
        return target
    fd,name=tempfile.mkstemp(prefix='tqt-',suffix='.part',dir=directory);os.close(fd)
    try:
        shutil.copyfile(source,name)
        if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=digest:raise ValueError('La copia del programa no coincide con su SHA-256.')
        os.replace(name,target)
    finally:Path(name).unlink(missing_ok=True)
    return target


def shortcuts(target,desktop=True):
    script="""$w=New-Object -ComObject WScript.Shell
$start=Join-Path ([Environment]::GetFolderPath('Programs')) 'TQT'
New-Item -ItemType Directory -Path $start -Force | Out-Null
$folders=@($start)
if ($env:TQT_DESKTOP_SHORTCUT -eq '1') {$folders+=([Environment]::GetFolderPath('Desktop'))}
foreach ($folder in $folders) {$l=$w.CreateShortcut((Join-Path $folder 'Programador de bases TQT.lnk'));$l.TargetPath=$env:TQT_PROGRAM_PATH;$l.WorkingDirectory=(Split-Path -LiteralPath $env:TQT_PROGRAM_PATH);$l.Description='Programador de bases TQT';$l.IconLocation=$env:TQT_PROGRAM_PATH;$l.Save()}
"""
    p=windows_shell(script,dict(TQT_PROGRAM_PATH=str(target),TQT_DESKTOP_SHORTCUT='1' if desktop else '0'),timeout=30,capture_output=True,text=True)
    if p.returncode:raise RuntimeError('Programa copiado; Windows no pudo crear el acceso directo: '+p.stderr[-300:])
