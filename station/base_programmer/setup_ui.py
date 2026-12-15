"""Asistente interactivo de preparación; nunca programa tarjetas."""
import os
import queue
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from station.base_programmer import setup_support as support


def run(source,version,parent=None):
    import tkinter as tk
    from tkinter import ttk,filedialog
    from serial.tools import list_ports
    root=tk.Toplevel(parent) if parent else tk.Tk()
    root.title('Instalar TQT · Preparar laptop');root.geometry('900x820');root.minsize(760,680)
    root.configure(bg='#0b1223')
    style=ttk.Style(root);style.theme_use('clam')
    style.configure('.',background='#0b1223',foreground='#e6eaf2',font=('Segoe UI',11))
    style.configure('TButton',background='#263550',foreground='#ffffff',padding=(12,8))
    style.configure('Primary.TButton',background='#e4ad36',foreground='#101725',font=('Segoe UI',11,'bold'))
    style.map('Primary.TButton',background=[('disabled','#536079'),('active','#f0bf57')])
    style.map('TCheckbutton',background=[('disabled','#0b1223')],foreground=[('disabled','#718098')])
    footer=ttk.Frame(root,padding=(20,10));footer.pack(side='bottom',fill='x')
    body=ttk.Frame(root);body.pack(fill='both',expand=True)
    canvas=tk.Canvas(body,bg='#0b1223',highlightthickness=0)
    scroll=ttk.Scrollbar(body,orient='vertical',command=canvas.yview);scroll.pack(side='right',fill='y')
    canvas.configure(yscrollcommand=scroll.set);canvas.pack(side='left',fill='both',expand=True)
    frame=ttk.Frame(canvas,padding=25);window=canvas.create_window((0,0),window=frame,anchor='nw')
    frame.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
    canvas.bind('<Configure>',lambda e:canvas.itemconfigure(window,width=e.width))
    root.bind('<MouseWheel>',lambda e:canvas.yview_scroll(int(-e.delta/120),'units'))
    ttk.Label(frame,text='Dejar esta laptop lista para TQT',font=('Segoe UI',22,'bold')).pack(anchor='w')
    ttk.Label(frame,text='Python, esptool y las 11 bases ya están incluidos. Este asistente prepara el acceso al programa y revisa J-Link.',wraplength=760).pack(anchor='w',pady=(10,17))
    base=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'TQT/ProgramadorBases'
    cache=base/'installers';events=queue.Queue();busy=False;installed=None;selected=None
    jlink_text=tk.StringVar();ports_text=tk.StringVar();status=tk.StringVar(value='Listo para revisar esta computadora.')
    def refresh():
        found=support.find_jlink()
        jlink_text.set('J-Link encontrado: '+str(found) if found else 'J-Link: falta instalarlo para programar STM32.')
        ports=list(list_ports.comports())
        ports_text.set('Puertos USB/serial: '+', '.join(p.device+' · '+p.description for p in ports) if ports else 'USB/serial: conecta el adaptador para comprobar su puerto. Sin un adaptador conectado no se puede confirmar su controlador.')
    ttk.Label(frame,textvariable=jlink_text,wraplength=760).pack(anchor='w',pady=5)
    ttk.Label(frame,textvariable=ports_text,wraplength=760).pack(anchor='w',pady=5)
    row=ttk.Frame(frame);row.pack(fill='x',pady=9)
    refresh_button=ttk.Button(row,text='Revisar de nuevo',command=refresh);refresh_button.pack(side='left')
    ttk.Button(row,text='Página oficial de J-Link',command=lambda:webbrowser.open(support.JLINK_URL)).pack(side='left',padx=9)
    accepted=tk.BooleanVar(value=False);desktop=tk.BooleanVar(value=True)
    ttk.Checkbutton(frame,text='He leído y acepto los términos de descarga de SEGGER en su página oficial.',variable=accepted).pack(anchor='w',pady=(7,2))
    ttk.Label(frame,text='La licencia de instalación y los permisos de Windows se muestran en el instalador original de SEGGER.',wraplength=760).pack(anchor='w',pady=(0,5))
    ttk.Checkbutton(frame,text='Crear acceso al Programador de bases TQT en el escritorio',variable=desktop).pack(anchor='w',pady=4)
    local_text=tk.StringVar(value='Si ya tienes el instalador oficial, puedes seleccionarlo y trabajar sin descargarlo de nuevo.')
    def pick():
        nonlocal selected
        path=filedialog.askopenfilename(parent=root,title='Instalador original J-Link de SEGGER',filetypes=[('Instalador Windows','*.exe')])
        if path:selected=Path(path);local_text.set('Instalador seleccionado: '+path)
    local_button=ttk.Button(frame,text='Usar instalador J-Link ya descargado…',command=pick);local_button.pack(anchor='w',pady=(6,3))
    ttk.Label(frame,textvariable=local_text,wraplength=760).pack(anchor='w')
    actions=ttk.Frame(footer);actions.pack(fill='x',pady=(5,10))
    log=tk.Text(frame,height=7,bg='#070d19',fg='#d4dfed',relief='flat',wrap='word',font=('Consolas',10),padx=10,pady=8)
    ttk.Label(footer,textvariable=status,wraplength=760,font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(0,8))
    log.pack(fill='both',expand=True);log.configure(state='disabled')
    def report(text):events.put(('log',str(text)))
    def cached_installer():
        candidates=[selected] if selected else []
        if getattr(sys,'frozen',False):candidates.append(Path(sys._MEIPASS)/'jlink/JLink_Windows_x86_64.exe')
        if source:candidates.append(Path(source).parent/'JLink_Windows_x86_64.exe')
        candidates.append(cache/'JLink_Windows_x86_64.exe')
        return next((p for p in candidates if p and p.is_file()),None)
    def work(install,download_only,agreed,shortcut):
        nonlocal installed
        try:
            if install:
                if not source:raise ValueError('Esta es una vista de desarrollo. Usa el ejecutable compilado para instalar.')
                report('Instalando el programa TQT para este usuario…')
                installed=support.install_program(source,base,version);support.shortcuts(installed,shortcut)
                report('Programa TQT instalado y copia verificada.')
            if download_only or not support.find_jlink():
                path=cached_installer()
                if path:
                    report('Verificando el instalador J-Link disponible…');support.verified_installer(path)
                else:path=support.download_jlink(cache,agreed,report)
                if download_only:
                    report('Instalador oficial guardado para uso sin Internet: '+str(path))
                else:
                    report('Se abrirá SEGGER. Completa su licencia y los permisos de Windows; TQT esperará a que termine.')
                    code=support.launch_jlink_installer(path)
                    if not support.find_jlink():raise RuntimeError('SEGGER terminó, pero no se encontró J-Link. Revisa la carpeta de instalación y pulsa Revisar de nuevo.')
                    report('J-Link encontrado después de instalar.'+(' Windows solicita reiniciar.' if code==3010 else ''))
            else:report('J-Link ya estaba disponible; se conserva su instalación.')
            events.put(('done','Preparación terminada.' if not download_only else 'Descarga verificada y guardada.'))
        except Exception as exc:report(str(exc));events.put(('done','Preparación pendiente: revisa el mensaje anterior.'))
    def start(install=True,download_only=False):
        nonlocal busy
        if busy:return
        if (download_only or not support.find_jlink()) and not cached_installer() and not accepted.get():
            status.set('Lee los términos en la página de SEGGER y marca su aceptación antes de descargar.');return
        busy=True
        for button in controls:button.configure(state='disabled')
        status.set('Preparando esta laptop…')
        threading.Thread(target=work,args=(install,download_only,accepted.get(),desktop.get()),daemon=True).start()
    install_button=ttk.Button(actions,text='Instalar TQT y preparar J-Link',style='Primary.TButton',command=start);install_button.pack(side='left')
    cache_button=ttk.Button(actions,text='Guardar J-Link para uso sin Internet',command=lambda:start(False,True));cache_button.pack(side='left',padx=8)
    def open_program():
        if installed and installed.is_file():
            subprocess.Popen([str(installed)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                             env=dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT='1'),
                             creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));root.destroy()
    open_button=ttk.Button(footer,text='Abrir Programador de bases',command=open_program,state='disabled');open_button.pack(anchor='e',pady=(5,0))
    controls=[install_button,cache_button,local_button,refresh_button]
    def pump():
        nonlocal busy
        while True:
            try:kind,text=events.get_nowait()
            except queue.Empty:break
            if kind=='log':
                status.set(text);log.configure(state='normal');log.insert('end',text+'\n');log.see('end');log.configure(state='disabled')
            else:
                busy=False;status.set(text);refresh()
                for button in controls:button.configure(state='normal')
                open_button.configure(state='normal' if installed else 'disabled')
        root.after(150,pump)
    def close():
        if busy:status.set('Espera a que termine la descarga o cierra el instalador de SEGGER para cancelar.');return
        root.destroy()
    root.protocol('WM_DELETE_WINDOW',close);refresh();root.after(150,pump)
    if not parent:root.mainloop()
    return root
