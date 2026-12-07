// AI-assisted development: OpenAI Codex. Provisional SSD1306 128x64 driver.
#include "oled.h"
#include <stdio.h>
#include <string.h>
static i2c_master_dev_handle_t display;
static uint8_t frame[1024];
static unsigned cursor = 1024;
static bool available;
static unsigned failures, cooldown;
// FreeRTOS ticks are 10 ms; sub-tick timeouts become zero in the I2C driver.
#define OLED_TRANSFER_TIMEOUT_MS 20
// Original compact 3x5 glyph rows, packed from top to bottom (15 bits).
static const uint16_t letters[] = {
  0x5F6D,0x6BAE,0x3923,0x6B6E,0x79A7,0x79A4,0x396B,0x5BED,0x7497,
  0x126A,0x5BAD,0x4927,0x5FED,0x5F7D,0x2B6A,0x6BA4,0x2B7B,0x6BAD,
  0x388E,0x7492,0x5B6F,0x5B6A,0x5BFD,0x5AAD,0x5A92,0x72A7
};
static const uint16_t digits[] = {0x7B6F,0x2697,0x73E7,0x73CF,0x5BC9,0x79CF,0x79EF,0x7249,0x7BEF,0x7BCF};
static uint16_t glyph(char c) {
    if(c>='A' && c<='Z') return letters[c-'A'];
    if(c>='0' && c<='9') return digits[c-'0'];
    if(c==':') return 0x0410;
    if(c=='-') return 0x01C0;
    return 0;
}
static void text(unsigned x, unsigned y, const char *s, unsigned scale) {
    for(;*s;s++,x+=4*scale) {
        uint16_t bits=glyph(*s);
        for(unsigned row=0;row<5;row++) for(unsigned col=0;col<3;col++) {
            if(!(bits & (1U<<(14-row*3-col)))) continue;
            for(unsigned dy=0;dy<scale;dy++) for(unsigned dx=0;dx<scale;dx++) {
                unsigned px=x+col*scale+dx, py=y+row*scale+dy;
                if(px<128 && py<64) frame[px+(py/8)*128] |= 1U<<(py%8);
            }
        }
    }
}
esp_err_t oled_probe(i2c_master_bus_handle_t bus) {return i2c_master_probe(bus,0x3C,50);}
esp_err_t oled_init(i2c_master_bus_handle_t bus) {
    esp_err_t err=oled_probe(bus);
    if(err!=ESP_OK) return err;
    i2c_device_config_t cfg={.dev_addr_length=I2C_ADDR_BIT_LEN_7,.device_address=0x3C,.scl_speed_hz=100000};
    err=i2c_master_bus_add_device(bus,&cfg,&display);
    if(err!=ESP_OK) return err;
    // SSD1306: off, clock, 64-row multiplex, offset, charge pump,
    // page addressing, segment/COM remap, COM pins, contrast, precharge,
    // VCOM, RAM display, normal, scroll off, on.
    const uint8_t init[]={0x00,0xAE,0xD5,0x80,0xA8,0x3F,0xD3,0,0x40,
        0x8D,0x14,0x20,0x02,0xA1,0xC8,0xDA,0x12,0x81,0x7F,
        0xD9,0xF1,0xDB,0x40,0xA4,0xA6,0x2E,0xAF};
    err=i2c_master_transmit(display,init,sizeof(init),50);
    available=err==ESP_OK;
    cooldown=5; // ~100 ms settling, spread across IMU iterations
    failures=0;
    return err;
}
bool oled_busy(void) {return available && cursor<sizeof(frame);}
void oled_show_startup(void) {
    memset(frame,0,sizeof(frame));
    text(4,4,"WORKOUT TRACKER",2);
    text(16,26,"SYSTEM READY",2);
    text(4,50,"HR: --",2);
    cursor=0;
}
esp_err_t oled_show_metrics(const oled_metrics_t *m) {
    if(!m) return ESP_ERR_INVALID_ARG;
    if(!available) return ESP_ERR_INVALID_STATE;
    if(oled_busy()) return ESP_ERR_INVALID_STATE; // retry later; no torn frame
    if(m->set>99 || m->reps>99 || m->rest_seconds>5999 || m->heart_rate>999 ||
       m->state<OLED_EXERCISING || m->state>OLED_FAULT) return ESP_ERR_INVALID_ARG;
    memset(frame,0,sizeof(frame));
    char line[32];
    if(m->state==OLED_OFFLINE || m->state==OLED_FAULT) {
        text(4,12,m->state==OLED_FAULT?"SENSOR FAULT":"HOST OFFLINE",2);
        text(4,40,"HR: --",2);
    } else if(m->state==OLED_WAITING) {
        text(4,12,"WAITING",3);
        if(m->heart_rate>0) snprintf(line,sizeof(line),"HR: %d BPM",m->heart_rate);
        else snprintf(line,sizeof(line),"HR: --");
        text(4,40,line,2);
    } else if(m->state==OLED_READY) {
        text(24,12,"READY",4); text(16,40,"FOR NEXT SET",2);
    } else {
        snprintf(line,sizeof(line),"SET %02u%s",m->set,m->state==OLED_RECOVERING?" COMPLETE":"");
        text(4,2,line,2);
        if(m->state==OLED_EXERCISING) snprintf(line,sizeof(line),"%02u REPS",m->reps);
        else snprintf(line,sizeof(line),"REST: %02u:%02u",m->rest_seconds/60,m->rest_seconds%60);
        text(4,20,line,m->state==OLED_EXERCISING?3:2);
        if(m->heart_rate>0) snprintf(line,sizeof(line),"HR: %d BPM",m->heart_rate);
        else snprintf(line,sizeof(line),"HR: --");
        text(4,40,line,2);
        text(4,55,m->state==OLED_EXERCISING?"EXERCISING":"RECOVERING",1);
    }
    if(m->test_data) text(108,58,"TEST",1);
    cursor=0; return ESP_OK;
}
esp_err_t oled_service(void) {
    if(!oled_busy()) return ESP_OK;
    if(cooldown) {cooldown--;return ESP_OK;}
    unsigned column=cursor%128,page=cursor/128;
    uint8_t cmd[]={0x00,(uint8_t)(0xB0+page),(uint8_t)(column&15),(uint8_t)(0x10|(column>>4))};
    uint8_t data[17]={0x40}; memcpy(data+1,frame+cursor,16);
    esp_err_t err=i2c_master_transmit(display,cmd,sizeof(cmd),OLED_TRANSFER_TIMEOUT_MS);
    const char *stage="position";
    if(err==ESP_OK) {stage="pixels"; err=i2c_master_transmit(display,data,sizeof(data),OLED_TRANSFER_TIMEOUT_MS);}
    if(err!=ESP_OK) {
        printf("OLED transfer cursor=%u stage=%s error=%s\n",cursor,stage,esp_err_to_name(err));
        if(++failures<3) {cooldown=10;return ESP_OK;}
        available=false;return err; // bounded retries, then IMU-only operation
    }
    failures=0;
    cursor+=16;
    if(cursor==sizeof(frame)) printf("OLED frame transfer complete\n");
    return ESP_OK;
}

void oled_show_fault(void) {
    // Replace pending content immediately; same app task owns the buffer.
    cursor=sizeof(frame);
    oled_metrics_t m={.state=OLED_FAULT};
    (void)oled_show_metrics(&m);
}
