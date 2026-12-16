#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include "esp_timer.h"
#include "esp_random.h"

typedef struct { int len; uint8_t b[250]; } frame;
#define REQUIRE(expr) do { if (!(expr)) {printf("FAIL,%s,%d\n",__FILE__,__LINE__);abort();} } while (0)
#define now_us esp_timer_get_time
void wipe(void *p,size_t n);
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include <stdatomic.h>
typedef struct {
    uint8_t address[6],pin[32];
    unsigned id,window;
    int hz,count,test;
    bool master;
    QueueHandle_t inbox;
    atomic_uint overflow;
} link_t;
bool transmit(link_t *link,const frame *f);
bool receive(link_t *link,frame *f,int ms);
void protect_identity(uint8_t sk[64]);
void profile(link_t *link);
