
#include <stdio.h>
#include <stdint.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/i2c_master.h"
#include "esp_err.h"
#include "esp_timer.h"
#include "oled.h"
#include "max30102.h"
#include "display_link.h"

#define SDA_PIN 8
#define SCL_PIN 9
#define MPU6050_ADDR 0x68

#define PWR_MGMT_1  0x6B
#define ACCEL_CONFIG 0x1C
#define GYRO_CONFIG  0x1B
#define ACCEL_XOUT_H 0x3B
#define WHO_AM_I     0x75
#define CONFIG       0x1A
#define SMPLRT_DIV   0x19

static i2c_master_dev_handle_t mpu;

// A sensor failure ends this acquisition session without a reboot loop.
// No stale samples are emitted. Restart explicitly after inspecting connections.
static void acquisition_fault(esp_err_t err) {
    oled_show_fault();
    for(unsigned i=0;i<80;i++) { (void)oled_service(); vTaskDelay(pdMS_TO_TICKS(20)); }
    while (1) {
        printf("IMU_ERROR,%s; acquisition stopped; restart required\n", esp_err_to_name(err));
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
#define IMU_CHECK(call) do { esp_err_t e=(call); if(e!=ESP_OK) acquisition_fault(e); } while(0)

// Write one byte to an MPU6050 register
static void mpu_write(uint8_t reg, uint8_t value)
{
    uint8_t data[2] = {reg, value};

    IMU_CHECK(
        i2c_master_transmit(mpu, data, 2, 100)
    );
}

// Read consecutive MPU6050 registers
static void mpu_read(uint8_t reg, uint8_t *data, size_t len)
{
    IMU_CHECK(
        i2c_master_transmit_receive(
            mpu, &reg, 1, data, len, 100
        )
    );
}

// Combine two bytes into a signed 16-bit value
static int16_t combine_bytes(uint8_t high, uint8_t low)
{
    return (int16_t)(((uint16_t)high << 8) | low);
}

void app_main(void)
{
    i2c_master_bus_handle_t bus;

    i2c_master_bus_config_t config = {
        .i2c_port = I2C_NUM_0,
        .sda_io_num = SDA_PIN,
        .scl_io_num = SCL_PIN,
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = true
    };

    IMU_CHECK(
        i2c_new_master_bus(&config, &bus)
    );

    // AI-assisted addition: one nonfatal startup probe on the existing bus.
    esp_err_t oled_status = oled_probe(bus);
    printf("OLED probe 0x3C: %s (controller/resolution not yet confirmed)\n",
           esp_err_to_name(oled_status));

    // Startup bus check: distinguish missing devices from transaction failures.
    const uint8_t diagnostic_addresses[] = {0x68, 0x69, 0x57};
    for (unsigned i=0;i<sizeof(diagnostic_addresses);i++) {
        esp_err_t status=i2c_master_probe(bus,diagnostic_addresses[i],50);
        printf("I2C probe 0x%02X: %s\n",diagnostic_addresses[i],esp_err_to_name(status));
    }

    i2c_device_config_t mpu_config = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = MPU6050_ADDR,
        .scl_speed_hz = 100000
    };

    IMU_CHECK(
        i2c_master_bus_add_device(bus, &mpu_config, &mpu)
    );

    // Wake up the MPU6050
    mpu_write(PWR_MGMT_1, 0x01);
    vTaskDelay(pdMS_TO_TICKS(100));

    // Accelerometer range: +/- 2g
    mpu_write(ACCEL_CONFIG, 0x00);

    // Gyroscope range: +/- 500 degrees/sec; avoid clipped curl peaks.
    mpu_write(GYRO_CONFIG, 0x08);

    // Enable internal low-pass filtering
    mpu_write(CONFIG, 0x03);

    // Sensor output rate: 1000 / (1 + 19) = 50 Hz
    mpu_write(SMPLRT_DIV, 19);

    // Verify sensor identity
    uint8_t who_am_i;
    mpu_read(WHO_AM_I, &who_am_i, 1);

    printf("MPU6050 WHO_AM_I: 0x%02X\n", who_am_i);

    if (who_am_i != 0x68) {
        acquisition_fault(ESP_ERR_NOT_SUPPORTED);
    }

    printf("MPU6050 initialized successfully!\n");
    esp_err_t oled_init_status = oled_init(bus);
    printf("OLED SSD1306 128x64 TEST init: %s\n", esp_err_to_name(oled_init_status));
    if (oled_init_status == ESP_OK) oled_show_startup();
    esp_err_t ppg_status = max30102_init(bus);
    printf("MAX30102 init: %s\n",esp_err_to_name(ppg_status));
    printf("timestamp_ms,ax,ay,az,gx,gy,gz\n");

    display_link_init();
    TickType_t last_wake = xTaskGetTickCount();

    while (1) {
        uint8_t raw[14];

        mpu_read(ACCEL_XOUT_H, raw, 14);

        // Convert acceleration to units of g
        float ax = combine_bytes(raw[0], raw[1]) / 16384.0f;
        float ay = combine_bytes(raw[2], raw[3]) / 16384.0f;
        float az = combine_bytes(raw[4], raw[5]) / 16384.0f;

        // Bytes 6 and 7 contain temperature data

        // Convert angular velocity to degrees/sec
        float gx = combine_bytes(raw[8], raw[9]) / 65.5f;
        float gy = combine_bytes(raw[10], raw[11]) / 65.5f;
        float gz = combine_bytes(raw[12], raw[13]) / 65.5f;

        long long timestamp_ms = esp_timer_get_time() / 1000;

        printf("%lld,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f\n",
               timestamp_ms, ax, ay, az, gx, gy, gz);

        (void)max30102_service(); // bounded FIFO polling; same I2C owner

        // One small transfer per sample, same owner/task as MPU6050.
        // A complete frame takes 64 samples (~1.28 s), never a blocking full refresh.
        display_link_service();
        esp_err_t display_err = oled_service();
        if (display_err != ESP_OK) printf("OLED disabled after error: %s\n", esp_err_to_name(display_err));
        vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(20));
    }
}
