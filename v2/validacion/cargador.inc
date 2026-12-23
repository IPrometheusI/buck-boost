* Cargador solar buck-boost v2. Mismas referencias y nodos que PCB/cargador.kicad_sch.
* Fuera de este archivo: panel (pv), bateria (batp, batn) y señales del micro (pwm_buck, pwm_boost, puente).
* --- entrada y proteccion de polaridad
MQ1 pv gq1 vin AO3401A
R1 gq1 0 10k
C1 vin c1x 220u
RESR1 c1x 0 0.16
C2 vin c2x 15u
RESR2 c2x 0 5m
* --- interruptor alto Q2 y su excitacion
MQ2 sw1 gh vin AO3401A
MQ3 hb pwm_buck 0 BSS138
R2 vin hb 1k
Q4 vin hb gh MMBT3904
Q5 0 hb gh MMBT3906
R3 hb gh 1k
R4 pwm_buck 0 100k
D1 0 sw1 SS54
* --- inductor: 68 uH, 92 mohm tipicos
L1 sw1 l1x 68u IC={il0}
RL1 l1x sw2 0.092
* --- interruptor bajo Q6
R5 pwm_boost gl 22
MQ6 sw2 gl 0 AO3400A
R6 pwm_boost 0 100k
* --- salida: D2 y puente Q7
D2 sw2 vout SS54
MQ7 sw2 gb vout AO3401A
R7 vout gb 100k
MQ8 gb puente 0 BSS138
R8 puente 0 100k
C3 vout c3x 470u
RESR3 c3x 0 0.30
C4 vout c4x 17u
RESR4 c4x 0 5m
* --- fusible rearmable y proteccion de la celda
RF1 vout batp 0.05
R9 batp vdw 100
C5 vdw batn 100n
XU3 od vm oc vdw batn DW01A
MQU4A fd od batn FS8205A
MQU4B fd oc pm FS8205A
R10 vm pm 1k
* --- medicion de corriente
R11 pm 0 0.05
XU2 pm 0 v3v3 isen INA180A1
R12 isen adc_i 1k
C7 adc_i 0 100n
* --- medicion de tensiones y temperatura
R13 vout adc_vo 47k
R14 adc_vo 0 47k
C8 adc_vo 0 10n
R15 vin adc_vi 30k
R16 adc_vi 0 10k
C9 adc_vi 0 100n
R17 vref adc_t 10k
RT1 adc_t 0 10k
C10 adc_t 0 100n
* --- alimentacion de control y referencia
D3 vin vldo B5819W
C11 vldo 0 10u
XU6 vldo v3v3 HT7333A
C12 v3v3 0 10u
R18 v3v3 vref 1.5k
XU5 vref 0 LM4040C25
C13 vref 0 100n
* consumo del micro, el LED y el divisor interno de AREF
RMCU v3v3 0 500
RAREF vref 0 32k

* --- integrados, a nivel de comportamiento
.subckt INA180A1 inp inn vs out
* ganancia 20, salida entre 5 mV y VS - 20 mV, 350 kHz
B1 a 0 V = min(max(20*(v(inp,inn)+{ina_vos})*(1+{ina_eg}), 5m), v(vs)-20m)
R1 a b 1k
C1 b 0 455p
E1 out 0 b 0 1
.ends
.subckt HT7333A in out
* 3,3 V; caida de 90 mV con 40 mA; 2 uA de reposo; diodo parasito de salida a entrada
B1 x 0 V = min(3.3, max(v(in)-0.02, 0))
R1 x y 2
D1 y out DI
Rq in 0 1.6meg
D2 out in DP
.model DI D(Is=1u N=0.02)
.model DP D(Is=1e-12)
.ends
.subckt LM4040C25 k a
B1 k a I = v(k,a) > {vref0}-0.02 ? (v(k,a)-({vref0}-0.0002))/0.3*(v(k,a)>{vref0}-0.0002 ? 1 : 0) + 45u : v(k,a)/55k
.ends
.subckt DW01A od vm oc vcc vss
* sobrecarga 4,30/4,10 V (110 ms), sobredescarga 2,50/2,90 V (55 ms), sobrecorriente 150 mV (7 ms)
* xc y xd valen 1 con falta; los retardos son RC equivalentes
Bc sc 0 V = v(vcc,vss) > {vocp}-0.2*(v(xc)>0.5 ? 1 : 0) ? 1 : 0
Rc sc xc {t_oc/0.693/1u}
Cc xc 0 1u IC=0
Bd sd 0 V = v(vcc,vss) < 2.5+0.4*(v(xd)>0.5 ? 1 : 0) ? 1 : 0
Rd sd xd {55m/0.693/1u}
Cd xd 0 1u IC=0
Bi si 0 V = v(vm,vss) > 0.15 ? 1 : 0
Ri si xi {7m/0.693/1u}
Ci xi 0 1u IC=0
Boc oc 0 V = v(xc) > 0.5 ? min(v(vm),v(vss)) : v(vcc)
Bod od 0 V = (v(xd) > 0.5 || v(xi) > 0.5) ? v(vss) : v(vcc)
Rs vcc vss 1.2meg
.ends
.param il0=0 ina_vos=0 ina_eg=0 vref0=2.5 vocp=4.30 t_oc=110m
