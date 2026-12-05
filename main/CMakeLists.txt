idf_component_register(
    SRCS "workout_tracker.c" "oled.c" "max30102.c" "display_link.c"
    INCLUDE_DIRS "."
    REQUIRES esp_driver_i2c esp_timer
)