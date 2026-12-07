// AI-assisted development: OpenAI Codex.
#include "display_link.h"
#include "oled.h"
#include "esp_timer.h"
#include "sdkconfig.h"
#include "driver/usb_serial_jtag.h"
#include "driver/usb_serial_jtag_vfs.h"
#include <stdio.h>
#include <string.h>
static int input=-1;
static char line[96];
static unsigned used;
static bool discard, pending, offline;
static int64_t last_rx, last_render;
static oled_metrics_t next;
void display_link_init(void) {
    // IDF 6.0 VFS availability queries the installed driver's RX ring buffer.
    // Opening a VFS device alone does not install or drain that buffer.
    usb_serial_jtag_driver_config_t cfg={.rx_buffer_size=512,.tx_buffer_size=2048};
    esp_err_t err=usb_serial_jtag_is_driver_installed()?ESP_OK:usb_serial_jtag_driver_install(&cfg);
    if(err==ESP_OK) {
        usb_serial_jtag_vfs_use_driver();
        input=1;
    }
    last_rx=esp_timer_get_time();
    printf("DISPLAY_INIT,%s,driver=%d\n",esp_err_to_name(err),usb_serial_jtag_is_driver_installed());
}
static void accept_line(void) {
    char state[16],extra;
    unsigned set,reps,rest,hr,test,id,held=0;
    if(!strncmp(line,"DISPLAY2,",9)) {
        if(sscanf(line,"DISPLAY2,%15[^,],%u,%u,%u,%u,%u,%u,%u%c",state,&set,&reps,&rest,&hr,&test,&held,&id,&extra)!=8 || held>1) return;
    } else if(sscanf(line,"DISPLAY1,%15[^,],%u,%u,%u,%u,%u,%u%c",state,&set,&reps,&rest,&hr,&test,&id,&extra)!=7) return;
    if(set>99 || reps>99 || rest>5999 || (hr!=0 && (hr<40 || hr>180)) || test>1) return;
    oled_state_t mode;
    if(!strcmp(state,"EXERCISING")) mode=OLED_EXERCISING;
    else if(!strcmp(state,"RECOVERING")) mode=OLED_RECOVERING;
    else if(!strcmp(state,"WAITING")) mode=OLED_WAITING;
    else if(!strcmp(state,"OFFLINE")) mode=OLED_OFFLINE;
    else return;
    next=(oled_metrics_t){.state=mode,.set=set,.reps=reps,.rest_seconds=rest,.heart_rate=(int)hr,.test_data=test,.heart_rate_held=held};
    pending=true;offline=false;last_rx=esp_timer_get_time();
    printf("DISPLAY_ACK,%u\n",id);
}
void display_link_service(void) {
    // Read at most 96 bytes per IMU cycle; no blocking or unbounded parser work.
    char bytes[96]; int n=input<0?0:usb_serial_jtag_read_bytes(bytes,sizeof(bytes),0);
    if(n>0) printf("DISPLAY_RX,%d\n",n);
    for(int i=0;i<n;i++) {
        char c=bytes[i];
        if(c=='\n') {
            if(!discard) {line[used]=0;accept_line();}
            used=0;discard=false;
        } else if(c!='\r' && !discard) {
            if(used<sizeof(line)-1) line[used++]=c;
            else {discard=true;used=0;}
        }
    }
    int64_t now=esp_timer_get_time();
    if(now-last_rx>5000000 && !offline) {
        next=(oled_metrics_t){.state=OLED_OFFLINE};pending=true;offline=true;
    }
    if(pending && !oled_busy() && now-last_render>=2000000) {
        esp_err_t err=oled_show_metrics(&next);
        if(err==ESP_OK) {pending=false;last_render=now;}
        else {pending=false;printf("DISPLAY_ERROR,%s\n",esp_err_to_name(err));}
    }
}
