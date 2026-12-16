#include "lab.h"
#include "compact_ed25519.h"
#include "esp_now.h"
#include "esp_wifi.h"
#include "esp_mac.h"
#include "esp_event.h"
#include "nvs_flash.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include <stdatomic.h>
#include <psa/crypto.h>

static uint8_t local[6];
static link_t links[2];
static unsigned peers;
static SemaphoreHandle_t idle;
static atomic_uint dropped,unknown,failed;

void wipe(void *p,size_t n)
{
    volatile uint8_t *v=p;
    while(n--) *v++=0;
}

static void rx(const esp_now_recv_info_t *info,const uint8_t *data,int n)
{
    if (!info || !data || n<22 || n>250 || 
        memcmp(info->des_addr,local,6)) {
        atomic_fetch_add(&unknown,1);
        return;
    }
    link_t *link=NULL;
    for (unsigned i=0;i<peers;i++)
        if (!memcmp(info->src_addr,links[i].address,6)) link=&links[i];
    if(!link) {atomic_fetch_add(&unknown,1);return;}
    frame f={.len=n};
    memcpy(f.b,data,n);
    if (!xQueueSend(link->inbox,&f,0)) {
        atomic_fetch_add(&dropped,1);
        atomic_fetch_add(&link->overflow,1);
    }
}

static void tx(const esp_now_send_info_t *info,esp_now_send_status_t status)
{
    if (status!=ESP_NOW_SEND_SUCCESS) atomic_fetch_add(&failed,1);
    xSemaphoreGive(idle);
}

bool transmit(link_t *link,const frame *f)
{
    if (!xSemaphoreTake(idle,pdMS_TO_TICKS(100))) return false;
    if (esp_now_send(link->address,f->b,f->len)==ESP_OK) return true;
    xSemaphoreGive(idle);
    return false;
}

bool receive(link_t *link,frame *f,int ms)
{
    return xQueueReceive(link->inbox,f,pdMS_TO_TICKS(ms))==pdTRUE;
}

static void line(char *p,size_t size)
{
    size_t n=0;
    for (;;) {
        int c=getchar();
        if (c==EOF) {clearerr(stdin);vTaskDelay(1);continue;}
        if (c=='\r' || c=='\n') {if(n) break;continue;}
        REQUIRE(n+1<size);
        p[n++]=c;
    }
    p[n]=0;
}

static void decode(const char *s,uint8_t *out,int n)
{
    REQUIRE(strlen(s)==2*n && strspn(s,"0123456789abcdef")==2*n);
    for (int i=0;i<n;i++) {
        char b[]={s[2*i],s[2*i+1],0};
        out[i]=strtoul(b,NULL,16);
    }
}

static void second_peer(void *arg)
{
    profile(arg);
    vTaskDelete(NULL);
}

void app_main(void)
{
    ESP_ERROR_CHECK(nvs_flash_init());
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    wifi_init_config_t cfg=WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));
    ESP_ERROR_CHECK(esp_wifi_set_channel(6,WIFI_SECOND_CHAN_NONE));
    ESP_ERROR_CHECK(esp_wifi_get_mac(WIFI_IF_STA,local));
    REQUIRE(psa_crypto_init()==PSA_SUCCESS);
    uint8_t sk[64],pk[32],seed[32],link[32];
    esp_fill_random(seed,32);
    compact_ed25519_keygen(sk,pk,seed);
    wipe(seed,sizeof(seed));
    protect_identity(sk);
#ifdef V11_REJECT_SENSOR
    // Announce a different valid public key. The protected signer remains
    // unchanged, so the normal master must reject the third EDHOC flight.
    esp_fill_random(seed,32);
    compact_ed25519_keygen(sk,pk,seed);
    wipe(seed,sizeof(seed));
    wipe(sk,sizeof(sk));
    puts("REJECT_SENSOR_BUILD");
#endif
    printf("LAB,");
    for(int i=0;i<6;i++) printf("%02x",local[i]);
    printf(",");
    for(int i=0;i<32;i++) printf("%02x",pk[i]);
    puts("");
    fflush(stdout);
    char cmd[128],role,addr[13],hex[65],extra;
    idle=xSemaphoreCreateBinary();
    REQUIRE(idle);
    xSemaphoreGive(idle);
    ESP_ERROR_CHECK(esp_now_init());
    peers=1;
    for(unsigned i=0;i<peers;i++) {
        link_t *l=&links[i];
        line(cmd,sizeof(cmd));
        unsigned total=1;
        l->id=1;l->window=1;
        int fields=sscanf(cmd,"%c %12s %64s %3d %4d %1d %1u %1u %1u %c",
            &role,addr,hex,&l->hz,&l->count,&l->test,&l->window,&l->id,&total,&extra);
        REQUIRE(fields==6 || fields==9);
        l->master=role=='M';
#ifdef V11_REJECT_SENSOR
        REQUIRE(role=='S' && l->count>0 && !l->test);
#endif
        int max_mode=3;
#ifdef CONFIG_FREERTOS_GENERATE_RUN_TIME_STATS
        if(l->count) max_mode=9;
#endif
        REQUIRE((l->master || role=='S') && l->hz>=1 && l->hz<=100 &&
                l->count>=0 && l->count<=1000 && l->test>=0 && l->test<=max_mode &&
                l->window>=1 && l->window<=4 && (l->id==1 || l->id==3));
        REQUIRE(total==1 || (total==2 && l->master && !l->count));
        if(i==0) peers=total;
        REQUIRE(total==peers);
        decode(addr,l->address,6);
        decode(hex,l->pin,32);
        REQUIRE(memcmp(pk,l->pin,32) && memcmp(local,l->address,6));
        if(i) REQUIRE(l->id!=links[0].id && memcmp(l->pin,links[0].pin,32) &&
                     memcmp(l->address,links[0].address,6));
        puts("LINK_KEY");
        fflush(stdout);
        line(cmd,sizeof(cmd));
        decode(cmd,link,32);
        wipe(cmd,sizeof(cmd));
        l->inbox=xQueueCreate(16,sizeof(frame));
        REQUIRE(l->inbox);
        if(!i) ESP_ERROR_CHECK(esp_now_set_pmk(link));
        esp_now_peer_info_t pi={.channel=6,.ifidx=WIFI_IF_STA,.encrypt=true};
        memcpy(pi.peer_addr,l->address,6);
        memcpy(pi.lmk,link+16,16);
        ESP_ERROR_CHECK(esp_now_add_peer(&pi));
        wipe(link,sizeof(link));
        wipe(&pi,sizeof(pi));
        if(i+1<peers) puts("NEXT");
    }
    ESP_ERROR_CHECK(esp_now_register_recv_cb(rx));
    ESP_ERROR_CHECK(esp_now_register_send_cb(tx));
    puts("ARMED");
    if(peers==2) REQUIRE(xTaskCreate(second_peer,"peer2",32768,&links[1],1,NULL)==pdPASS);
    profile(&links[0]);
    printf("RADIO,%u,%u,%u,%u\n",atomic_load(&dropped),atomic_load(&unknown),atomic_load(&failed),(unsigned)esp_get_minimum_free_heap_size());
    ESP_ERROR_CHECK(esp_now_deinit());
    puts("DONE");
}
