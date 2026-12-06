idf_component_register(
    SRCS "workout_tracker.c" "display/oled.c" "sensors/max30102.c" "display/display_link.c"
    INCLUDE_DIRS "." "display" "sensors"
    REQUIRES esp_driver_i2c esp_timer esp_driver_usb_serial_jtag
)
