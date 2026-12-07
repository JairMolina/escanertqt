#include "tqt_ota.h"
#include "tqt_notify.h"
#include "tqt_profile.h"
#include "tqt_enrollment.h"
#include "tqt_stm.h"
#include "tqt_blproto.h"
#include <Arduino.h>
#include <BLEDevice.h>
#include <BLE2902.h>
#include <esp_ota_ops.h>
#include <esp_partition.h>
#include <esp_system.h>
#include <esp_bt.h>
#include <mbedtls/md.h>
#include <mbedtls/aes.h>
#include <mbedtls/sha256.h>
#include <freertos/queue.h>

// Independent service: original PPON/POFF service and UUIDs stay unchanged.
static const char *OTA_SERVICE_UUID="d45a0001-6a76-4e41-9f38-a7043f0ec069";
static const char *OTA_INFO_UUID="d45a0002-6a76-4e41-9f38-a7043f0ec069";
static const char *OTA_CONTROL_UUID="d45a0003-6a76-4e41-9f38-a7043f0ec069";
static const char *OTA_DATA_UUID="d45a0004-6a76-4e41-9f38-a7043f0ec069";
static const char *OTA_STATUS_UUID="d45a0005-6a76-4e41-9f38-a7043f0ec069";
enum State : uint8_t { IDLE, MANIFEST, RECEIVING, READY, RESTARTING, ERROR_STATE, ENROLLMENT, OTA_STM_FLASHING, OTA_STM_VERIFYING, OTA_STM_DONE };
static const char *STATE_NAMES[]={"idle","manifest","receiving","ready","restarting","error","enrollment","stm_flashing","stm_verifying","stm_done"};
// R1: destino de la imagen. ESP32 = esp_ota (comando 1); STM32 = particion stmimg (comando 5), luego el cargador del STM32.
static bool stmTarget=false;
static uint32_t stmErased=0;
struct Packet { uint16_t length; uint8_t data[504]; };
static BLECharacteristic *probeStatus=nullptr;
static BLEServer *serverRef=nullptr;
static QueueHandle_t packets=nullptr;
static portMUX_TYPE guard=portMUX_INITIALIZER_UNLOCKED;
static volatile State state=IDLE;
static volatile bool disconnected=false, overflow=false;
static volatile uint8_t control=0;
static uint32_t offset=0, total=0, lastPacket=0, restartAt=0, bootAt=0;
static char errorCode[40]={0};
static uint8_t nonce[16]={0}, appHash[32]={0}, manifest[286]={0};
static size_t manifestBytes=0, counterOffset=0;
static uint8_t counter[16]={0}, streamBlock[16]={0};
static bool serviceOk=false,bootValid=false, bootHealthy=false, hashReady=false, nonceAvailable=true, otaOpen=false;
static const esp_partition_t *target=nullptr;
static esp_ota_handle_t handle=0;
static mbedtls_aes_context aes;
static mbedtls_sha256_context digest;

// Arduino 3.3.12 otherwise confirms the OTA image before setup(). Defer to diagnostics.
extern "C" bool verifyRollbackLater() { return true; }

// Implementadas en el .ino.
bool r1SafeToRestart();
bool r1RadioOk();
static bool hasKey() {
    uint8_t result=0; for (uint8_t b:tqtProfile.otaKey) result|=b;
    return tqtProfile.schema==2 && tqtProfile.capabilities==1 && result!=0;
}
static String hex(const uint8_t *bytes,size_t count) {
    static const char *digits="0123456789abcdef";
    String value; value.reserve(count*2);
    for (size_t i=0;i<count;++i) { value+=digits[bytes[i]>>4];value+=digits[bytes[i]&15]; }
    return value;
}
static bool constantEqual(const uint8_t *a,const uint8_t *b,size_t n) {
    uint8_t diff=0;for(size_t i=0;i<n;++i) diff|=a[i]^b[i];return diff==0;
}
static uint32_t u32(const uint8_t *p) { return uint32_t(p[0])|(uint32_t(p[1])<<8)|(uint32_t(p[2])<<16)|(uint32_t(p[3])<<24); }
static bool hmac(const uint8_t *data,size_t size,uint8_t *out) {
    return mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),tqtProfile.otaKey,32,data,size,out)==0;
}
String tqtOtaKeyId() {
    uint8_t hash[32];if(!hasKey()) return "";
    if(mbedtls_sha256(tqtProfile.otaKey,32,hash,0)!=0) return "";
    return hex(hash,8);
}
static volatile bool sessionReady=false;  // nonce y clave publica coherentes para INFO
static volatile uint32_t sessionGen=0;
static void freshNonce() {
    sessionReady=false;sessionGen=sessionGen+1;
    uint8_t value[16];esp_fill_random(value,sizeof(value));
    portENTER_CRITICAL(&guard);memcpy(nonce,value,16);nonceAvailable=true;portEXIT_CRITICAL(&guard);
    tqtEnrollmentReset();
    sessionReady=true;
}
static void setState(State next,const char *error="") {
    portENTER_CRITICAL(&guard);state=next;snprintf(errorCode,sizeof(errorCode),"%s",error);portEXIT_CRITICAL(&guard);
}
static void setOffset(uint32_t value) {
    portENTER_CRITICAL(&guard);offset=value;portEXIT_CRITICAL(&guard);
}
static void abortUpdate(const char *error) {
    if(otaOpen) { esp_ota_abort(handle);otaOpen=false; }
    stmTarget=false;stmErased=0;
    if(packets) xQueueReset(packets);
    mbedtls_aes_free(&aes);mbedtls_aes_init(&aes);
    mbedtls_sha256_free(&digest);mbedtls_sha256_init(&digest);
    manifestBytes=0;counterOffset=0;setOffset(0);total=0;freshNonce();
    setState(error&&*error?ERROR_STATE:IDLE,error?error:"");
}
// Verificacion final en tarea aparte: loop() sigue alimentando el watchdog.
enum Verify : uint8_t { V_NONE, V_RUNNING, V_OK, V_PROFILE, V_IMAGE };
static volatile uint8_t verifyState=V_NONE;
static const char *verifyCancel=nullptr;   // solo loop()
static uint32_t verifyAt=0;
static bool pendingCommit=false;
bool tqtOtaBusy() { return state==MANIFEST||state==RECEIVING||state==READY||state==RESTARTING||state==ENROLLMENT||state==OTA_STM_FLASHING||state==OTA_STM_VERIFYING; }
static volatile bool connectPending=false;
void tqtOtaConnected() { sessionReady=false;connectPending=true; }  // se atiende en loop(): un solo dueno de mbedTLS
void tqtOtaDisconnected() { disconnected=true; }
void tqtOtaBootReady(bool healthy) { bootHealthy=healthy && hashReady; }

static String infoJsonOnce() {
    uint8_t n[16];portENTER_CRITICAL(&guard);memcpy(n,nonce,16);portEXIT_CRITICAL(&guard);
    uint16_t mtu=serverRef?serverRef->getPeerMTU(serverRef->getConnId()):23;
    uint16_t chunk=mtu>7?min(uint16_t(500),uint16_t(mtu-7)):16;
    // GATT values are limited to 512 bytes. An unassigned base has no unit
    // HMAC key yet; send only the fields used by the signed enrollment ticket.
    if(tqtIsGeneric()) return String("{\"nombre\":\"")+tqtProfile.nombre+"\",\"hw\":\""+tqtProfile.hw+"\",\"fw\":\""+tqtProfile.fw+
        "\",\"mac\":\""+BLEDevice::getAddress().toString()+"\",\"ota_protocol\":1,\"nonce\":\""+hex(n,16)+
        "\",\"app_sha256\":\""+hex(appHash,32)+"\",\"boot_valid\":"+(bootValid?"true":"false")+
        ",\"chunk\":"+String(chunk)+tqtEnrollmentInfo()+"}";
    // Signature binds fresh nonce, current app image, identity and actual boot confirmation.
    uint8_t proofData[15+16+32+24+8+16+6+1+4]={0};
    size_t p=0;memcpy(proofData+p,"TQT-OTA-INFO-v1",15);p+=15;
    memcpy(proofData+p,n,16);p+=16;memcpy(proofData+p,appHash,32);p+=32;
    memcpy(proofData+p,tqtProfile.nombre,24);p+=24;memcpy(proofData+p,tqtProfile.hw,8);p+=8;
    memcpy(proofData+p,tqtProfile.fw,16);p+=16;
    memcpy(proofData+p,BLEDevice::getAddress().getNative(),6);p+=6;proofData[p++]=bootValid?1:0;
    uint32_t partition=esp_ota_get_running_partition()->address;
    for(unsigned i=0;i<4;++i) proofData[p+i]=uint8_t(partition>>(8*i));
    uint8_t signature[32]={0};if(hasKey()) hmac(proofData,sizeof(proofData),signature);
    return String("{\"nombre\":\"")+tqtProfile.nombre+"\",\"hw\":\""+tqtProfile.hw+"\",\"fw\":\""+tqtProfile.fw+
        "\",\"mac\":\""+BLEDevice::getAddress().toString()+"\",\"ota_protocol\":"+((hasKey()||tqtIsGeneric())?"1":"0")+
        ",\"key_id\":\""+tqtOtaKeyId()+"\",\"nonce\":\""+hex(n,16)+"\",\"app_sha256\":\""+hex(appHash,32)+
        "\",\"proof\":\""+hex(signature,32)+"\",\"boot_valid\":"+(bootValid?"true":"false")+",\"partition\":"+String(partition)+",\"chunk\":"+String(chunk)+",\"name_format\":2,\"stm_fw\":\""+tqtStmFw()+"\",\"stm_pending\":"+(tqtStmPending()?"true":"false")+",\"stm_ota\":1}";
}
// INFO coherente: si la sesion se renovo mientras se armaba, se vuelve a armar. Espera total acotada a ~1 s.
static String infoJson() {
    unsigned waits=0;
    for(;;) {
        while(!sessionReady&&waits<200) { ++waits;vTaskDelay(pdMS_TO_TICKS(5)); }
        uint32_t gen=sessionGen;bool ready=sessionReady;String out=infoJsonOnce();
        if((ready&&sessionReady&&gen==sessionGen)||waits>=200) return out;
        ++waits;
    }
}
class InfoCallbacks:public BLECharacteristicCallbacks {
    void onRead(BLECharacteristic *c) override { c->setValue(infoJson()); }
};
class StatusCallbacks:public BLECharacteristicCallbacks {
    void onRead(BLECharacteristic *c) override {
        State s;uint32_t o,t;char e[40];
        portENTER_CRITICAL(&guard);s=state;o=offset;t=total;memcpy(e,errorCode,40);portEXIT_CRITICAL(&guard);
        c->setValue(String("{\"state\":\"")+STATE_NAMES[s]+"\",\"offset\":"+String(o)+",\"total\":"+String(t)+",\"error\":\""+e+"\"}");
    }
};
class ControlCallbacks:public BLECharacteristicCallbacks {
    void onWrite(BLECharacteristic *c) override {
        String data=c->getValue();if(data.length()!=1) return;
        uint8_t op=uint8_t(data[0]);if(op>=1&&op<=5) { portENTER_CRITICAL(&guard);control=op;portEXIT_CRITICAL(&guard); }
    }
};
class DataCallbacks:public BLECharacteristicCallbacks {
    void onWrite(BLECharacteristic *c) override {
        String data=c->getValue();
        if((state!=MANIFEST&&state!=RECEIVING&&state!=ENROLLMENT)||data.length()<5||data.length()>504) { if(state!=OTA_STM_FLASHING&&state!=OTA_STM_VERIFYING) overflow=true;return; }
        Packet packet;packet.length=data.length();memcpy(packet.data,data.c_str(),packet.length);
        if(!packets||xQueueSend(packets,&packet,0)!=pdTRUE) overflow=true;
    }
};
void tqtOtaInit(BLEServer *server) {
    serverRef=server;packets=xQueueCreate(8,sizeof(Packet));bootAt=millis();freshNonce();
    mbedtls_aes_init(&aes);mbedtls_sha256_init(&digest);
    const esp_partition_t *running=esp_ota_get_running_partition();
    esp_ota_img_states_t imageState;
    bootValid=esp_ota_get_state_partition(running,&imageState)!=ESP_OK||imageState!=ESP_OTA_IMG_PENDING_VERIFY;
    hashReady=esp_partition_get_sha256(running,appHash)==ESP_OK;
    if(!hashReady) { memset(appHash,0,32);bootHealthy=false; }
    BLEService *service=server->createService(OTA_SERVICE_UUID);
    service->createCharacteristic(OTA_INFO_UUID,BLECharacteristic::PROPERTY_READ)->setCallbacks(new InfoCallbacks());
    probeStatus=service->createCharacteristic(OTA_STATUS_UUID,BLECharacteristic::PROPERTY_READ|BLECharacteristic::PROPERTY_NOTIFY);
    probeStatus->setCallbacks(new StatusCallbacks());
    probeStatus->addDescriptor(new BLE2902());
    service->createCharacteristic(OTA_CONTROL_UUID,BLECharacteristic::PROPERTY_WRITE)->setCallbacks(new ControlCallbacks());
    service->createCharacteristic(OTA_DATA_UUID,BLECharacteristic::PROPERTY_WRITE|BLECharacteristic::PROPERTY_WRITE_NR)->setCallbacks(new DataCallbacks());
    serviceOk=service->start();
    // Advertising packet stays within 31 bytes: OTA service is discovered after selecting by name.
}
static bool canonical(const uint8_t *field,size_t length) {
    bool ended=false;
    for(size_t i=0;i<length;++i) {
        if(!field[i]) ended=true;
        else if(ended||field[i]<32||field[i]>126) return false;
    }
    return ended&&field[0]!=0;
}
static bool sameUnitName(const uint8_t *a,const uint8_t *b) {
    for(size_t i=0;i<24;++i) {
        uint8_t x=a[i]=='_'?'-':a[i], y=b[i]=='_'?'-':b[i];
        if(x!=y)return false;
    }
    return true;
}
static bool validateIncomingProfile() {
    uint8_t header[24],segment[8];
    if(esp_partition_read(target,0,header,24)!=ESP_OK||header[0]!=0xE9||header[1]>16) return false;
    uint32_t pos=24;unsigned found=0;
    // Scan only image data segments, keeping the overlap needed for the 128-byte profile.
    uint8_t block[512+127];
    for(unsigned s=0;s<header[1];++s) {
        if(pos+8>total||esp_partition_read(target,pos,segment,8)!=ESP_OK) return false;
        uint32_t length=u32(segment+4);pos+=8;if(length>total||pos+length>total) return false;
        for(uint32_t start=0;start<length;start+=512) {
            if(start%8192==0) vTaskDelay(1);
            size_t size=min(uint32_t(sizeof(block)),length-start);
            if(esp_partition_read(target,pos+start,block,size)!=ESP_OK) return false;
            size_t checks=min(size_t(512),size);
            for(size_t i=0;i<checks&&i+128<=size;++i) {
                if(memcmp(block+i,tqtProfile.magic,16)!=0) continue;
                ++found;const uint8_t *p=block+i;
                if(u32(p+16)!=2||memcmp(p+20,tqtProfile.hw,8)||memcmp(p+28,manifest+84,16)||
                   memcmp(p+44,manifest+52,24)||memcmp(p+68,tqtProfile.module,24)||u32(p+92)!=1||
                   !constantEqual(p+96,tqtProfile.otaKey,32)) return false;
            }
        }
        pos+=length;
    }
    return found==1;
}
static bool authorizeManifest() {
    uint8_t signature[32];
    if(stmTarget) {   // firma propia del STM32: una imagen del ESP32 nunca sirve como imagen del STM32 ni al reves
        uint8_t data[10+106];memcpy(data,"TQT-STM-v1",10);memcpy(data+10,manifest,106);
        if(!hasKey()||!bootValid||!nonceAvailable||!hmac(data,sizeof(data),signature)||!constantEqual(signature,manifest+106,32)) return false;
    } else
    if(!hasKey()||!bootValid||!nonceAvailable||!hmac(manifest,106,signature)||!constantEqual(signature,manifest+106,32)) return false;
    if(!constantEqual(nonce,manifest,16)||!sameUnitName(manifest+52,reinterpret_cast<const uint8_t *>(tqtProfile.nombre))||memcmp(manifest+76,tqtProfile.hw,8)||
       memcmp(manifest+100,BLEDevice::getAddress().getNative(),6)||!canonical(manifest+84,16)) return false;
    uint32_t size=u32(manifest+48);
    if(stmTarget) {
        target=tqtStmPartition();
        if(!target||size<64+1024+TQTBL_ID_SIZE||size>target->size) return false;
    } else {
        target=esp_ota_get_next_update_partition(nullptr);
        if(!target||target==esp_ota_get_running_partition()||size<65536||size>target->size) return false;
    }
    uint8_t keyData[15+16];memcpy(keyData,"TQT-OTA-DATA-v1",15);memcpy(keyData+15,nonce,16);
    uint8_t sessionKey[32];if(!hmac(keyData,sizeof(keyData),sessionKey)) return false;
    if(mbedtls_aes_setkey_enc(&aes,sessionKey,256)!=0) return false;
    memset(sessionKey,0,32);memcpy(counter,nonce,16);memset(streamBlock,0,16);counterOffset=0;
    if(mbedtls_sha256_starts(&digest,0)!=0) return false;
    if(stmTarget) { stmErased=0;tqtStmClearPending(); }   // la imagen anterior del STM32 deja de ser reanudable
    else { if(esp_ota_begin(target,OTA_WITH_SEQUENTIAL_WRITES,&handle)!=ESP_OK) return false; otaOpen=true; }
    nonceAvailable=false;total=size;setOffset(0);setState(RECEIVING);return true;
}
static void verifyTask(void *) {
    uint8_t computed[32];uint8_t result=V_OK;
    if(stmTarget) {
        char fw[17]={0};memcpy(fw,manifest+84,16);
        if(mbedtls_sha256_finish(&digest,computed)!=0||!constantEqual(computed,manifest+16,32)||!tqtStmImageValid(total,fw,tqtProfile.hw,tqtProfile.nombre)) result=V_PROFILE;
    } else
    if(mbedtls_sha256_finish(&digest,computed)!=0||!constantEqual(computed,manifest+16,32)||!validateIncomingProfile()) { esp_ota_abort(handle);result=V_PROFILE; }
    else if(esp_ota_end(handle)!=ESP_OK) result=V_IMAGE;
    verifyState=result;
    vTaskDelete(nullptr);
}
static void otaTickImpl(bool relaysIdle) {
    uint32_t now=millis();
    // la reanudacion espera mientras se descarga o verifica otra imagen del STM32 (misma particion stmimg)
    tqtStmTick(stmTarget&&(state==MANIFEST||state==RECEIVING||state==READY||verifyState!=V_NONE));
    if(state==OTA_STM_FLASHING||state==OTA_STM_VERIFYING) {   // grabacion del STM32 en curso: el progreso viene de tqt_stm
        portENTER_CRITICAL(&guard);control=0;portEXIT_CRITICAL(&guard);disconnected=false;overflow=false;if(packets) xQueueReset(packets);
        StmPhase ph=tqtStmPhase();total=tqtStmTotal();setOffset(tqtStmOffset());
        if(ph==STM_VERIFY&&state!=OTA_STM_VERIFYING) setState(OTA_STM_VERIFYING);
        else if(ph==STM_DONE) { stmTarget=false;freshNonce();setState(OTA_STM_DONE); }
        else if(ph==STM_FAILED) { stmTarget=false;freshNonce();setState(ERROR_STATE,tqtStmError()); }
        return;
    }
    if(connectPending) { connectPending=false;freshNonce(); }
    if(!bootValid&&uint32_t(now-bootAt)>=3000) {
        bool base=bootHealthy&&serviceOk&&packets&&serverRef&&esp_bt_controller_get_status()==ESP_BT_CONTROLLER_STATUS_ENABLED;
        if(base&&r1RadioOk()) {
            bootValid=esp_ota_mark_app_valid_cancel_rollback()==ESP_OK;
        } else if((!base||uint32_t(now-bootAt)>=30000)&&relaysIdle&&r1SafeToRestart()) {
            static uint32_t tried=0;   // con reles en reposo; si no hay imagen a la cual volver, no satura la flash
            if(!tried||uint32_t(now-tried)>=5000) { tried=now|1;esp_ota_mark_app_invalid_rollback_and_reboot(); }
        }
    }
    if(verifyState!=V_NONE) {
        portENTER_CRITICAL(&guard);uint8_t op=control;control=0;portEXIT_CRITICAL(&guard);
        if(disconnected) { disconnected=false;verifyCancel="disconnected"; }
        if(op==3&&!verifyCancel) verifyCancel="cancelled";
        overflow=false;if(packets) xQueueReset(packets);
        if(verifyState==V_RUNNING) { if(uint32_t(now-verifyAt)>120000&&r1SafeToRestart()) ESP.restart();return; }  // nada comprometido aun
        uint8_t result=verifyState;verifyState=V_NONE;otaOpen=false;
        if(verifyCancel) { abortUpdate(verifyCancel);verifyCancel=nullptr; }
        else if(result==V_PROFILE) abortUpdate("hash_or_profile_failed");
        else if(result==V_IMAGE) abortUpdate("image_invalid");
        else { lastPacket=now;setState(READY); }
        return;
    }
    if(state==RESTARTING) { if(relaysIdle&&uint32_t(now-restartAt)>500&&r1SafeToRestart()) ESP.restart();return; }
    if(disconnected) { disconnected=false;if(tqtOtaBusy()) abortUpdate("disconnected"); }
    if(overflow) { overflow=false;if(tqtOtaBusy()) abortUpdate("queue_or_packet"); }
    portENTER_CRITICAL(&guard);uint8_t command=control;control=0;portEXIT_CRITICAL(&guard);
    if(state!=READY) pendingCommit=false;
    if(!command&&pendingCommit) command=2;
    if(command==3) { abortUpdate("");return; }
    if(command==4) {
        if(tqtOtaBusy())return;
        if(!tqtIsGeneric()||!relaysIdle||!bootValid||!hashReady||!packets){setState(ERROR_STATE,"enrollment_not_available");return;}
        xQueueReset(packets);manifestBytes=0;total=286;setOffset(0);lastPacket=now;setState(ENROLLMENT);
    }
    if(command==1||command==5) {
        if(tqtOtaBusy()) return;
        stmTarget=(command==5);
        if(stmTarget&&!tqtStmPartition()) { setState(ERROR_STATE,"stm_partition");return; }
        if(!hasKey()||!bootValid||!hashReady||!packets||(stmTarget&&(tqtStmPhase()==STM_RUNNING||tqtStmPhase()==STM_VERIFY))) { stmTarget=false;setState(ERROR_STATE,"busy_or_not_provisioned");return; }
        xQueueReset(packets);manifestBytes=0;total=138;setOffset(0);lastPacket=now;setState(MANIFEST);
    }
    if(command==2&&state==READY&&stmTarget) {   // imagen del STM32 verificada: grabarla por su cargador
        if(tqtStmPhase()==STM_RUNNING||tqtStmPhase()==STM_VERIFY||!tqtStmStart(total,manifest+16)) { abortUpdate("stm_start");return; }
        setState(OTA_STM_FLASHING);return;
    }
    if(command==2) {
        if(state!=READY||esp_ota_set_boot_partition(target)!=ESP_OK) { abortUpdate("commit_failed");return; }
        restartAt=now;setState(RESTARTING);return;
    }
    if(tqtOtaBusy()&&uint32_t(now-lastPacket)>30000) { abortUpdate("timeout");return; }
    Packet packet;
    if(!packets||xQueueReceive(packets,&packet,0)!=pdTRUE) return;
    uint32_t at=u32(packet.data),size=packet.length-4;
    if(at<offset) return; // Duplicate acknowledged packet; never decrypt/write it twice.
    if(at!=offset||size>total-offset) { abortUpdate("offset_or_size");return; }
    lastPacket=now;
    if(state==ENROLLMENT){
        memcpy(manifest+manifestBytes,packet.data+4,size);manifestBytes+=size;setOffset(manifestBytes);
        if(manifestBytes==286){
            if(!tqtAcceptEnrollment(manifest,286,nonce)){abortUpdate("enrollment_failed");return;}
            memset(manifest,0,sizeof(manifest));freshNonce();setState(IDLE);
        }
        return;
    }
    if(state==MANIFEST) {
        memcpy(manifest+manifestBytes,packet.data+4,size);manifestBytes+=size;setOffset(manifestBytes);
        if(manifestBytes==138&&!authorizeManifest()) abortUpdate("authorization_failed");
        return;
    }
    if(state!=RECEIVING) return;
    uint8_t clear[500];
    if(mbedtls_aes_crypt_ctr(&aes,size,&counterOffset,counter,streamBlock,packet.data+4,clear)!=0||mbedtls_sha256_update(&digest,clear,size)!=0) { abortUpdate("write_failed");return; }
    if(stmTarget) {   // borrado por sectores a medida que llega (no bloquea mas de un sector)
        while(stmErased<offset+size) { if(esp_partition_erase_range(target,stmErased,4096)!=ESP_OK) { abortUpdate("write_failed");return; } stmErased+=4096; }
        if(esp_partition_write(target,offset,clear,size)!=ESP_OK) { abortUpdate("write_failed");return; }
    } else if(esp_ota_write(handle,clear,size)!=ESP_OK) { abortUpdate("write_failed");return; }
    setOffset(offset+size);
    if(offset==total) {
        verifyCancel=nullptr;verifyAt=now;verifyState=V_RUNNING;
        if(xTaskCreatePinnedToCore(verifyTask,"ota_verify",6144,nullptr,1,nullptr,0)!=pdPASS) { verifyState=V_NONE;abortUpdate("verify_task"); }
    }
}

// Probe: binary ten-byte notifications fit even the minimum ATT MTU.
// Preserve the original JSON READ so existing clients remain compatible.
void tqtOtaTick() {
    otaTickImpl(true);
    if(!probeStatus||!serverRef||!serverRef->getConnectedCount()) return;
    static State sentState=static_cast<State>(255);
    static uint32_t observed=0,sentOffset=0,sentTotal=0,sentAt=0;
    static unsigned accumulated=0;
    State current;uint32_t at,size;bool error;
    portENTER_CRITICAL(&guard);current=state;at=offset;size=total;error=errorCode[0]!=0;portEXIT_CRITICAL(&guard);
    if(at!=observed) { ++accumulated;observed=at; }
    uint32_t now=millis();
    bool changed=current!=sentState||size!=sentTotal||at<sentOffset;
    if(!changed&&!(at>sentOffset&&(accumulated>=8||uint32_t(now-sentAt)>=50))) return;
    uint8_t frame[10]={uint8_t(current),0,0,0,0,0,0,0,0,uint8_t(error)};
    for(unsigned i=0;i<4;++i) { frame[1+i]=uint8_t(at>>(8*i));frame[5+i]=uint8_t(size>>(8*i)); }
    tqtNotifyRaw(serverRef,probeStatus,frame,sizeof(frame));
    sentState=current;sentOffset=at;sentTotal=size;sentAt=now;accumulated=0;
}
