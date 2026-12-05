// AI-assisted development: OpenAI Codex.
#include "display_link.h"
#include "oled.h"
#include "esp_timer.h"
#include "sdkconfig.h"
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>
static int input=-1;
static char line[96];
static unsigned used;
static bool discard, pending, offline;
static int64_t last_rx, last_render;
static oled_metrics_t next;
void display_link_init(void) {
#if CONFIG_ESP_CONSOLE_SECONDARY_USB_SERIAL_JTAG
    input=open("/dev/secondary",O_RDONLY|O_NONBLOCK);
#elif CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG
    input=open("/dev/usbserjtag",O_RDONLY|O_NONBLOCK);
#endif
    last_rx=esp_timer_get_time();
    printf("Display USB input: %s\n",input>=0?"ready":"unavailable");
}
static void accept_line(void) {
    char state[16],extra;
    unsigned set,reps,rest,hr,test;
    if(sscanf(line,"DISPLAY1,%15[^,],%u,%u,%u,%u,%u%c",state,&set,&reps,&rest,&hr,&test,&extra)!=6) return;
    if(set>99 || reps>99 || rest>5999 || hr!=0 || test>1) return;
    oled_state_t mode;
    if(!strcmp(state,"EXERCISING")) mode=OLED_EXERCISING;
    else if(!strcmp(state,"RECOVERING")) mode=OLED_RECOVERING;
    else if(!strcmp(state,"WAITING")) mode=OLED_WAITING;
    else if(!strcmp(state,"OFFLINE")) mode=OLED_OFFLINE;
    else return;
    next=(oled_metrics_t){.state=mode,.set=set,.reps=reps,.rest_seconds=rest,.heart_rate=0,.test_data=test};
    pending=true;offline=false;last_rx=esp_timer_get_time();
}
void display_link_service(void) {
    // Read at most 96 bytes per IMU cycle; no blocking or unbounded parser work.
    char bytes[96]; int n=input<0?0:read(input,bytes,sizeof(bytes));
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
        if(oled_show_metrics(&next)==ESP_OK) {pending=false;last_render=now;}
    }
}
