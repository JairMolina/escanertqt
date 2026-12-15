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

VERSION='1.1.1'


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
    root=tk.Tk(); root.title('TQT · Programador de bases '+VERSION); root.geometry('900x790'); root.minsize(760,700)
    root.configure(bg='#0b1223')
    style=ttk.Style(root); style.theme_use('clam')
    style.configure('.',background='#0b1223',foreground='#e6eaf2',font=('Segoe UI',11))
    style.configure('TCombobox',fieldbackground='#17223a',background='#17223a',foreground='#e6eaf2',padding=8)
    style.map('TCombobox',fieldbackground=[('readonly','#17223a')],selectbackground=[('readonly','#17223a')],selectforeground=[('readonly','#ffffff')])
    style.configure('TButton',background='#263550',foreground='#ffffff',padding=(15,9))
    style.configure('Primary.TButton',background='#e4ad36',foreground='#101725',font=('Segoe UI',11,'bold'))
    style.map('Primary.TButton',background=[('disabled','#536079'),('active','#f0bf57')])
    style.configure('TCheckbutton',padding=(0,5))
    style.configure('Title.TLabel',font=('Segoe UI',23,'bold'))
    style.configure('Muted.TLabel',foreground='#acb9cc')
    frame=ttk.Frame(root,padding=28); frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='Programador de bases TQT',style='Title.TLabel').pack(anchor='w')
    ttk.Label(frame,text='Prepara las tarjetas aquí. Asigna su identidad y actualiza el firmware desde la web.',style='Muted.TLabel',wraplength=810).pack(anchor='w',pady=(7,22))
    try: data=core.catalog(resources())
    except Exception as exc:
        ttk.Label(frame,text='No se puede cargar el catálogo: '+str(exc),wraplength=780).pack(); root.mainloop(); return 1
    row=ttk.Frame(frame); row.pack(fill='x')
    card=tk.StringVar(value='R1'); hw=tk.StringVar(); part=tk.StringVar(); port=tk.StringVar()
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
        choices=[p.device for p in list_ports.comports()]; port_box['values']=choices
        if port.get() not in choices: port.set(choices[0] if len(choices)==1 else '')
    refresh=ttk.Button(conn,text='Actualizar puertos',command=ports); refresh.pack(side='left',pady=(23,0)); widgets.append(refresh)
    ttk.Label(frame,text='J-Link: se detecta la instalación de SEGGER o STM32CubeIDE. ESP32: usa BOOT + RESET después de iniciar.',style='Muted.TLabel',wraplength=810).pack(anchor='w',pady=(13,8))
    series=tk.BooleanVar(value=True); erase=tk.BooleanVar(value=False)
    series_box=ttk.Checkbutton(frame,text='Programar en serie: continuar con la siguiente tarjeta',variable=series); series_box.pack(anchor='w'); widgets.append(series_box)
    erase_box=ttk.Checkbutton(frame,text='Preparar ESP32 como nuevo: borrar configuración e identidad anteriores',variable=erase); erase_box.pack(anchor='w'); widgets.append(erase_box)
    status=tk.StringVar(value='Listo · las bases y sus hashes están verificados.')
    ttk.Label(frame,textvariable=status,wraplength=810,font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(13,9))
    actions=ttk.Frame(frame); actions.pack(fill='x',pady=(0,13))
    events=queue.Queue(); stop=threading.Event(); busy=False; closing=False
    logs=tk.Text(frame,bg='#070d19',fg='#d4dfed',insertbackground='#ffffff',relief='flat',font=('Consolas',10),wrap='word',height=11,padx=14,pady=12)
    logs.pack(fill='both',expand=True)
    logs.configure(state='disabled')
    def selected():
        return next(i for i in data['items'] if (i['card'],i['hw'],i['chip'])==(card.get(),hw.get(),part.get().split(' · ')[0]))
    def changed(_=None):
        values=sorted({i['hw'] for i in data['items'] if i['card']==card.get()})
        hw_box['values']=values
        if hw.get() not in values: hw.set('3.0' if '3.0' in values else values[0])
        chips=[i['chip'] for i in data['items'] if (i['card'],i['hw'])==(card.get(),hw.get())]
        options=[c+(' · J-Link' if c=='STM32' else ' · USB') for c in chips]
        part_box['values']=options
        if part.get() not in options: part.set(options[0])
        item=selected(); info.set('FW base · '+item['card']+' · HW '+item['hw']+' · '+item['chip']+'\n'+item['next_step'])
        is_esp=item['chip']=='ESP32'; port_box.configure(state='readonly' if is_esp else 'disabled'); erase_box.configure(state='normal' if is_esp else 'disabled')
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
    def pump():
        nonlocal busy
        while True:
            try: kind,text=events.get_nowait()
            except queue.Empty: break
            if kind=='log':
                logs.configure(state='normal'); logs.insert('end',text+'\n'); logs.see('end'); logs.configure(state='disabled')
            else:
                busy=False; status.set(text)
                if closing: root.destroy(); return
                for widget in widgets: widget.configure(state='readonly' if isinstance(widget,ttk.Combobox) else 'normal')
                changed(); start_button.configure(state='normal'); stop_button.configure(state='disabled')
        root.after(150,pump)
    def close():
        nonlocal closing
        if busy: closing=True; stopping()
        else: root.destroy()
    root.protocol('WM_DELETE_WINDOW',close)
    changed(); ports(); root.after(150,pump); root.mainloop(); return 0


if __name__=='__main__':
    raise SystemExit(main())
