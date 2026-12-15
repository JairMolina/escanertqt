// TQT-R3 TIMER  HW 4.0 / FW 2.0  ESP32-WROOM-32E-N4 (sustituye STM32 HW 3.0 / FW 1.1)
// SOS o BLE autenticado -> 3 s ON, 3 s OFF, 180 s ON. Cancelar: SOS sostenido 15 s o BLE.
// Wi-Fi no se usa. OTA BLE y alta: mismo protocolo que R2, con perfil TQT_R3_CFG_V1.
#include <Arduino.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLE2902.h>
#include <esp_bt.h>
#include <esp_system.h>
#include <esp_task_wdt.h>
#include <mbedtls/md.h>
#include "tqt_profile.h"
#include "tqt_enrollment.h"
#include "tqt_ota.h"
#include "tqt_notify.h"
#include "r3_timer.h"

static const uint8_t PIN_SOS=27, PIN_RELAY=25, PIN_BUZZER=26, PIN_LED=32; // LED activo en bajo
static const uint32_t BUZZER_HZ=4000, WDT_MS=15000;
static const char *SVC="d45b0001-6a76-4e41-9f38-a7043f0ec069";
static const char *CH_STATUS="d45b0002-6a76-4e41-9f38-a7043f0ec069";
static const char *CH_COMMAND="d45b0003-6a76-4e41-9f38-a7043f0ec069";

static R3Timer timerR3;                 // lo maneja sosTask; acceso desde loop() solo con timerMux
static portMUX_TYPE timerMux=portMUX_INITIALIZER_UNLOCKED;
static BLEServer *server=nullptr;
static BLECharacteristic *statusChar=nullptr;
static portMUX_TYPE mux=portMUX_INITIALIZER_UNLOCKED;
static uint8_t cmdNonce[16];
static uint8_t cmdFrame[33];
static volatile bool cmdPending=false, linkUp=false, restartAdv=false;
static volatile uint32_t downAt=0;
static volatile uint8_t pubState=R3_BOOT;
static volatile uint32_t pubRemain=0;
static volatile bool pubPressed=false;
static const char *volatile lastResult="none";
static bool watchdogOk=false;

static bool sosPressed() { return digitalRead(PIN_SOS)==LOW; }
static const char *stateName(uint8_t s) {
  switch(s) {
    case R3_BOOT: return "arranque";
    case R3_STOPPED: case R3_RELEASE: return "detenido";
    case R3_READY: return "listo";
    case R3_VALIDATE: case R3_RETRY: return "validando";
    case R3_ON1: return "on_inicial";
    case R3_OFF: return "off";
    default: return "activo";
  }
}
// ---- bocina: solo pulsos, nunca fija ----
// SOS presionado: pulsos rapidos (100/100 ms). Durante 3 s ON, 3 s OFF y 180 s: parpadeo lento (200 ms por segundo).
static bool beepOn=false, pressStable=false, cycleBefore=false;
static uint32_t pressSince=0, buzzT0=0;
static void buzz(bool on) { if(on!=beepOn) { ledcWrite(PIN_BUZZER,on?128:0); beepOn=on; } }
static void buzzerTick(uint32_t now,bool pressed,bool cycle,bool cancelling) {
  if(!pressed) pressSince=now;
  bool stable=pressed&&(now-pressSince)>=30;          // ignora ruido menor a 30 ms
  if(stable!=pressStable||cycle!=cycleBefore) { pressStable=stable;cycleBefore=cycle;buzzT0=now; }
  uint32_t t=now-buzzT0;
  if(stable&&(!cycle||cancelling)) buzz((t%200)<100);
  else buzz(cycle&&(t%1000)<200);
}
// ---- LED: mismos patrones del FW 1.1 ----
static void ledTick(uint32_t now,bool active) {
  static bool prev=false;
  static uint32_t t0=0;
  if(active!=prev) { prev=active;t0=now; }
  uint32_t phase=(now-t0)%(active?1000U:1200U);
  bool on=active?(phase<500U):((phase<100U)||(phase>=200U&&phase<300U));
  digitalWrite(PIN_LED,on?LOW:HIGH);
}
// ---- comandos BLE autenticados con la clave de la unidad ----
static bool hasKey() { uint8_t r=0;for(uint8_t b:tqtProfile.otaKey) r|=b;return tqtProfile.schema==2&&r; }
static void newNonce() {
  uint8_t v[16];esp_fill_random(v,16);
  portENTER_CRITICAL(&mux);memcpy(cmdNonce,v,16);portEXIT_CRITICAL(&mux);
}
static String hexOf(const uint8_t *p,size_t n) {
  const char *d="0123456789abcdef";String s;
  for(size_t i=0;i<n;i++) { s+=d[p[i]>>4];s+=d[p[i]&15]; }
  return s;
}
static String statusJson(bool withNonce) {
  uint8_t n[16];portENTER_CRITICAL(&mux);memcpy(n,cmdNonce,16);portEXIT_CRITICAL(&mux);
  String s=String("{\"estado\":\"")+stateName(pubState)+"\",\"restante_s\":"+String((pubRemain+999)/1000)+
    ",\"boton\":"+(pubPressed?"1":"0")+",\"cmd\":"+(hasKey()?"1":"0")+",\"ultimo\":\""+lastResult+"\"";
  if(withNonce) s+=",\"nonce\":\""+hexOf(n,16)+"\"";
  return s+"}";
}
static bool sameBytes(const uint8_t *a,const uint8_t *b,size_t n) {
  uint8_t d=0;for(size_t i=0;i<n;i++) d|=a[i]^b[i];return d==0;
}
// HMAC-SHA256(clave, "TQT-R3-CMD-v1" | nonce[16] | op[1] | mac[6])
static bool authorized(const uint8_t *f) {
  if(!hasKey()) return false;
  uint8_t m[13+16+1+6],sig[32];
  memcpy(m,"TQT-R3-CMD-v1",13);
  portENTER_CRITICAL(&mux);memcpy(m+13,cmdNonce,16);portEXIT_CRITICAL(&mux);
  m[29]=f[0];
  BLEAddress address=BLEDevice::getAddress();
  memcpy(m+30,address.getNative(),6);
  return mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),tqtProfile.otaKey,32,m,sizeof(m),sig)==0&&sameBytes(sig,f+1,32);
}
class ServerCb:public BLEServerCallbacks {
  void onConnect(BLEServer *) override { newNonce();tqtOtaConnected();linkUp=true; }
  void onDisconnect(BLEServer *) override { tqtOtaDisconnected();linkUp=false;downAt=millis();restartAdv=true; }
};
class StatusCb:public BLECharacteristicCallbacks {
  void onRead(BLECharacteristic *c) override { c->setValue(statusJson(true)); }
};
class CommandCb:public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic *c) override {
    String v=c->getValue();
    if(v.length()!=33) return;
    portENTER_CRITICAL(&mux);
    if(!cmdPending) { memcpy(cmdFrame,v.c_str(),33);cmdPending=true; }
    portEXIT_CRITICAL(&mux);
  }
};
static void commandTick() {
  if(!cmdPending) return;
  uint8_t f[33];portENTER_CRITICAL(&mux);memcpy(f,cmdFrame,33);cmdPending=false;portEXIT_CRITICAL(&mux);
  bool ok=authorized(f);newNonce();                 // un nonce por intento
  if(!ok) { lastResult="no_autorizado";return; }
  if(tqtOtaBusy()) { lastResult="ota_en_curso";return; }
  if(f[0]==1) { portENTER_CRITICAL(&timerMux);ok=timerR3.bleStart(millis());portEXIT_CRITICAL(&timerMux);lastResult=ok?"iniciado":"ocupado"; }
  else if(f[0]==2) { portENTER_CRITICAL(&timerMux);ok=timerR3.bleCancel(millis());portEXIT_CRITICAL(&timerMux);lastResult=ok?"cancelado":"sin_ciclo"; }
  else lastResult="desconocido";
}
static void initBle() {
  tqtNotifyBegin();
  BLEDevice::init(tqtProfile.nombre);
  BLEDevice::setMTU(517);
  esp_ble_tx_power_set(ESP_BLE_PWR_TYPE_DEFAULT,ESP_PWR_LVL_P3);
  esp_ble_tx_power_set(ESP_BLE_PWR_TYPE_ADV,ESP_PWR_LVL_P3);
  server=BLEDevice::createServer();
  server->setCallbacks(new ServerCb());
  BLEService *s=server->createService(SVC);
  statusChar=s->createCharacteristic(CH_STATUS,BLECharacteristic::PROPERTY_READ|BLECharacteristic::PROPERTY_NOTIFY);
  statusChar->addDescriptor(new BLE2902());
  statusChar->setCallbacks(new StatusCb());
  s->createCharacteristic(CH_COMMAND,BLECharacteristic::PROPERTY_WRITE)->setCallbacks(new CommandCb());
  s->start();
  newNonce();
  tqtOtaInit(server);
  BLEAdvertising *a=BLEDevice::getAdvertising();
  a->addServiceUUID(SVC);
  a->setScanResponse(true);
  BLEDevice::startAdvertising();
}
static void console() {
  static String line;
  while(Serial.available()) {
    char c=Serial.read();
    if(c=='\r') continue;
    if(c!='\n') { if(line.length()<32) line+=c; else line=""; continue; }
    line.trim();
    if(line.equalsIgnoreCase("INFO"))
      Serial.printf("TQT_INFO {\"nombre\":\"%s\",\"hw\":\"%s\",\"fw\":\"%s\",\"mac\":\"%s\",\"ota_protocol\":1,\"key_id\":\"%s\"}\n",
        tqtProfile.nombre,tqtProfile.hw,tqtProfile.fw,BLEDevice::getAddress().toString().c_str(),tqtOtaKeyId().c_str());
    else if(line.equalsIgnoreCase("MAC"))
      Serial.printf("%s MAC: %s\n",tqtProfile.nombre,BLEDevice::getAddress().toString().c_str());
    else if(line.equalsIgnoreCase("STATUS"))
      Serial.printf("%s reset=%d heap=%u\n",statusJson(false).c_str(),(int)esp_reset_reason(),(unsigned)ESP.getFreeHeap());
    line="";
  }
}
// ---- SOS, relevador, bocina y LED: tarea propia, por encima de loop(). Ninguna operacion de OTA, NVS o BLE la frena. ----
static void sosTick() {
  bool p=sosPressed(),relay,cycle,cancelling;
  portENTER_CRITICAL(&timerMux);
  uint32_t now=millis();
  timerR3.tick(now,p);
  relay=timerR3.relay;cycle=timerR3.inCycle();cancelling=timerR3.cancelling;
  pubState=timerR3.st;pubRemain=timerR3.remainingMs(now);pubPressed=p;
  portEXIT_CRITICAL(&timerMux);
  digitalWrite(PIN_RELAY,relay?HIGH:LOW);
  ledTick(now,relay);
  buzzerTick(now,p,cycle,cancelling);
}
static void sosTask(void *) {
  bool wdt=esp_task_wdt_add(NULL)==ESP_OK;
  for(;;) { sosTick();if(wdt) esp_task_wdt_reset();vTaskDelay(1); }
}
bool r3SafeToRestart() {
  bool p=sosPressed();
  portENTER_CRITICAL(&timerMux);
  bool ok=timerR3.idle()&&!timerR3.evStart&&!pubPressed&&!p;
  portEXIT_CRITICAL(&timerMux);
  return ok;
}
void setup() {
  pinMode(PIN_RELAY,OUTPUT);digitalWrite(PIN_RELAY,LOW);   // relevador apagado antes que nada
  pinMode(PIN_SOS,INPUT);   // R14 10k a 3.3 V y R18 10k en serie; un pull-up interno subiria el nivel bajo
  pinMode(PIN_LED,OUTPUT);digitalWrite(PIN_LED,HIGH);
  ledcAttach(PIN_BUZZER,BUZZER_HZ,8);ledcWrite(PIN_BUZZER,0);
  Serial.begin(115200);
  // Tras el reinicio de una OTA no se repite la espera de 10 s.
  timerR3.begin(millis(),esp_reset_reason()==ESP_RST_SW);
  tqtLoadEnrollment();
  esp_task_wdt_config_t w={};
  w.timeout_ms=WDT_MS;w.trigger_panic=true;
  if(esp_task_wdt_init(&w)==ESP_ERR_INVALID_STATE) esp_task_wdt_reconfigure(&w);
  watchdogOk=esp_task_wdt_status(NULL)==ESP_OK||esp_task_wdt_add(NULL)==ESP_OK;
  bool sosOk=xTaskCreatePinnedToCore(sosTask,"sos",4096,nullptr,5,nullptr,1)==pdPASS;  // antes que la radio
  if(!sosOk) ESP.restart();
  initBle();
  tqtOtaBootReady(watchdogOk);
  Serial.printf("\nTQT R3 FW %s / HW %s  %s MAC: %s\n",tqtProfile.fw,tqtProfile.hw,tqtProfile.nombre,BLEDevice::getAddress().toString().c_str());
}
void loop() {
  static uint8_t told=255;
  static uint32_t toldAt=0;
  uint32_t now=millis();
  commandTick();
  bool started,idle;uint8_t st;
  portENTER_CRITICAL(&timerMux);
  started=timerR3.evStart;timerR3.evStart=false;timerR3.evStop=false;timerR3.evPress=false;
  idle=timerR3.idle();st=timerR3.st;
  portEXIT_CRITICAL(&timerMux);
  if(started) tqtOtaAbort();                       // el SOS valido gana a la OTA
  tqtOtaTick(idle&&!started&&!pubPressed);
  if(restartAdv&&!linkUp&&now-downAt>=250) { restartAdv=false;BLEDevice::startAdvertising(); }
  if(!linkUp) told=255;
  else if(st!=told||(st>=R3_ON1&&now-toldAt>=1000)) {
    told=st;toldAt=now;
    // Aviso de 20 bytes o menos (cabe en la MTU minima): estado;segundos
    String t=String(stateName(st))+";"+String((pubRemain+999)/1000);
    tqtNotifyRaw(server,statusChar,(const uint8_t *)t.c_str(),t.length());
  }
  console();
  if(watchdogOk) esp_task_wdt_reset();
  delay(1);
}
