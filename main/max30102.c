// AI-assisted development: OpenAI Codex.
// Register definitions: Analog Devices MAX30102 datasheet Rev 1.
#include "max30102.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <stdio.h>
#include <inttypes.h>
static i2c_master_dev_handle_t sensor;
static bool active;
static uint32_t sequence;
static esp_err_t rd(uint8_t reg, uint8_t *buf, size_t n) {
    return i2c_master_transmit_receive(sensor,&reg,1,buf,n,20);
}
static esp_err_t wr(uint8_t reg,uint8_t value) {
    uint8_t b[]={reg,value}; return i2c_master_transmit(sensor,b,2,20);
}
#define TRY(call) do {esp_err_t e=(call); if(e!=ESP_OK) return e;} while(0)
esp_err_t max30102_init(i2c_master_bus_handle_t bus) {
    active=false; sequence=0;
    TRY(i2c_master_probe(bus,0x57,50));
    i2c_device_config_t cfg={.dev_addr_length=I2C_ADDR_BIT_LEN_7,
        .device_address=0x57,.scl_speed_hz=100000};
    TRY(i2c_master_bus_add_device(bus,&cfg,&sensor));
    uint8_t ids[2]; TRY(rd(0xFE,ids,2));
    printf("MAX30102 revision=0x%02X part=0x%02X (expected 0x15)\n",ids[0],ids[1]);
    if(ids[1]!=0x15) return ESP_ERR_NOT_SUPPORTED;
    TRY(wr(0x09,0x40)); // reset; bounded startup wait, before IMU loop
    uint8_t mode=0x40;
    for(unsigned i=0;i<10 && (mode&0x40);i++) {
        vTaskDelay(pdMS_TO_TICKS(10)); TRY(rd(0x09,&mode,1));
    }
    if(mode&0x40) return ESP_ERR_TIMEOUT;
    TRY(wr(0x02,0)); TRY(wr(0x03,0)); // poll; no interrupt pin needed
    TRY(wr(0x08,0)); // no averaging, no rollover
    TRY(wr(0x0A,0x23)); // 4096 nA range, 50 Hz, 411 us / 18 bits
    TRY(wr(0x0C,0x20)); TRY(wr(0x0D,0x20)); // ~6.4 mA each LED
    TRY(wr(0x04,0)); TRY(wr(0x05,0)); TRY(wr(0x06,0));
    uint8_t status[2]; TRY(rd(0,status,2));
    TRY(wr(0x09,0x03)); // red + IR mode; no SpO2 calculation
    uint8_t settings[6]; TRY(rd(0x08,settings,6));
    if(settings[0]!=0 || settings[1]!=3 || settings[2]!=0x23 ||
       settings[4]!=0x20 || settings[5]!=0x20) return ESP_ERR_INVALID_RESPONSE;
    active=true;
    printf("MAX30102 raw red+IR ready: 50 Hz, 18 bit, no averaging; HR unavailable\n");
    return ESP_OK;
}
static esp_err_t poll_fifo(void) {
    uint8_t status; TRY(rd(0,&status,1));
    if(status&1) return ESP_ERR_INVALID_STATE; // brownout/reset: stop timebase
    uint8_t pointers[3]; TRY(rd(0x04,pointers,3));
    if(pointers[1]&31) return ESP_ERR_INVALID_SIZE; // overflow: never hide loss
    unsigned count=(pointers[0]-pointers[2])&31;
    if(!count && (status&0x80)) return ESP_ERR_INVALID_SIZE; // full vs empty
    if(count>4) count=4; // bound work; drain remaining samples next iteration
    if(!count) return ESP_OK;
    uint8_t bytes[24]; TRY(rd(0x07,bytes,count*6));
    int64_t read_us=esp_timer_get_time(); // FIFO read time, NOT sample time
    for(unsigned i=0;i<count;i++) {
        uint8_t *b=bytes+6*i;
        uint32_t red=(((uint32_t)b[0]<<16)|((uint32_t)b[1]<<8)|b[2])&0x3FFFF;
        uint32_t ir=(((uint32_t)b[3]<<16)|((uint32_t)b[4]<<8)|b[5])&0x3FFFF;
        unsigned flags=(status&0x20)?1:0; // ambient cancellation overflow
        if(red==0x3FFFF || ir==0x3FFFF) flags|=2; // ADC clipping
        printf("PPG1,%"PRIu32",%"PRId64",%"PRIu32",%"PRIu32",%u\n",
               sequence++,read_us,red,ir,flags);
    }
    return ESP_OK;
}
esp_err_t max30102_service(void) {
    if(!active) return ESP_OK;
    esp_err_t err=poll_fifo();
    if(err!=ESP_OK) {
        active=false;
        // Best effort shut down LEDs; never abort the working IMU task.
        (void)wr(0x09,0x80);
        printf("PPG_ERROR,%s; acquisition disabled until restart\n",esp_err_to_name(err));
    }
    return err;
}
