#include "esp_now.h"
#include <psa/crypto.h>
#include "esp_event.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "nvs_flash.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "lwip/sockets.h"
#include <inttypes.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { CHANNEL=6, PORT=49160, MAX_BYTES=250, HEADER=24, LIMIT=1000, PEERS=8 };
#define SSID "IOT-Auth-LAB"
#define SECOND INT64_C(1000000)
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d\n", __LINE__); abort(); } } while (0)

typedef struct {
    uint8_t mac[6];
    struct sockaddr_in ip;
} endpoint_t;

typedef struct {
    endpoint_t peer;
    int64_t received;
    int len;
    uint8_t data[MAX_BYTES+1];
} packet_t;

typedef struct {
    endpoint_t peer;
    uint32_t run, count, unique, duplicates, errors;
    uint8_t seen[(LIMIT+7)/8];
    uint64_t bytes, service_us;
    int64_t first, last;
    bool used, dirty;
} stream_t;

static stream_t streams[PEERS];
static QueueHandle_t inbox;
static SemaphoreHandle_t ready, tx_idle;
static atomic_uint overflow, mac_fail;
static int sock = -1;
static bool udp, master, ccmp, otp;
static uint8_t pinned[6], keys[32];
static psa_key_id_t seed;
static int64_t epoch_offset;
static unsigned rejected, adjacent, checked, rotations;
static uint64_t verify_us, last_slot;
static atomic_uint filtered;
static uint32_t malformed, full;
static uint32_t latency[LIMIT];
static uint64_t submitted[LIMIT];
static const char *mode(void) { return udp ? "udp" : ccmp ? "ccmp" : otp ? "otp" : "now"; }

static void put32(uint8_t *p, uint32_t v)
{
    v = htonl(v);
    memcpy(p, &v, 4);
}

static uint32_t get32(const uint8_t *p)
{
    uint32_t v;
    memcpy(&v, p, 4);
    return ntohl(v);
}

static void import_seed(const uint8_t *key)
{
    psa_key_attributes_t attr=PSA_KEY_ATTRIBUTES_INIT;
    psa_set_key_type(&attr,PSA_KEY_TYPE_HMAC);
    psa_set_key_usage_flags(&attr,PSA_KEY_USAGE_SIGN_MESSAGE);
    psa_set_key_algorithm(&attr,PSA_ALG_HMAC(PSA_ALG_SHA_256));
    CHECK(psa_import_key(&attr,key,32,&seed)==PSA_SUCCESS);
}

static uint32_t code(uint64_t slot)
{
    uint8_t counter[8], digest[32];
    size_t n;
    put32(counter,slot>>32);
    put32(counter+4,slot);
    CHECK(psa_mac_compute(seed,PSA_ALG_HMAC(PSA_ALG_SHA_256),counter,8,digest,32,&n)==PSA_SUCCESS);
    CHECK(n==32);
    return (get32(digest+(digest[31]&15)) & 0x7fffffffu)%1000000;
}

static int64_t otp_period_us=10*SECOND;
#define GUARD (SECOND/2)
static bool accepts(uint32_t value, int64_t time, bool *neighbor)
{
    uint64_t slot=time/otp_period_us;
    int64_t phase=time%otp_period_us;
    *neighbor=false;
    if (value==code(slot)) return true;
    *neighbor=(phase<=GUARD && slot && value==code(slot-1)) ||
              (phase>=otp_period_us-GUARD && value==code(slot+1));
    return *neighbor;
}

static void seal(uint8_t *p,int len,int64_t now)
{
    if (otp) {
        p[1]='T';
        put32(p+len-4,code((epoch_offset+now)/otp_period_us));
    }
}

static bool verify_code(const packet_t *p)
{
    if (!otp) return true;
    bool neighbor;
    int64_t start=esp_timer_get_time();
    int64_t at=epoch_offset+p->received;
    bool ok=accepts(get32(p->data+p->len-4),at,&neighbor);
    verify_us+=esp_timer_get_time()-start;
    if (checked && last_slot!=at/otp_period_us) rotations++;
    last_slot=at/otp_period_us;
    checked++;
    adjacent+=neighbor;
    rejected+=!ok;
    return ok;
}

static void make_packet(uint8_t *p, int len, uint32_t run, uint32_t seq,
                        uint32_t count, uint64_t time)
{
    memcpy(p, "IB1Q", 4);
    put32(p+4, run);
    put32(p+8, seq);
    put32(p+12, count);
    put32(p+16, time >> 32);
    put32(p+20, time);
    memset(p+HEADER, seq & 255, len-HEADER);
}

static bool valid(const packet_t *p, char kind)
{
    if (p->len < HEADER+(otp?4:0) || p->len > MAX_BYTES || memcmp(p->data,otp?"IT1":"IB1",3) ||
        p->data[3] != kind) return false;
    uint32_t seq=get32(p->data+8), n=get32(p->data+12);
    if (!get32(p->data+4) || n > LIMIT || seq >= n) return false;
    for (int i=HEADER; i<p->len-(otp?4:0); i++)
        if (p->data[i] != (seq & 255)) return false;
    return true;
}

static bool same(const endpoint_t *x, const endpoint_t *y)
{
    if (udp) return x->ip.sin_addr.s_addr == y->ip.sin_addr.s_addr &&
                    x->ip.sin_port == y->ip.sin_port;
    return !memcmp(x->mac,y->mac,6);
}

static void enqueue(const packet_t *p)
{
    if (!xQueueSend(inbox,p,0)) atomic_fetch_add(&overflow,1);
}

static void now_rx(const esp_now_recv_info_t *info, const uint8_t *data, int len)
{
    packet_t p = {.received=esp_timer_get_time(), .len=len};
    if (!info || !data || len < 1 || len > MAX_BYTES) p.len=0;
    else {
        if ((ccmp || otp) && (memcmp(info->src_addr,pinned,6) || (info->des_addr[0]&1))) {
            atomic_fetch_add(&filtered,1);
            return;
        }
        memcpy(p.peer.mac,info->src_addr,6);
        memcpy(p.data,data,len);
    }
    enqueue(&p);
}

static void now_tx(const esp_now_send_info_t *info, esp_now_send_status_t status)
{
    if (status != ESP_NOW_SEND_SUCCESS) atomic_fetch_add(&mac_fail,1);
    xSemaphoreGive(tx_idle);
}

static void udp_rx(void *unused)
{
    for (;;) {
        packet_t p = {0};
        socklen_t addrlen=sizeof(p.peer.ip);
        p.len=recvfrom(sock,p.data,sizeof(p.data),0,(struct sockaddr *)&p.peer.ip,&addrlen);
        p.received=esp_timer_get_time();
        if (p.len < 0) { perror("recvfrom"); vTaskDelay(pdMS_TO_TICKS(50)); continue; }
        enqueue(&p);
    }
}

static bool add_peer(const uint8_t *mac)
{
    if ((ccmp || otp) && memcmp(mac,pinned,6)) return false;
    if (esp_now_is_peer_exist(mac)) return true;
    esp_now_peer_info_t peer = {.channel=CHANNEL, .ifidx=WIFI_IF_STA};
    memcpy(peer.peer_addr,mac,6);
    if (ccmp) {
        peer.encrypt=true;
        memcpy(peer.lmk,keys+16,16);
    }
    return esp_now_add_peer(&peer) == ESP_OK;
}

static bool send_packet(const endpoint_t *to, const uint8_t *data, int len)
{
    if (udp) return sendto(sock,data,len,0,(const struct sockaddr *)&to->ip,
                           sizeof(to->ip)) == len;
    if (!xSemaphoreTake(tx_idle,pdMS_TO_TICKS(100))) return false;
    if (esp_now_send(to->mac,data,len) == ESP_OK) return true;
    xSemaphoreGive(tx_idle);
    return false;
}

static void network_event(void *arg, esp_event_base_t base, int32_t id, void *event)
{
    if (base==IP_EVENT) xSemaphoreGive(ready);
    else if (id==WIFI_EVENT_STA_DISCONNECTED) {
        puts("LINK_DOWN,discard_interrupted_run");
        esp_wifi_connect();
    }
}

static void start_radio(const char *password)
{
    int64_t start=esp_timer_get_time();
    ESP_ERROR_CHECK(nvs_flash_init());
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    if (udp) {
        if (master) CHECK(esp_netif_create_default_wifi_ap());
        else CHECK(esp_netif_create_default_wifi_sta());
    }
    wifi_init_config_t init=WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&init));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    bool ap=udp && master;
    ESP_ERROR_CHECK(esp_wifi_set_mode(ap ? WIFI_MODE_AP : WIFI_MODE_STA));
    if (ap) {
        wifi_config_t cfg={.ap={.ssid=SSID, .channel=CHANNEL, .max_connection=PEERS,
                                    .authmode=WIFI_AUTH_WPA2_PSK}};
        memcpy(cfg.ap.password,password,strlen(password));
        ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_AP,&cfg));
    } else if (udp) {
        wifi_config_t cfg={.sta={.ssid=SSID, .channel=CHANNEL,
                                     .threshold.authmode=WIFI_AUTH_WPA2_PSK}};
        memcpy(cfg.sta.password,password,strlen(password));
        ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA,&cfg));
        ready=xSemaphoreCreateBinary();
        CHECK(ready);
        ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT,IP_EVENT_STA_GOT_IP,network_event,NULL));
        ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT,WIFI_EVENT_STA_DISCONNECTED,network_event,NULL));
    }
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));
    if (!udp) {
        ESP_ERROR_CHECK(esp_wifi_set_channel(CHANNEL,WIFI_SECOND_CHAN_NONE));
        tx_idle=xSemaphoreCreateBinary();
        CHECK(tx_idle);
        xSemaphoreGive(tx_idle);
        ESP_ERROR_CHECK(esp_now_init());
        if (ccmp) ESP_ERROR_CHECK(esp_now_set_pmk(keys));
        if (ccmp || otp) {
            CHECK(add_peer(pinned));
            esp_now_peer_info_t info;
            ESP_ERROR_CHECK(esp_now_get_peer(pinned,&info));
            CHECK(info.encrypt==ccmp);
            memset(keys,0,sizeof(keys));
        }
        ESP_ERROR_CHECK(esp_now_register_send_cb(now_tx));
        ESP_ERROR_CHECK(esp_now_register_recv_cb(now_rx));
    } else {
        if (!master) {
            ESP_ERROR_CHECK(esp_wifi_connect());
            CHECK(xSemaphoreTake(ready,pdMS_TO_TICKS(30000)));
            uint8_t ch;
            wifi_second_chan_t secondary;
            ESP_ERROR_CHECK(esp_wifi_get_channel(&ch,&secondary));
            CHECK(ch == CHANNEL);
        }
        sock=socket(AF_INET,SOCK_DGRAM,IPPROTO_UDP);
        CHECK(sock>=0);
        struct sockaddr_in local={.sin_family=AF_INET,.sin_port=htons(PORT),
                                  .sin_addr.s_addr=htonl(INADDR_ANY)};
        CHECK(bind(sock,(struct sockaddr *)&local,sizeof(local))==0);
        CHECK(xTaskCreate(udp_rx,"udp_rx",4096,NULL,5,NULL)==pdPASS);
    }
    printf("READY,%s,%s,channel=%d,setup_us=%" PRId64 "\n",mode(),
           master ? "master":"sensor",CHANNEL,esp_timer_get_time()-start);
}

static bool observe(stream_t *s, const packet_t *p)
{
    unsigned seq=get32(p->data+8);
    unsigned bit=1u<<(seq%8);
    s->dirty=true;
    if (s->seen[seq/8]&bit) { s->duplicates++; return false; }
    s->seen[seq/8]|=bit;
    if (!s->unique) s->first=p->received;
    s->last=p->received;
    s->bytes+=p->len;
    s->unique++;
    return true;
}

static void report(stream_t *s)
{
    printf("MASTER,%s,%" PRIu32 ",%" PRIu32 ",%" PRIu32 ",%" PRIu32
           ",%" PRIu32 ",%" PRIu64 ",%" PRId64 ",%" PRIu64 ",%u,%u,%" PRIu32
           ",%" PRIu32 ",%" PRIu32 "\n",mode(),s->run,s->count,s->unique,
           s->duplicates,s->errors,s->bytes,s->last-s->first,
           s->service_us/s->unique,atomic_load(&overflow),atomic_load(&mac_fail),
           malformed,full,esp_get_minimum_free_heap_size());
    s->dirty=false;
}

static stream_t *lookup(const packet_t *p)
{
    stream_t *slot=NULL;
    uint32_t run=get32(p->data+4);
    for (int i=0; i<PEERS; i++) {
        stream_t *s=&streams[i];
        if (!s->used) { if (!slot) slot=s; continue; }
        if (same(&s->peer,&p->peer)) {
            if (s->run==run) return s;
            if (p->received-s->last < SECOND) return NULL;
            slot=s;
            break;
        }
        if (!slot && p->received-s->last > 60*SECOND) slot=s;
    }
    if (!slot) return NULL;
    if (slot->dirty) report(slot);
    if (!udp && slot->used && !same(&slot->peer,&p->peer))
        esp_now_del_peer(slot->peer.mac);
    if (!udp && !add_peer(p->peer.mac)) return NULL;
    *slot=(stream_t){.used=true,.peer=p->peer,.run=run,.count=get32(p->data+12)};
    return slot;
}

static void security_stats(void)
{
    if (otp || ccmp)
        printf("AUTH,%s,%u,%u,%u,%u,%" PRIu64 ",%u,%" PRIu32 ",%u\n",
               mode(),checked,rejected,adjacent,rotations,verify_us,
               atomic_load(&filtered),malformed,atomic_load(&overflow));
}

static void run_master(void)
{
    puts("kind,transport,run,planned,unique,duplicates,echo_errors,unique_bytes,span_us,mean_service_us,queue_drops,mac_fail,invalid,no_slot,min_heap");
    int64_t next=esp_timer_get_time()+SECOND;
    for (;;) {
        packet_t p;
        if (xQueueReceive(inbox,&p,pdMS_TO_TICKS(50))) {
            if (!valid(&p,'Q')) malformed++;
            else if (verify_code(&p)) {
                stream_t *s=lookup(&p);
                if (!s) full++;
                else if (s->count!=get32(p.data+12)) malformed++;
                else if (observe(s,&p)) {
                    p.data[3]='E';
                    seal(p.data,p.len,esp_timer_get_time());
                    if (!send_packet(&p.peer,p.data,p.len)) s->errors++;
                    s->service_us+=esp_timer_get_time()-p.received;
                }
            }
        }
        if (esp_timer_get_time()>=next) {
            for (int i=0; i<PEERS; i++) if (streams[i].dirty) report(&streams[i]);
            security_stats();
            next=esp_timer_get_time()+SECOND;
        }
    }
}

static int compare(const void *a,const void *b)
{
    uint32_t x=*(const uint32_t *)a, y=*(const uint32_t *)b;
    return (x>y)-(x<y);
}

static uint32_t percentile(unsigned n,unsigned pct)
{
    return n ? latency[(n*pct+99)/100-1] : 0;
}

static bool match(const packet_t *p, const endpoint_t *peer, uint32_t run,
                  int count, int len, uint32_t *seq, uint32_t *rtt)
{
    if (p->len!=len || !same(&p->peer,peer) || !valid(p,'E') ||
        !verify_code(p) || get32(p->data+4)!=run || get32(p->data+12)!=count) return false;
    *seq=get32(p->data+8);
    uint64_t stamp=((uint64_t)get32(p->data+16)<<32)|get32(p->data+20);
    if (!stamp || stamp!=submitted[*seq] || stamp>(uint64_t)p->received ||
        p->received-stamp>SECOND) return false;
    *rtt=p->received-stamp;
    return true;
}

static void run_sensor(const endpoint_t *peer,int hz,int count,int len)
{
    if (!udp) CHECK(add_peer(peer->mac));
    uint32_t run=esp_random()|1u;
    uint8_t data[MAX_BYTES];
    unsigned slot=0, sent=0, errors=0, missed=0, received=0, duplicates=0, invalid=0;
    bool seen[LIMIT]={0};
    uint64_t total=0;
    printf("START,%s,%" PRIu32 ",%d,%d,%d\n",mode(),run,hz,count,len);
    int64_t start=esp_timer_get_time()+100000;
    int64_t stop=start+count*SECOND/hz;
    int64_t finish=stop+SECOND;
    while (esp_timer_get_time()<finish) {
        int64_t now=esp_timer_get_time();
        int64_t due=slot<count ? start+slot*SECOND/hz : finish;
        if (slot<count && now>=due) {
            if (now>=start+(slot+1)*SECOND/hz) { missed++; slot++; continue; }
            make_packet(data,len,run,slot,count,now);
            seal(data,len,now);
            if (send_packet(peer,data,len)) { submitted[slot]=now; sent++; }
            else errors++;
            slot++;
            continue;
        }
        if (slot==count && received==sent) break;
        packet_t p;
        if (xQueueReceive(inbox,&p,(due-now)/1000)) {
            uint32_t seq,rtt;
            if (!match(&p,peer,run,count,len,&seq,&rtt)) invalid++;
            else if (seen[seq]) duplicates++;
            else { seen[seq]=true; latency[received++]=rtt; total+=rtt; }
        }
    }
    missed+=count-slot;
    security_stats();
    qsort(latency,received,sizeof(latency[0]),compare);
    puts("kind,transport,run,hz,bytes,planned,submitted,missed,send_errors,echoes,duplicates,invalid,queue_drops,mac_fail,mean_us,p50_us,p95_us,p99_us,max_us,window_us,min_heap");
    printf("SENSOR,%s,%" PRIu32 ",%d,%d,%d,%u,%u,%u,%u,%u,%u,%u,%u,%" PRIu64
           ",%" PRIu32 ",%" PRIu32 ",%" PRIu32 ",%" PRIu32 ",%" PRId64 ",%" PRIu32 "\n",
           mode(),run,hz,len,count,sent,missed,errors,received,duplicates,invalid,
           atomic_load(&overflow),atomic_load(&mac_fail),received ? total/received : 0,
           percentile(received,50),percentile(received,95),percentile(received,99),
           percentile(received,100),stop-start,esp_get_minimum_free_heap_size());
}

static void self_test(void)
{
    packet_t p={.received=900};
    stream_t s={0};
    for (int n=HEADER; n<=MAX_BYTES; n++) {
        p.len=n;
        make_packet(p.data,n,7,999,LIMIT,400);
        CHECK(valid(&p,'Q'));
        CHECK(!valid(&p,'E'));
    }
    CHECK(observe(&s,&p) && !observe(&s,&p) && s.unique==1 && s.duplicates==1);
    p.data[3]='E';
    submitted[999]=400;
    uint32_t seq,rtt;
    CHECK(match(&p,&p.peer,7,LIMIT,250,&seq,&rtt) && seq==999 && rtt==500);
    CHECK(!match(&p,&p.peer,8,LIMIT,250,&seq,&rtt));
    p.received+=SECOND;
    CHECK(!match(&p,&p.peer,7,LIMIT,250,&seq,&rtt));
    p.data[249]^=1;
    CHECK(!valid(&p,'E'));
    p.len=23;
    CHECK(!valid(&p,'E'));
    p.len=251;
    CHECK(!valid(&p,'E'));
    for (int i=0;i<100;i++) latency[i]=100-i;
    qsort(latency,100,sizeof(latency[0]),compare);
    CHECK(percentile(100,50)==50 && percentile(100,95)==95 && percentile(100,99)==99);
    CHECK(psa_crypto_init()==PSA_SUCCESS);
    import_seed((const uint8_t *)"12345678901234567890123456789012");
    CHECK(code(1)==119246);
    bool neighbor;
    CHECK(accepts(code(1),2*otp_period_us+GUARD,&neighbor) && neighbor);
    CHECK(!accepts(code(1),2*otp_period_us+GUARD+1,&neighbor));
    CHECK(accepts(code(2),2*otp_period_us-GUARD,&neighbor) && neighbor);
    CHECK(!accepts(code(2),2*otp_period_us-GUARD-1,&neighbor));
    CHECK(psa_destroy_key(seed)==PSA_SUCCESS);
    puts("BASELINE_SELFTEST_PASS");
}

static bool parse_mac(const char *str, uint8_t *mac)
{
    if (strlen(str)!=17) return false;
    for (int i=0;i<6;i++) {
        char pair[3]={str[3*i],str[3*i+1],0};
        if (strspn(pair,"0123456789abcdefABCDEF")!=2 || (i<5 && str[3*i+2]!=':'))
            return false;
        mac[i]=strtoul(pair,NULL,16);
    }
    return !(mac[0]&1) && memcmp(mac,"\0\0\0\0\0\0",6);
}

static bool key_bytes(const char *hex)
{
    if (strlen(hex)!=64 || strspn(hex,"0123456789abcdefABCDEF")!=64) return false;
    for (unsigned i=0;i<32;i++) {
        char byte[]={hex[2*i],hex[2*i+1],0};
        keys[i]=strtoul(byte,NULL,16);
    }
    return true;
}

void app_main(void)
{
    self_test();
    memset(submitted,0,sizeof(submitted));
    uint8_t mac[6];
    ESP_ERROR_CHECK(esp_read_mac(mac,ESP_MAC_WIFI_STA));
    printf("ESP-NOW MAC " MACSTR "\n", MAC2STR(mac));
    endpoint_t peer={.ip={.sin_family=AF_INET,.sin_port=htons(PORT)}};
    peer.ip.sin_addr.s_addr=inet_addr("192.168.4.1");
    char role[10], transport[8], arg[65]={0}, extra;
    int hz=10, count=100, len=76;
    for (;;) {
        puts("Enter master now | master udp PASSWORD | sensor now MAC HZ COUNT BYTES | sensor udp PASSWORD HZ COUNT BYTES | ccmp/otp via run_pair.py");
        fflush(stdout);
        char line[192];
        unsigned pos=0;
        for (;;) {
            int c=getchar();
            if (c==EOF) { clearerr(stdin); vTaskDelay(pdMS_TO_TICKS(10)); continue; }
            if (c=='\r' || c=='\n') { if (pos) break; continue; }
            if (pos<sizeof(line)-1) line[pos++]=c;
        }
        if (pos==sizeof(line)-1) continue;
        line[pos]=0;
        char hex[65];
        int64_t epoch_ms;
        int seconds=10;
        int fields=sscanf(line,"%9s %7s %64s %5d %5d %5d %64s %15" SCNd64 " %5d %c",
                          role,transport,arg,&hz,&count,&len,hex,&epoch_ms,&seconds,&extra);
        if (fields<2) continue;
        master=!strcmp(role,"master");
        udp=!strcmp(transport,"udp");
        ccmp=!strcmp(transport,"ccmp");
        otp=!strcmp(transport,"otp");
        if (ccmp || otp) {
            if ((otp ? (fields!=8 && fields!=9) : fields!=7) || !parse_mac(arg,pinned) || !key_bytes(hex)) continue;
            if (!master && (strcmp(role,"sensor") || hz<1 || hz>100 ||
                            count<1 || count>LIMIT || len<HEADER+(otp?4:0) || len>MAX_BYTES)) continue;
            if (otp) {
                if (seconds<5 || seconds>3600 || epoch_ms<60000 || epoch_ms>9999999999999LL) continue;
                otp_period_us=seconds*SECOND;
                printf("OTP_PERIOD,%d\n",seconds);
                epoch_offset=epoch_ms*1000-esp_timer_get_time();
                import_seed(keys);
            }
            memcpy(peer.mac,pinned,6);
            memset(hex,0,sizeof(hex));
            memset(line,0,sizeof(line));
            break;
        }
        if (!udp && strcmp(transport,"now")) continue;
        if (master && fields!=(udp ? 3:2)) continue;
        if (!master && (strcmp(role,"sensor") || fields!=6 || hz<1 || hz>100 ||
                         count<1 || count>LIMIT || len<HEADER || len>MAX_BYTES)) continue;
        if (udp && (strlen(arg)<12 || strlen(arg)>63)) continue;
        if (!udp && !master && !parse_mac(arg,peer.mac)) continue;
        break;
    }
    inbox=xQueueCreate(32,sizeof(packet_t));
    CHECK(inbox);
    start_radio(arg);
    if (master) run_master();
    else run_sensor(&peer,hz,count,len);
    puts("DONE,reset_before_next_run");
}
