#include "tqt_notify.h"
#include <BLEDevice.h>
static volatile esp_gatt_if_t gattsIf=ESP_GATT_IF_NONE;
static void onGatts(esp_gatts_cb_event_t event,esp_gatt_if_t itf,esp_ble_gatts_cb_param_t *) {
  if(event==ESP_GATTS_REG_EVT||event==ESP_GATTS_CONNECT_EVT) gattsIf=itf;
}
void tqtNotifyBegin() { BLEDevice::setCustomGattsHandler(onGatts); }
void tqtNotifyRaw(BLEServer *server,BLECharacteristic *c,const uint8_t *data,uint16_t size) {
  if(!server||!c||gattsIf==ESP_GATT_IF_NONE||!server->getConnectedCount()) return;
  BLE2902 *d=static_cast<BLE2902 *>(c->getDescriptorByUUID(BLEUUID((uint16_t)0x2902)));
  if(d&&!d->getNotifications()) return;
  esp_ble_gatts_send_indicate(gattsIf,server->getConnId(),c->getHandle(),size,const_cast<uint8_t *>(data),false);
}
