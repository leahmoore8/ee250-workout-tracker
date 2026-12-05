// AI-assisted development: OpenAI Codex.
#pragma once
#include "driver/i2c_master.h"
#include "esp_err.h"
// Single owner: call only from app_main, alongside IMU and OLED.
esp_err_t max30102_init(i2c_master_bus_handle_t bus);
esp_err_t max30102_service(void);
