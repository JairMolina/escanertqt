"""Entrada del ejecutable Windows, interfaz y proceso aislado esptool."""
import json
import os
import queue
import sys
import threading
import time
from pathlib import Path

if not getattr(sys,'frozen',False): sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from station.base_programmer import core
from station.base_programmer import detection,live

VERSION='1.2.0'


def resources():
    return Path(sys._MEIPASS)/'bases' if getattr(sys,'frozen',False) else Path(__file__).with_name('bases')


def reserve_session():
    if os.name!='nt': return True
    import ctypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateMutexW.restype=ctypes.c_void_p
    kernel.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_bool,ctypes.c_wchar_p]
    handle=kernel.CreateMutexW(None,False,'Local\\TQTBaseProgrammer')
    if not handle: raise OSError('No se pudo reservar la sesión local.')
    return ctypes.get_last_error()!=183


def main():
    if len(sys.argv)>2 and sys.argv[1]=='--esp-worker':
        import esptool
        with Path(sys.argv[2]).open('w',encoding='utf-8',buffering=1) as out:
            sys.stdout=sys.stderr=out
            try: esptool.main(sys.argv[3:])
            except SystemExit: raise
            except Exception as exc:
                print(type(exc).__name__+': '+str(exc)); return 1
        return 0
    if '--self-test' in sys.argv:
        import esptool
        import serial
        import tkinter
        data=core.catalog(resources())
        result=dict(ok=True,version=VERSION,bases=len(data['items']),esptool=esptool.__version__,
                    tkinter=tkinter.Tcl().eval('info patchlevel'),hardware_writes=0,setup=True)
        index=sys.argv.index('--self-test')
        if len(sys.argv)>index+1: Path(sys.argv[index+1]).write_text(json.dumps(result,indent=2),encoding='utf-8')
        elif sys.stdout: print(json.dumps(result))
        return 0
    if '--setup' in sys.argv or (getattr(sys,'frozen',False) and Path(sys.executable).stem.startswith('Instalar_TQT_Bases')):
        from station.base_programmer import setup_ui
        setup_ui.run(Path(sys.executable) if getattr(sys,'frozen',False) else None,VERSION)
        return 0
    import tkinter as tk
    from tkinter import ttk
    from serial.tools import list_ports
    if not reserve_session():
        from tkinter import messagebox
        root=tk.Tk(); root.withdraw()
        messagebox.showinfo('Programador de bases TQT','El programador ya está abierto. Usa esa ventana para continuar.')
        root.destroy();return 0
    root=tk.Tk(); root.title('TQT · Programador de bases '+VERSION); root.geometry('900x830'); root.minsize(760,740)
    root.configure(bg='#0b1223')
    style=ttk.Style(root); style.theme_use('clam')
    style.configure('.',background='#0b1223',foreground='#e6eaf2',font=('Segoe UI',11))
    style.configure('TCombobox',fieldbackground='#17223a',background='#17223a',foreground='#e6eaf2',padding=8)
    style.map('TCombobox',fieldbackground=[('readonly','#17223a')],selectbackground=[('readonly','#17223a')],selectforeground=[('readonly','#ffffff')])
    style.configure('TButton',background='#263550',foreground='#ffffff',padding=(15,9))
    style.configure('Primary.TButton',background='#e4ad36',foreground='#101725',font=('Segoe UI',11,'bold'))
    style.map('Primary.TButton',background=[('disabled','#536079'),('active','#f0bf57')])
    style.configure('TCheckbutton',padding=(0,5))
    style.map('TCheckbutton',background=[('disabled','#0b1223'),('active','#0b1223')],foreground=[('disabled','#718098')])
    style.configure('Title.TLabel',font=('Segoe UI',23,'bold'))
    style.configure('Muted.TLabel',foreground='#acb9cc')
    style.configure('TProgressbar',background='#e4ad36',troughcolor='#17223a',bordercolor='#263550',lightcolor='#e4ad36',darkcolor='#e4ad36')
    frame=ttk.Frame(root,padding=22); frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='Programador de bases TQT',style='Title.TLabel').pack(anchor='w')
    ttk.Label(frame,text='Conecta la tarjeta. Detectamos su puerto y consultamos su identidad antes de preparar la base.',style='Muted.TLabel',wraplength=810).pack(anchor='w',pady=(5,10))
    try: data=core.catalog(resources())
    except Exception as exc:
        ttk.Label(frame,text='No se puede cargar el catálogo: '+str(exc),wraplength=780).pack(); root.mainloop(); return 1
    row=ttk.Frame(frame); row.pack(fill='x')
    card=tk.StringVar(); hw=tk.StringVar(); part=tk.StringVar(); port=tk.StringVar()
    widgets=[]
    def combo(parent,label,var,values,width):
        field=ttk.Frame(parent); field.pack(side='left',fill='x',expand=True,padx=(0,14))
        ttk.Label(field,text=label,style='Muted.TLabel').pack(anchor='w',pady=(0,7))
        box=ttk.Combobox(field,textvariable=var,values=values,state='readonly',width=width); box.pack(fill='x'); widgets.append(box); return box
    card_box=combo(row,'1 · Tarjeta',card,['R1','R2','R3'],12)
    hw_box=combo(row,'2 · Hardware (HW)',hw,[],12)
    part_box=combo(row,'3 · Parte a grabar',part,[],22)
    info=tk.StringVar(); ttk.Label(frame,textvariable=info,wraplength=810).pack(anchor='w',pady=(17,12))
    conn=ttk.Frame(frame); conn.pack(fill='x')
    port_box=combo(conn,'Puerto USB del ESP32',port,[],22)
    def ports():
        found=list(list_ports.comports());choices=[p.device for p in found];port_box['values']=choices
        if port.get() not in choices:port.set(detection.port_choice(found))
    refresh=ttk.Button(conn,text='Actualizar puertos',command=lambda:detect()); refresh.pack(side='left',pady=(23,0)); widgets.append(refresh)
    ttk.Label(frame,text='J-Link: se detecta la instalación de SEGGER o STM32CubeIDE. ESP32: usa BOOT + RESET después de iniciar.',style='Muted.TLabel',wraplength=810).pack(anchor='w',pady=(13,8))
    detect_row=ttk.Frame(frame);detect_row.pack(fill='x',pady=(0,6))
    detect_text=tk.StringVar(value='Buscando conexiones…')
    ttk.Label(detect_row,textvariable=detect_text,wraplength=595,style='Muted.TLabel').pack(side='left',fill='x',expand=True)
    series=tk.BooleanVar(value=True); erase=tk.BooleanVar(value=False)
    series_box=ttk.Checkbutton(frame,text='Programar en serie con el mismo modelo y HW',variable=series); series_box.pack(anchor='w'); widgets.append(series_box)
    erase_box=ttk.Checkbutton(frame,text='Preparar ESP32 como nuevo: borrar configuración e identidad anteriores',variable=erase); erase_box.pack(anchor='w'); widgets.append(erase_box)
    status=tk.StringVar(value='Listo · las bases y sus hashes están verificados.')
    ttk.Label(frame,textvariable=status,wraplength=810,font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(13,9))
    phase=tk.StringVar(value='Listo para identificar la tarjeta')
    ttk.Label(frame,textvariable=phase,style='Muted.TLabel').pack(anchor='w')
    bar=ttk.Progressbar(frame,mode='determinate',maximum=100,value=0);bar.pack(fill='x',pady=(4,9))
    actions=ttk.Frame(frame); actions.pack(fill='x',pady=(0,13))
    events=queue.Queue(); stop=threading.Event(); busy=False; closing=False;detecting=False;detect_stop=threading.Event()
    logs=tk.Text(frame,bg='#070d19',fg='#d4dfed',insertbackground='#ffffff',relief='flat',font=('Consolas',10),wrap='word',height=11,padx=14,pady=12)
    logs.pack(fill='both',expand=True)
    logs.configure(state='disabled')
    def selected():
        return next((i for i in data['items'] if (i['card'],i['hw'],i['chip'])==(card.get(),hw.get(),part.get().split(' · ')[0])),None)
    def changed(_=None):
        if _ is not None:detect_text.set('Selección manual: comprueba el modelo y HW impresos en la tarjeta.')
        values=sorted({i['hw'] for i in data['items'] if i['card']==card.get()})
        hw_box['values']=values
        if hw.get() not in values: hw.set(values[0] if len(values)==1 else '')
        chips=[i['chip'] for i in data['items'] if (i['card'],i['hw'])==(card.get(),hw.get())]
        options=[c+(' · J-Link' if c=='STM32' else ' · USB') for c in chips]
        part_box['values']=options
        if part.get() not in options:part.set(next((o for o in options if o.startswith('ESP32') and port.get()),options[0] if options else ''))
        item=selected()
        info.set('FW base · '+item['card']+' · HW '+item['hw']+' · '+item['chip']+'\n'+item['next_step'] if item else 'Si no hay identidad disponible, selecciona tarjeta y HW impresos en la PCB.')
        is_esp=not item or item['chip']=='ESP32';port_box.configure(state='readonly' if is_esp else 'disabled');erase_box.configure(state='normal' if item and item['chip']=='ESP32' else 'disabled')
    for box in (card_box,hw_box,part_box): box.bind('<<ComboboxSelected>>',changed)
    def log(text): events.put(('log',str(text)))
    def work(item,com,mode,folder):
        try:
            def record(text):
                with (folder/'sesion.log').open('a',encoding='utf-8') as f: f.write(time.strftime('%H:%M:%S')+' '+text+'\n')
                log(text)
            core.run(resources(),item,com,mode,stop,record,folder)
            events.put(('done','Sesión terminada.'))
        except core.Cancelled: events.put(('done','Sesión detenida antes de la siguiente grabación.'))
        except (Exception,SystemExit) as exc:
            log('✗ '+str(exc)); events.put(('done','No se confirmó la tarjeta. Revisa el diagnóstico y vuelve a iniciar.'))
    def start():
        nonlocal busy
        item=selected()
        if not item:status.set('Falta identificar tarjeta, HW o micro. Pulsa Detectar o completa los campos.');return
        if detecting:status.set('Espera a que termine la consulta de identidad.');return
        if item['chip']=='ESP32' and not erase.get(): status.set('Marca la preparación como nuevo: la base ESP32 borra su configuración anterior.'); return
        if item['chip']=='ESP32' and not port.get(): status.set('Selecciona el puerto COM del ESP32.'); return
        try: core.image(resources(),item)
        except Exception as exc: status.set(str(exc)); return
        folder=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'TQT/ProgramadorBases/logs'/time.strftime('%Y%m%d-%H%M%S')
        folder.mkdir(parents=True,exist_ok=True)
        busy=True; stop.clear()
        for widget in widgets: widget.configure(state='disabled')
        start_button.configure(state='disabled'); stop_button.configure(state='normal')
        status.set('Sesión activa · '+item['card']+' HW '+item['hw']+' · '+item['chip'])
        phase.set('Preparando la sesión');bar.configure(mode='indeterminate');bar.start(12)
        log('Diagnóstico local: '+str(folder))
        threading.Thread(target=work,args=(dict(item),port.get(),series.get(),folder),daemon=True).start()
    def stopping():
        stop.set(); status.set('Terminando después de esta tarjeta. Mantén alimentación hasta confirmar el resultado.')
    start_button=ttk.Button(actions,text='Iniciar programación',style='Primary.TButton',command=start); start_button.pack(side='left')
    stop_button=ttk.Button(actions,text='Terminar sesión',command=stopping,state='disabled'); stop_button.pack(side='left',padx=10)
    def setup_laptop():
        from station.base_programmer import setup_ui
        setup_ui.run(Path(sys.executable) if getattr(sys,'frozen',False) else None,VERSION,root)
    setup_button=ttk.Button(actions,text='Preparar laptop',command=setup_laptop);setup_button.pack(side='right');widgets.append(setup_button)
    def detect():
        nonlocal detecting
        if busy or detecting:return
        ports();card.set('');hw.set('');part.set('');changed()
        if not port.get():
            detect_text.set('Sin puerto único: conecta el USB o elige el COM y pulsa Detectar. Para J-Link, selecciona tarjeta/HW.');return
        detecting=True;detect_stop.clear();detect_button.configure(state='disabled');start_button.configure(state='disabled')
        for control in (card_box,hw_box,part_box,port_box,refresh):control.configure(state='disabled')
        detect_text.set('Consultando INFO en '+port.get()+'… Si acaba de arrancar, espera unos segundos.')
        def query(com):
            try:found=detection.probe(com,data['items'],detect_stop);events.put(('detected',(found,'')))
            except Exception as exc:events.put(('detected',(None,str(exc))))
        threading.Thread(target=query,args=(port.get(),),daemon=True).start()
    detect_button=ttk.Button(detect_row,text='Detectar tarjeta',command=detect);detect_button.pack(side='right',padx=(8,0));widgets.append(detect_button)
    port_box.bind('<<ComboboxSelected>>',lambda _:detect())
    known_ports=tuple(p.device for p in list_ports.comports())
    def watch_ports():
        nonlocal known_ports
        if not busy and not detecting:
            current=tuple(p.device for p in list_ports.comports())
            if current!=known_ports:known_ports=current;detect()
        root.after(1800,watch_ports)
    def pump():
        nonlocal busy,detecting
        while True:
            try: kind,text=events.get_nowait()
            except queue.Empty: break
            if kind=='log':
                logs.configure(state='normal'); logs.insert('end',text+'\n'); logs.see('end'); logs.configure(state='disabled')
                current=live.progress(text)
                if current:
                    label,value=current;phase.set(label);bar.stop()
                    bar.configure(mode='indeterminate' if value is None else 'determinate',value=value or 0)
                    if value is None and busy:bar.start(12)
            elif kind=='detected':
                detecting=False;detect_button.configure(state='normal');start_button.configure(state='normal')
                for control in (card_box,hw_box,part_box,port_box):control.configure(state='readonly')
                refresh.configure(state='normal')
                found,error=text
                if found:
                    card.set(found['card']);hw.set(found['hw']);part.set('ESP32 · USB');changed()
                    detect_text.set('Identificada por firmware: '+found['card']+' · HW '+found['hw']+' · ESP32 · '+port.get())
                    phase.set('Tarjeta identificada · lista para preparar la base')
                else:detect_text.set(('No se pudo abrir el puerto: '+error+'. Cierra otros monitores.' if error else 'Sin respuesta INFO: si está en BOOT, sal de BOOT y reinicia para detectar; si está vacía, selecciona tarjeta/HW manualmente.'))
            else:
                busy=False; status.set(text);bar.stop()
                if 'No se confirmó' in text:phase.set('No se confirmó la grabación');bar.configure(mode='determinate',value=0)
                elif phase.get()=='Base verificada':bar.configure(mode='determinate',value=100)
                else:phase.set(text);bar.configure(mode='determinate',value=0)
                if closing: root.destroy(); return
                for widget in widgets: widget.configure(state='readonly' if isinstance(widget,ttk.Combobox) else 'normal')
                changed(); start_button.configure(state='normal'); stop_button.configure(state='disabled')
        root.after(150,pump)
    def close():
        nonlocal closing
        if busy: closing=True; stopping()
        else:detect_stop.set();root.destroy()
    root.protocol('WM_DELETE_WINDOW',close)
    changed(); ports(); root.after(150,pump);root.after(350,detect);root.after(1800,watch_ports);root.mainloop(); return 0


if __name__=='__main__':
    raise SystemExit(main())
