# TQT_R2_HW20_BASE_V4_0_GENERIC

Uso: python variante_hw20.py TQT_R2_V4_2            -> TQT_R2_HW20_V4_2
     python variante_hw20.py TQT_R2_BASE_V4_0_GENERIC -> TQT_R2_HW20_BASE_V4_0_GENERIC

Diferencias R2 HW 2.0 frente a 3.0 (esquemáticos EAGLE comparados el 2026-12-04):
- Relevadores: mismos pines y misma lógica (IO14 R_01, IO12 R_02, IO26 R_C, activos en alto).
- LED_BLE está en IO35, que en el ESP32 solo es entrada: el LED de la 2.0 no se puede encender.
  IO32 e IO33 son ADC_01/ADC_02 (entradas con pull-up), por eso no se manejan como salida.
- IO27 (R_S) acciona el relevador K1 de la 2.0 (R1_S/R2_S hacia IN_1/IN_2). El FW original de la 2.0
  lo activaba junto con R_C en cada pulso PPON/POFF; esta variante hace lo mismo.
- Perfil: HW "2.0" y nombre TQT-R2-V20-... (la base genérica anuncia TQT_R2_V20_XXXX).
