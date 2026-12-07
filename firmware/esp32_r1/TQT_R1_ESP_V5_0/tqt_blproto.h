/* Protocolo del cargador TQT-R1 (STM32F103RET6) por USART1 115200 8N1. Version 2 (cargador V1.1).
 * Compartido por el cargador (STM32) y por el firmware del ESP32.
 * Version 2: BEGIN lleva la lista de HW compatibles de la imagen ("2.0,3.0,4.0"). El cargador la compara con el HW de la
 * identidad de la tarjeta ANTES de borrar nada, con el de la identidad nueva (IDENT) y, en END, con el perfil TQTFWM3
 * grabado dentro de la imagen. Si no coincide responde E_HW y no deja registrada la aplicacion.
 *
 * Peticion : A5 | cmd | len(2, LE) | payload(len) | crc16(2, LE)
 * Respuesta: 5A | cmd|0x80 | len(2, LE) | status | datos(len-1) | crc16(2, LE)
 * crc16 = CCITT-FALSE (poly 0x1021, inicial 0xFFFF) sobre cmd..payload.
 *
 * Mapa de flash (pagina de 2 KB):
 *   0x08000000-0x08003FFF  cargador (16 KB, protegido contra escritura con WRP0=0xF0)
 *   0x08004000-0x0807EFFF  aplicacion (hasta 492 KB)
 *   0x0807F000             registro de aplicacion valida (se borra al iniciar una actualizacion)
 *   0x0807F800             identidad de la tarjeta (76 bytes, formato TQT1 esquema 2)
 * RAM 0x2000FFF0: palabra de peticion de cargador (la aplicacion la escribe antes de saltar).
 */
#ifndef TQT_BLPROTO_H
#define TQT_BLPROTO_H

#define TQTBL_SOF_REQ        0xA5u
#define TQTBL_SOF_RESP       0x5Au
#define TQTBL_MAX_PAYLOAD    264u
#define TQTBL_MAX_DATA       256u

#define TQTBL_CMD_HELLO      0x01u   /* -> estado, version, aplicacion */
#define TQTBL_CMD_BEGIN      0x02u   /* size u32, crc32 u32, fw[8], hw_list[24] (40 bytes) */
#define TQTBL_CMD_DATA       0x03u   /* offset u32, datos (1..256, par salvo el ultimo) */
#define TQTBL_CMD_IDENT      0x04u   /* 76 bytes de identidad */
#define TQTBL_CMD_END        0x05u   /* verifica CRC y escribe el registro */
#define TQTBL_CMD_BOOT       0x06u   /* salta a la aplicacion si es valida */

#define TQTBL_OK             0x00u
#define TQTBL_E_CRC          0x01u
#define TQTBL_E_CMD          0x02u
#define TQTBL_E_LEN          0x03u
#define TQTBL_E_STATE        0x04u
#define TQTBL_E_OFFSET       0x05u
#define TQTBL_E_FLASH        0x06u
#define TQTBL_E_VERIFY       0x07u
#define TQTBL_E_SIZE         0x08u
#define TQTBL_E_NOAPP        0x09u
#define TQTBL_E_HW           0x0Au   /* la imagen no declara el HW de esta tarjeta */

#define TQTBL_BL_START       0x08000000u
#define TQTBL_APP_START      0x08004000u
#define TQTBL_REC_ADDR       0x0807F000u
#define TQTBL_ID_ADDR        0x0807F800u
#define TQTBL_APP_MAX        (TQTBL_REC_ADDR - TQTBL_APP_START)
#define TQTBL_ID_SIZE        76u
#define TQTBL_RAM_REQ_ADDR   0x2000FFF0u
#define TQTBL_RAM_REQ_MAGIC  0x51524C42u   /* "BLRQ" */
#define TQTBL_REC_MAGIC      0x43525154u   /* "TQRC" */
#define TQTBL_VERSION        2u
#define TQTBL_BEGIN_LEN      40u
#define TQTBL_HWLIST_LEN     24u   /* lista "2.0,3.0,4.0" terminada en NUL y rellena con ceros */
/* Perfil del firmware (64 bytes, alineado a 4) dentro de la aplicacion: marker[8] mcu[16] fw[8] hw_list[24] schema u16 size u16 addr u32 */
#define TQTBL_FWMETA_MAGIC   "TQTFWM3"
#define TQTBL_FWMETA_SIZE    64u

/* Linea de texto que el cargador emite cada segundo mientras espera (el ESP32 la usa para reanudar). */
#define TQTBL_BEACON         "TQTBL1"
/* Linea que el ESP32 envia a la aplicacion para pedir el cargador (nunca llega por BLE: el puente solo reenvia 4 caracteres). */
#define TQTBL_ENTER_LINE     "TQT_BL_ENTER_v1"
#define TQTBL_ENTER_ACK      "BL_OK"
#endif
