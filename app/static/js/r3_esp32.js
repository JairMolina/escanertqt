/* R3 HW 4.0: alta de la base genérica y OTA con el transporte compartido. */
(function () {
    'use strict';
    window.TQTR3ESP32 = function (host, ctx) {
        const {h, api} = ctx;
        let alive=true, busy=false, pcb=null, controller=null, committing=false, request=0;
        const search=h('input',{class:'input',type:'search',placeholder:'Número o nombre de R3 HW 4.0','aria-label':'Buscar R3 ESP32'});
        const list=h('div',{class:'prog-lista'}), detail=h('div',{class:'prog-panel'});
        const firmware=h('select',{class:'input','aria-label':'Firmware R3 ESP32'});
        const status=h('p',{role:'status','aria-live':'polite',class:'hint'},'Elige una R3 HW 4.0.');
        const log=h('pre',{class:'prog-terminal','aria-label':'Avance R3 ESP32'});
        function write(text) { if(alive) {status.textContent=text;log.textContent+=text+'\n';} }
        const stop=h('button',{type:'button',class:'btn',disabled:true,onclick:()=>controller?.abort()},'Cancelar antes del reinicio');
        const start=h('button',{type:'button',class:'btn btn-primary',disabled:true,onclick:async()=>{
            if(busy||!pcb||!firmware.value)return;
            busy=true;controller=new AbortController();enable();log.textContent='';
            try {
                const result=await window.TQTR2OTA.execute({pcb,firmwareId:firmware.value,api,signal:controller.signal,
                    stage:write,progress:(done,total)=>{if(alive)status.textContent='Enviando firmware: '+Math.floor(100*done/total)+' %';},
                    committing:value=>{committing=value;enable();}});
                write('✓ R3 actualizada y verificada · FW '+result.fw+'. Ya puedes desconectarla.');
                pcb=result.pcb||pcb;paint();await load();
            } catch(error) {write(error.message||String(error));}
            finally {busy=false;committing=false;controller=null;enable();}
        }},'Dar de alta y actualizar R3 por Bluetooth');
        const recover=h('button',{type:'button',class:'btn',disabled:true,onclick:async()=>{
            if(busy||!pcb)return;
            busy=true;controller=new AbortController();enable();
            try {
                const result=await window.TQTR2OTA.execute({pcb,firmwareId:firmware.value,api,signal:controller.signal,stage:write,
                    progress:()=>{},committing:value=>{committing=value;enable();}},true);
                write('✓ R3 verificada · FW '+result.fw);pcb=result.pcb||pcb;paint();await load();
            } catch(error) {write(error.message||String(error));}
            finally {busy=false;committing=false;controller=null;enable();}
        }},'Verificar resultado pendiente');
        function enable(){
            search.disabled=firmware.disabled=busy;start.disabled=busy||!pcb||!firmware.value;
            stop.disabled=!busy||committing;recover.disabled=busy||!pcb||!window.TQTR2OTA.pending();
            list.querySelectorAll('button').forEach(b=>b.disabled=busy);
        }
        function paint(){
            if(!alive||!pcb)return;
            detail.replaceChildren(h('h3',null,pcb.nombre),h('p',{class:'hint'},'HW 4.0 · ESP32 · Instalado: '+(pcb.firmware||'sin verificar')+'. Alta y OTA verificadas antes de registrar la programación.'));
        }
        async function choose(value){
            if(busy)return {ok:false,texto:'Hay una OTA R3 en curso.'};
            if(value.tipo!=='R3'||value.version!=='40')return {ok:false,texto:'Elige R3 HW 4.0 ESP32. Las anteriores usan J-Link.'};
            const id=++request;pcb=value;firmware.replaceChildren();enable();
            paint();
            const response=await api('/api/esp32/firmwares?tipo=R3&hw=40');
            if(!alive||id!==request)return {ok:false,texto:'Selección cambiada.'};
            if(response.ok) for(const f of response.data.items.filter(f=>!f.bootstrap))firmware.append(h('option',{value:f.id},'FW '+f.fw+' · HW '+f.hw+(f.physical_validation==='pending'?' · Prueba física pendiente':'')));
            if(!response.ok)write(response.error);enable();return {ok:true,texto:pcb.nombre};
        }
        async function load(){
            const response=await api('/api/pcb?tipo=R3&limit=500');if(!alive||!response.ok)return;
            const query=search.value.trim().toLowerCase();list.replaceChildren();
            for(const p of response.data.items.filter(p=>p.version==='40'&&(!query||p.nombre.toLowerCase().includes(query))))
                list.append(h('button',{class:'btn',type:'button',disabled:busy,onclick:()=>choose(p)},p.nombre+' · '+(p.firmware?'FW '+p.firmware:'Sin verificar')));
            if(!list.children.length)list.append(h('p',{class:'hint'},'No hay R3 HW 4.0 que coincidan.'));
        }
        search.addEventListener('input',load);
        host.append(h('div',{class:'prog-wrap'},h('div',{class:'prog-panel'},h('h3',null,'R3 · ESP32 HW 4.0'),search,list),
            h('div',{class:'prog-panel'},detail,h('label',null,'Firmware compatible',firmware),h('div',{class:'row wrap'},start,recover,stop),status,log,
                h('p',{class:'hint'},'Primero graba FW base con el Programador de bases. Para el alta, mantén una sola R3 genérica encendida y el SOS libre. El SOS tiene prioridad y puede interrumpir una OTA.'))));
        load();return {ocupada:()=>busy,actualizar:load,elegir:choose,desmontar:()=>{alive=false;if(!committing)controller?.abort();},
            escaneo:async code=>{const r=await api('/api/consulta?codigo='+encodeURIComponent(code));const p=r.data?.pcb||r.data?.tarjeta?.r3||r.data?.serie?.r3;return r.ok&&p?choose(p):{ok:false,texto:r.error||'No se encontró la R3.'};}};
    };
})();
