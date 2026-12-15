// Localhost, datos sintéticos y transporte simulado: ninguna escritura a hardware.
async (page) => {
 const context=await page.context().browser().newContext({viewport:{width:1440,height:1000}});
 const p=await context.newPage(),errors=[],serverErrors=[],passed=[];let writes=0;
 const pcb={id:9040,tipo:'R3',version:'40',serie:'9040',nombre:'TQT-R3-V40-9040',firmware:null};
 const old={id:9030,tipo:'R3',version:'30',serie:'9030',nombre:'TQT-R3-V30-9030',firmware:'1.0'};
 const assert=(v,m)=>{if(!v)throw Error(m);};
 p.on('pageerror',e=>errors.push(e.message));
 p.on('response',r=>{if(r.status()>=500)serverErrors.push({url:r.url(),status:r.status()});});
 await p.route('**/api/pcb?*',r=>r.fulfill({json:{items:new URL(r.request().url()).searchParams.get('tipo')==='R3'?[pcb,old]:[],total:2}}));
 await p.route('**/api/stm32/stations',r=>r.fulfill({json:[]}));
 await p.route('**/api/esp32/base-programmer',r=>r.fulfill({json:{available:true,version:'1.0.0'}}));
 await p.route('**/api/esp32/firmwares?*',r=>r.fulfill({json:{items:new URL(r.request().url()).searchParams.get('tipo')==='R3'?
  [{id:'base-R3-v20',fw:'2.0',hw:'4.0'},{id:'base-R3-v20-generic',fw:'2.0',hw:'4.0',bootstrap:true}]:[],default_id:'base-R3-v20'}}));
 await p.route('**/api/esp32/ota/**',r=>{if(r.request().method()!=='GET')writes++;return r.fulfill({status:400,json:{detail:'Prohibido abrir hardware en QA'}});});
 await p.addInitScript(()=>{
  window.__r3Calls=[];
  const fake={pending:()=>({pcb_id:9040,job_id:'synthetic'}),execute:async(options,recovery=false)=>{
   window.__r3Calls.push({pcb:options.pcb,firmwareId:options.firmwareId,recovery});
   options.stage('Verificando R3 simulada');
   await new Promise(resolve=>{window.__completeR3=resolve;});
   return {verified:true,fw:'2.0',pcb:{...options.pcb,firmware:'2.0'}};
  }};
  Object.defineProperty(window,'TQTR2OTA',{configurable:true,get:()=>fake,set:()=>{}});
 });
 try {
  await p.goto('http://127.0.0.1:18089/login');
  await p.locator('#email').fill('developer4@skyguardian.mx');await p.locator('#pass').fill('prueba-beta-local');
  await p.getByRole('button',{name:'Entrar',exact:true}).click();
  await p.getByRole('button',{name:'Más tarde',exact:true}).click();
  await p.waitForURL(u=>!u.pathname.endsWith('/login'));
  await p.goto('http://127.0.0.1:18089/monitor#/programacion');
  await p.getByRole('link',{name:'Descargar Programador de bases · Windows'}).waitFor();passed.push('descarga visible');
  await p.getByRole('button',{name:'TQT R3',exact:true}).click();
  await p.getByRole('button',{name:'ESP32 · HW 4.0 · Bluetooth',exact:true}).click();
  assert(await p.getByRole('heading',{name:'R3 · ESP32 HW 4.0'}).isVisible(),'Mostrar R3 ESP32');
  assert(await p.getByRole('button',{name:/TQT-R3-V30-9030/}).count()===0,'No mezclar R3 STM32 en la lista ESP32');passed.push('separación de HW');
  await p.getByRole('button',{name:/TQT-R3-V40-9040/}).click();
  const select=p.getByRole('combobox',{name:'Firmware R3 ESP32'});
  assert(await select.locator('option').count()===1,'Elegir solo plantilla OTA, sin base genérica');passed.push('catálogo OTA compatible');
  const start=p.getByRole('button',{name:'Dar de alta y actualizar R3 por Bluetooth'});
  await start.click();assert(await start.isDisabled(),'Bloquear doble envío');
  await p.evaluate(()=>window.__completeR3());
  await p.getByText('✓ R3 actualizada y verificada · FW 2.0. Ya puedes desconectarla.',{exact:true}).waitFor();
  const first=await p.evaluate(()=>window.__r3Calls[0]);
  assert(first.pcb.tipo==='R3'&&first.firmwareId==='base-R3-v20'&&!first.recovery,'Conservar tipo R3 y firmware elegido');passed.push('envío único y resultado');
  await p.getByRole('button',{name:'Verificar resultado pendiente'}).click();
  await p.evaluate(()=>window.__completeR3());await p.getByText('✓ R3 verificada · FW 2.0',{exact:true}).waitFor();
  assert(await p.evaluate(()=>window.__r3Calls[1].recovery),'Recuperación sin nueva instalación');passed.push('recuperar resultado');
  await p.setViewportSize({width:390,height:844});
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Sin desborde móvil');passed.push('móvil 390');
  assert(!errors.length,errors.join('\n'));assert(!serverErrors.length,JSON.stringify(serverErrors));assert(!writes,'Sin API de hardware real');
  return {passed,errors,serverErrors,hardwareWrites:writes};
 } catch(e) { return {error:e.message,passed,errors,serverErrors,snapshot:await p.locator('body').innerText()}; }
 finally {await context.close();}
}
