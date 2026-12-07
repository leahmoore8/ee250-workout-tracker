#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "driver/i2c_master.h"
#include "esp_err.h"
// AI-assisted development: OpenAI Codex. Single owner: app task only.
// Future MQTT callbacks must queue snapshots to app_main, not call this API.
typedef enum { OLED_EXERCISING, OLED_RECOVERING, OLED_READY, OLED_OFFLINE, OLED_WAITING, OLED_FAULT } oled_state_t;
typedef struct {
    oled_state_t state;
    unsigned set, reps, rest_seconds;
    int heart_rate; // <=0 means unavailable, rendered as --
    bool heart_rate_held; // retained historical average, not a fresh estimate
    bool test_data; // visibly labels example metrics
} oled_metrics_t;
esp_err_t oled_probe(i2c_master_bus_handle_t bus);
esp_err_t oled_init(i2c_master_bus_handle_t bus);
void oled_show_startup(void);
esp_err_t oled_show_metrics(const oled_metrics_t *metrics);
// Sends at most 16 display bytes per call; call after each IMU sample.
esp_err_t oled_service(void);
bool oled_busy(void);

void oled_show_fault(void);
