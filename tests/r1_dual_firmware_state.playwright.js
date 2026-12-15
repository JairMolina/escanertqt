// Synthetic localhost data only. Hardware writes are intercepted and forbidden.
async (page) => {
 const context=await page.context().browser().newContext({viewport:{width:1440,height:1000}});
 const p=await context.newPage(),errors=[],passed=[];let writes=0;
 let stm='5.0',esp='5.0',vig='5.0',uncertain=false,finalizada=false,source='verified_ota';
 const card=()=>({id:9064,tipo:'R1',version:'30',nombre:'TQT-R1-V30-9064',serie:'9064',firmware:stm,esp32_fw:esp,esp32_vigente:vig,tarjeta_finalizada:finalizada});
 const catalog=[{id:'old',fw:'4.4',hw:'3.0',release_status:'aprobado'},{id:'current',fw:'5.0',hw:'2.0,3.0,4.0',release_status:'aprobado'},{id:'beta',fw:'5.1',hw:'3.0',release_status:'beta'}].map(f=>({...f,sha256:'a'.repeat(64)}));
 const assert=(ok,message)=>{if(!ok)throw Error(message);};
 p.on('pageerror',e=>errors.push(e.message));
 await p.route('**/api/pcb?*',r=>r.fulfill({json:{items:new URL(r.request().url()).searchParams.get('tipo')==='R1'?[card()]:[],total:1}}));
 await p.route('**/api/stm32/firmwares?*',r=>r.fulfill({json:{items:catalog,default_id:'current'}}));
 await p.route('**/api/stm32/stations',r=>r.fulfill({json:[]}));
 await p.route('**/api/stm32/estado/*',r=>r.fulfill({json:{pcb_id:9064,source:stm?source:'none',firmware:stm,hardware:'3.0',nombre:card().nombre,esp32_fw:esp,esp32_vigente:vig,
  verified_at:1797332400,current_unconfirmed:uncertain,finalizada,note:'Datos sintéticos; sin lectura física.',last_jlink:source==='verified_ota'?{firmware:'4.4',verified_at:1793000000}:undefined}}));
 await p.route('**/api/stm32/preview/*',r=>{
  const f=catalog.find(f=>f.id===new URL(r.request().url()).searchParams.get('firmware_id'))||catalog[1];
  return r.fulfill({json:{pcb_id:9064,identity:{nombre:'TQT_R1_V30_9064',fw:f.fw,hw:'3.0',id_r:'9065',mac_r:'02:00:00:00:90:65'},r1:card().nombre,r2:'TQT-R2-V30-9065',firmware_id:f.id,hex_sha256:'a'.repeat(64),bytes:100,crc32:'12345678'}});
 });
 await p.route('**/api/stm32/jobs',r=>{writes++;return r.fulfill({status:500,json:{detail:'Programación prohibida en QA'}});});
 await p.route('**/api/esp32/ota/**',r=>r.request().method()==='GET'?r.fulfill({json:{eligible:false,stm_ota:false}}):(writes++,r.fulfill({status:500,json:{detail:'OTA prohibida en QA'}})));
 const badge=()=>p.locator('.prog-item[data-id="9064"] .prog-r2-state');
 const panel=()=>p.locator('.prog-detalle .prog-estado:visible');
 async function load(){
  await p.goto('http://127.0.0.1:18089/monitor#/programacion');
  await p.getByRole('button',{name:'TQT R1',exact:true}).click();
  await p.locator('.prog-item[data-id="9064"]').click();
  await p.getByText('Lista para programar',{exact:true}).waitFor();
  await p.getByText('Datos que se van a programar',{exact:true}).waitFor();
 }
 async function check(state,colour,label){
  await load();
  await p.waitForFunction(s=>document.querySelector('.prog-item[data-id="9064"] .prog-r2-state')?.dataset.s===s,state);
  assert(await panel().getAttribute('data-s')===colour,'Color del panel: '+state);
  assert((await badge().innerText()).includes(label),'Texto de lista: '+state);
  assert(!(await panel().locator('..').innerText()).includes('Cargando R1'),'No dejar el detalle en carga');
  passed.push(state);
 }
 try{
  await p.goto('http://127.0.0.1:18089/login');
  await p.locator('#email').fill('developer4@skyguardian.mx');await p.locator('#pass').fill('prueba-beta-local');
  await p.getByRole('button',{name:'Entrar',exact:true}).click();
  await p.getByRole('button',{name:'Más tarde',exact:true}).click();
  await p.waitForURL(u=>!u.pathname.endsWith('/login'));
  await check('updated','ok','Actualizada');
  const text=await panel().innerText();
  assert(text.includes('STM32 y ESP32 al día'),'Explicar ambos micros al día');
  assert(text.includes('verificado por OTA')&&text.includes('Última Flash J-Link')&&text.includes('4.4'),'Conservar J-Link anterior separado');
  assert(text.includes('5.0 / 5.0'),'Instalado/vigente actual');
  await p.locator('#stm-r1-fw').selectOption('old');
  assert((await panel().innerText()).includes('STM32 y ESP32 al día'),'La selección no cambia la vigencia instalada');
  esp=null;await check('need_esp32','warn','Falta ESP32');
  esp='5.0';stm='4.4';await check('need_stm32','warn','Falta STM32');
  esp='4.0';await check('outdated','warn','Desactualizada');
  stm=null;esp='5.0';await check('need_stm32','warn','Falta STM32');
  stm='5.0';vig=null;await check('unknown','warn','FW por verificar');
  vig='5.0';uncertain=true;await check('unknown','warn','FW por verificar');
  uncertain=false;source='verified_programming';await check('updated','ok','Actualizada');
  finalizada=true;stm='4.4';esp='4.0';await check('final','ok','Finalizada');
  await p.setViewportSize({width:390,height:844});
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Sin desborde móvil');
  assert(errors.length===0,errors.join('\n'));assert(writes===0,'No ejecutar hardware');
  return {passed,errors,hardwareWrites:writes,mobileWidth:390};
 }catch(e){return {error:e.message,passed,pageErrors:errors,url:p.url(),overflow:await p.evaluate(()=>({viewport:innerWidth,width:document.documentElement.scrollWidth,elements:[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,12).map(e=>({tag:e.tagName,cls:e.className,right:e.getBoundingClientRect().right,text:e.textContent.slice(0,60)}))}))};}
 finally{await context.close();}
}
