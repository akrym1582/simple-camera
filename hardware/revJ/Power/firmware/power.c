// P2.0   ATtiny402, factory OSCCFG 20 MHz / 6. Prototype only.
#define F_CPU 3333333UL
#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/sleep.h>
#include <util/delay.h>
#include <stdint.h>
#define KEY PIN1_bm
#define SAFE PIN2_bm
#define RUN PIN3_bm
#define TX PIN6_bm
#define REF_MV 1100UL // calibrate against VB after assembly
ISR(PORTA_PORT_vect){ PORTA.INTFLAGS=KEY; }
static uint8_t key(void){return VPORTA.IN & KEY;}
static uint8_t safe(void){return VPORTA.IN & SAFE;}
static void wait_for_key(void){
    // 押したままの再起動を避けるため、いったんボタンが離れるまで待つ。
    while(key()) _delay_ms(10);
    cli();
    PORTA.PIN1CTRL=PORT_ISC_BOTHEDGES_gc;
    PORTA.INTFLAGS=KEY;
    if(!key()){
        sleep_enable();
        sei();
        sleep_cpu();
        cli();
        sleep_disable();
    }
    PORTA.PIN1CTRL=0;
    _delay_ms(40);
}
// Q4 inverts. 4800 8N1. Interrupts disabled while awake.
static void put(uint8_t c){
    uint16_t frame=((uint16_t)c<<1)|0x200;
    for(uint8_t i=0;i<10;i++){
        if(frame&1) VPORTA.OUT &= ~TX;
        else VPORTA.OUT |= TX;
        _delay_us(205);
        frame>>=1;
    }
}
static void num(uint16_t v){
    for(uint16_t d=1000;d;d/=10){put('0'+(v/d)%10); }
}
static uint16_t readadc(uint8_t mux){
    ADC0.MUXPOS=mux;
    uint16_t s=0;
    for(uint8_t i=0;i<9;i++){
        ADC0.COMMAND=ADC_STCONV_bm;
        while(!(ADC0.INTFLAGS & ADC_RESRDY_bm)){}
        uint16_t t=ADC0.RES;
        ADC0.INTFLAGS=ADC_RESRDY_bm;
        // 入力切替直後の1回を捨て、残り8回の平均で読みのばらつきを抑える。
        if(i)s+=t;
    }
    return (s+4)/8;
}
static uint16_t vb,mid;
static uint8_t sample(void){
    uint16_t r=readadc(ADC_MUXPOS_INTREF_gc);
    if(r<270||r>700)return 0;
    // 10ビットADCで既知の内部基準を読み、電源電圧を mV で逆算する。
    vb=1024UL*REF_MV/r;
    // R5 と R6 で中点電圧が半分になるため、1024 の代わりに 512 で割る。
    mid=(uint32_t)readadc(ADC_MUXPOS_AIN7_gc)*vb/512;
    return mid<vb && vb<3350;
}
static uint8_t enough(uint16_t total,uint16_t cell){
    // 直列2本の片方だけ弱る場合もある。中点と総電圧との差から各セルを判定する（mV）。
    return vb>=total && mid>=cell && vb-mid>=cell;
}
int main(void){
    PORTA.OUTCLR=RUN|TX;
    PORTA.DIRSET=RUN|TX;
    PORTA.PIN7CTRL=PORT_ISC_INPUT_DISABLE_gc;
    set_sleep_mode(SLEEP_MODE_PWR_DOWN);
    VREF.CTRLA=VREF_ADC0REFSEL_1V1_gc;
    ADC0.CTRLC=ADC_REFSEL_VDDREF_gc|ADC_PRESC_DIV16_gc;
    ADC0.SAMPCTRL=16;
    for(;;){
        PORTA.OUTCLR=RUN|TX;
        ADC0.CTRLA=0; VREF.CTRLB=0;
        wait_for_key();
        if(!key()||!safe())continue;
        VREF.CTRLB=VREF_ADC0REFEN_bm;
        ADC0.CTRLA=ADC_ENABLE_bm;
        // 基準電圧とADCを有効にした直後は、測定前に安定を待つ（ms）。
        _delay_ms(12);
        if(!sample()||!enough(2350,1100)||!safe())continue;
        PORTA.OUTSET=RUN;
        uint16_t hold=0,low=0,tick=0;
        // SAFE が下がるかループを抜けると、外側の先頭で RUN を下げて昇圧要求を取り消す。
        while(safe()){
            // 長押しはループ回数で数える。10 ms の待ちに測定・送信の時間も加わる。
            if(key()){if(++hold>=1200)break;}else hold=0;
            if(!(tick++%40)){
                // 測定異常や停止下限割れはすぐ停止。警告域だけなら連続25回で停止する。
                if(!sample()||!enough(2120,970))break;
                uint8_t warn=!enough(2260,1050);
                if(warn){if(++low>=25)break;}else low=0;
                put('K');put(',');num(vb);put(',');num(mid);
                put(',');put('0'+warn);put('\n');
            }
            _delay_ms(10);
        }
    }
}
