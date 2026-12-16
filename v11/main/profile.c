#include "lab.h"
#include <psa/crypto.h>
#include "handshake_driver.h"
#include "edhoc_cipher_suite_4.h"
#ifdef CONFIG_FREERTOS_GENERATE_RUN_TIME_STATS
#include "esp_system.h"
#include "esp_ipc.h"
#include "freertos/task.h"
// Finite bench only. One peer, one task. Runtime statistics count scheduled
// non-idle time, not interrupt load or electrical consumption.
static struct {
    unsigned sent,bytes,stream[4],received;
    int64_t first,last;
    uint32_t idle[2][2],stamp[2];
} bench;
static void wake_other_core(void *unused) { (void)unused; }
static void snapshot(int end)
{
    // Runtime counters are committed on switch-out. Force a switch even
    // when core 1 would otherwise stay in the idle task for the whole trial.
    REQUIRE(esp_ipc_call_blocking(1,wake_other_core,NULL)==ESP_OK);
    TaskStatus_t tasks[32];
    unsigned n=uxTaskGetSystemState(tasks,32,&bench.stamp[end]);
    unsigned mask=0;
    for(unsigned i=0;i<n;i++) for(int j=0;j<2;j++) {
        if(!strcmp(tasks[i].pcTaskName,j?"IDLE1":"IDLE0")) {
            bench.idle[end][j]=tasks[i].ulRunTimeCounter;
            mask|=1u<<j;
        }
    }
    REQUIRE(mask==3);
}
static void sample_time(void)
{
    bench.last=now_us();
    if(!bench.first) bench.first=bench.last;
}
#endif

enum { READY=0x10,ANCHOR,CONFIRM,REQUEST,ACTIVATED,
       SAMPLE=0x20,RECEIPT,COMBINED,CONFIRMED,REKEY };
enum { R=1000000, PPM=1000, Q=100, BS=100, BU=100, D=34000, MAX_SEQ=1<<24 };
enum state { WAIT_READY,WAIT_ANCHOR,PENDING,WAIT_CONFIRM,BARRIER,ACTIVE };
static const uint8_t sizes[0x25]={[READY]=0,[ANCHOR]=16,[CONFIRM]=20,[REQUEST]=5,
    [ACTIVATED]=20,[SAMPLE]=38,[RECEIPT]=5,[COMBINED]=21,[CONFIRMED]=4,[REKEY]=0};

typedef struct {frame in,out; int64_t born,last;} cache;
typedef struct {
    link_t *link;
    unsigned epoch,value,last_age;
    int64_t activity,next_update;
    bool master;
    uint8_t cid[2][8],sid[8],token[16],pending[16];
    psa_key_id_t key[2];
    uint32_t tx_seq,high;
    uint64_t bitmap;
    int64_t start,derived,mark,period,horizon;
    unsigned bad_tag,replays,authenticated,admitted,released,late,uncertain,denied,stale;
    unsigned renewals,retries,malformed,misses,submitted,answers,failed_tx;
    uint64_t verify_us,age_max,rtt_sum;
    int64_t rtt[1000];
    struct edhoc_context ctx;
    struct handshake_endpoint ep;
    struct hs_identity ids[2];
    uint8_t ccs[2][50];
    int test_mode;
    cache flight,control,activation,sample;
    enum state state;
    frame waiting;
    int64_t deadline;
    unsigned attempt;
    uint32_t anchor_seq,challenge_seq,confirm_seq;
    uint64_t latest;
    int64_t pending_mark;
    bool deferred;
} session_t;

static uint32_t u32(const uint8_t *p)
{
    return (uint32_t)p[0]<<24 | (uint32_t)p[1]<<16 | (uint32_t)p[2]<<8 | p[3];
}
static uint64_t u64(const uint8_t *p) {return (uint64_t)u32(p)<<32 | u32(p+4);}
static void put(uint8_t *p,uint32_t x) {p[0]=x>>24;p[1]=x>>16;p[2]=x>>8;p[3]=x;}
static void put64(uint8_t *p,uint64_t x) {put(p,x>>32);put(p+4,x);}
static void random_id(uint8_t *p,int n)
{
    do {esp_fill_random(p,n);} while (!memcmp(p,(uint8_t[16]){0},n));
}
static bool send_frame(session_t *s,const frame *f)
{
#ifdef CONFIG_FREERTOS_GENERATE_RUN_TIME_STATS
    if(s->link->count && bench.first) {bench.sent++;bench.bytes+=f->len;}
#endif
    bool ok=transmit(s->link,f);
    s->failed_tx+=!ok;
    return ok;
}
static void header(session_t *s,frame *f,unsigned type,uint32_t seq,int n)
{
    f->len=22+n+(seq?16:0);
    put(f->b,0x49410200|type);
    put(f->b+4,s->link->id);
    memcpy(f->b+8,seq?s->sid:s->cid[0],8);
    put(f->b+16,seq);
    f->b[20]=0;f->b[21]=n;
}
static bool framed(session_t *s,const frame *f)
{
    return f->len>=22 && f->len<=250 && (u32(f->b)>>8)==0x494102 &&
        u32(f->b+4)==s->link->id && !f->b[20];
}

static void remember(cache *c,const frame *in,const frame *out)
{
    c->in=*in;c->out=*out;c->born=c->last=now_us();
}
static bool duplicate(session_t *s,cache *c,const frame *in)
{
    int64_t t=now_us();
    if (!c->in.len || t-c->born>=15000000 || in->len!=c->in.len ||
        memcmp(in->b,c->in.b,in->len)) return false;
    if (t-c->last>=250000) {send_frame(s,&c->out);c->last=t;s->retries++;}
    return true;
}

// One random wrapping key and exactly one encryption per boot. Keep the
// lab signing secret out of the session object, including during backoff.
static psa_key_id_t wrapping;
static uint8_t sealed[80],public_key[32],nonce[12];

void protect_identity(uint8_t sk[64])
{
    psa_key_attributes_t attr=PSA_KEY_ATTRIBUTES_INIT;
    psa_set_key_type(&attr,PSA_KEY_TYPE_CHACHA20);
    psa_set_key_bits(&attr,256);
    psa_set_key_usage_flags(&attr,PSA_KEY_USAGE_ENCRYPT | PSA_KEY_USAGE_DECRYPT);
    psa_set_key_algorithm(&attr,PSA_ALG_CHACHA20_POLY1305);
    memcpy(public_key,sk+32,32);
    esp_fill_random(nonce,sizeof(nonce));
    size_t n=0;
    bool ok=!wrapping && !psa_generate_key(&attr,&wrapping) &&
        !psa_aead_encrypt(wrapping,PSA_ALG_CHACHA20_POLY1305,nonce,12,
                          public_key,32,sk,64,sealed,80,&n) && n==80;
    wipe(sk,64);
    REQUIRE(ok);
}

static int local_credential(void *user,const struct edhoc_call_context *call,
                            struct edhoc_credential_selected *selected)
{
    struct handshake_endpoint endpoint=*(struct handshake_endpoint *)user;
    struct hs_identity identity=*endpoint.own;
    uint8_t sk[64];
    size_t n=0;
    int rc=EDHOC_ERROR_CREDENTIALS_FAILURE;
    if(!psa_aead_decrypt(wrapping,PSA_ALG_CHACHA20_POLY1305,nonce,12,
                         public_key,32,sealed,80,sk,64,&n) && n==64) {
        identity.private_key=sk;
        identity.private_key_length=64;
        endpoint.own=&identity;
        rc=hs_cred_select_local(&endpoint,call,selected);
    }
    wipe(sk,sizeof(sk));
    return rc;
}

static void credentials(session_t *s,uint8_t *peer)
{
    for(int i=0;i<2;i++) {
        const uint8_t prefix[]={0xa1,8,0xa1,1,0xa4,1,1,2,0x44,0,0,0,i?2:s->link->id,0x20,6,0x21,0x58,0x20};
        memcpy(s->ccs[i],prefix,sizeof(prefix));
        memcpy(s->ccs[i]+18,i==s->master?public_key:peer,32);
        s->ids[i]=(struct hs_identity){
            .cose_header=EDHOC_COSE_HEADER_KID,.kid=s->ccs[i]+9,.kid_length=4,
            .credential=s->ccs[i],.credential_length=50,
            .credential_format=EDHOC_CREDENTIAL_FORMAT_CBOR_ENCODED,
            .key_import=HS_KEY_RAW_ED25519,.public_key=s->ccs[i]+18,.public_key_length=32};
    }
    s->ep=(struct handshake_endpoint){.role=s->master?EDHOC_ROLE_RESPONDER:EDHOC_ROLE_INITIATOR,
        .connection_id={.value=s->cid[s->master],.length=8},.expected_cipher_suite=4,
        .own=&s->ids[s->master],.peer=&s->ids[!s->master]};
    static const struct edhoc_platform platform={.zeroize=wipe};
    static const struct edhoc_credentials creds={.select_local=local_credential,
        .authenticate_peer=hs_cred_authenticate_peer};
    const enum edhoc_method method=EDHOC_METHOD_0;
    REQUIRE(!edhoc_context_init(&s->ctx));
    REQUIRE(!edhoc_set_methods(&s->ctx,&method,1));
    REQUIRE(!edhoc_set_cipher_suites(&s->ctx,edhoc_cipher_suite_4_get_suite(),1));
    REQUIRE(!edhoc_set_connection_id(&s->ctx,&s->ep.connection_id));
    REQUIRE(!edhoc_set_user_context(&s->ctx,&s->ep));
    REQUIRE(!edhoc_bind_crypto(&s->ctx,edhoc_cipher_suite_4_get_crypto()));
    REQUIRE(!edhoc_bind_platform(&s->ctx,&platform));
    REQUIRE(!edhoc_bind_credentials(&s->ctx,&creds));
}

static bool derive(session_t *s)
{
    uint8_t manifest[58]={1,0,1,0,5,0};
    put64(manifest+6,D);
    put(manifest+14,BS);put(manifest+18,BU);put(manifest+22,Q);put(manifest+26,Q);
    put(manifest+30,PPM);put(manifest+34,PPM);put64(manifest+38,s->period);
    manifest[54]=3;manifest[55]=232;
    uint8_t context[78]="IOT-AUTH",secret[32];
    context[8]=2;context[9]=1;context[17]=1;context[21]=2;context[25]=s->link->id;context[29]=s->link->window;
    memcpy(context+30,s->cid,16);
    size_t n;
    if(psa_hash_compute(PSA_ALG_SHA_256,manifest,58,context+46,32,&n) || n!=32) return false;
    for(int i=0;i<2;i++) {
        psa_key_attributes_t attr=PSA_KEY_ATTRIBUTES_INIT;
        psa_set_key_type(&attr,PSA_KEY_TYPE_CHACHA20);
        psa_set_key_usage_flags(&attr,i==s->master?PSA_KEY_USAGE_ENCRYPT:PSA_KEY_USAGE_DECRYPT);
        psa_set_key_algorithm(&attr,PSA_ALG_CHACHA20_POLY1305);
        bool error=edhoc_export_raw(&s->ctx,32768+i,context,78,secret,32) ||
            psa_import_key(&attr,secret,32,&s->key[i]);
        wipe(secret,32);
        if(error) return false;
    }
    s->derived=now_us();
    return !edhoc_export_raw(&s->ctx,32770,context,78,s->sid,8);
}

static const int lengths[]={0,45,114,89,17};
static bool handshake(session_t *s)
{
    frame in={0},out={0};
    for(int i=1;i<=4;i++) {
        if ((i%2)!=s->master) {
            size_t n=0;
            int rc=i==1?edhoc_message_1_compose(&s->ctx,out.b+22,228,&n):
                   i==2?edhoc_message_2_compose(&s->ctx,out.b+22,228,&n):
                   i==3?edhoc_message_3_compose(&s->ctx,out.b+22,228,&n):
                        edhoc_message_4_compose(&s->ctx,out.b+22,228,&n);
            if(rc || n!=lengths[i]) {printf("COMPOSE_FAIL,%d,%d,%u\n",i,rc,(unsigned)n);return false;}
            header(s,&out,i,0,n);
            if(i>1) remember(&s->flight,&in,&out);
            send_frame(s,&out);
        } else {
            int64_t end=now_us()+(i==1?10000000:250000);
            int retry=0;
            for(;;) {
                if(i==1 && !s->link->count) {s->start=now_us();end=s->start+10000000;}
                if(now_us()-s->start>14984000) return false;
                if(now_us()>=end) {
                    if(i==1 || retry==3) return false;
                    send_frame(s,&out);s->retries++;end+=250000<<++retry;
                }
                if(!receive(s->link,&in,5) || duplicate(s,&s->flight,&in)) continue;
                if(!framed(s,&in) || in.b[3]!=i || u32(in.b+16) || in.b[21]!=lengths[i] ||
                   in.len!=22+lengths[i]) continue;
                if(i==1) {
                    if(memcmp(in.b+22,(uint8_t[]){0,4,0x58,32},4) || in.b[58]!=0x48 ||
                       memcmp(in.b+8,in.b+59,8) || !memcmp(s->cid[1],in.b+8,8)) continue;
                    memcpy(s->cid[0],in.b+8,8);
                    s->start=now_us();
                } else if(memcmp(in.b+8,s->cid[0],8)) continue;
                break;
            }
            uint8_t *p=in.b+22;
            int rc=i==1?edhoc_message_1_process(&s->ctx,p,45):
                   i==2?edhoc_message_2_process(&s->ctx,p,114):
                   i==3?edhoc_message_3_process(&s->ctx,p,89):edhoc_message_4_process(&s->ctx,p,17);
            if(rc) {printf("PROOF_FAIL,%d,%d\n",i,rc);return false;}
            if(i==2) {
                if(s->ctx.negotiation.peer_connection_id.length!=8) return false;
                memcpy(s->cid[1],s->ctx.negotiation.peer_connection_id.value,8);
                if(!memcmp(s->cid[0],s->cid[1],8)) return false;
            }
        }
    }
    return derive(s);
}

// This bounded bench has one dimensionless stream and symmetric timer envelopes.
static uint64_t ceildiv(uint64_t a,uint64_t b) {return a/b+(a%b!=0);}
static uint64_t upper(uint64_t elapsed)
{
    return ceildiv((elapsed+Q)*R,R-PPM);
}
static int64_t plan(void)
{
    // Divide numerator and denominator by 1000^2 to fit the ESP32's 64-bit arithmetic.
    const uint64_t lo=999,hi=1001,den=lo*hi;
    uint64_t k=BS+BU+ceildiv(30000*hi*hi+2*Q*1000*(hi+lo),den);
    REQUIRE(k<D);
    return (D-k)*den/(hi*hi-lo*lo);
}
static int age(int64_t elapsed,uint64_t d,uint64_t *bound)
{
    if(elapsed<0 || elapsed>86400LL*R || d>86400ULL*R) return 5;
    uint64_t lower=d>Q?d-Q:0;
    if(lower*(R-PPM)>(uint64_t)(elapsed+Q)*(R+PPM)) return 5;
    lower=lower*R/(R+PPM);
    *bound=upper(elapsed)-(lower>BS?lower-BS:0)+BU;
    return *bound>D?1:0;
}
static bool fresh(session_t *s,uint32_t n)
{
    return n && n<=MAX_SEQ && (n>s->high || (s->high-n<64 && !(s->bitmap&(1ULL<<(s->high-n)))));
}
static void commit(session_t *s,uint32_t n)
{
    if(n>s->high) {
        s->bitmap=n-s->high>=64?0:s->bitmap<<(n-s->high);
        s->high=n;
    }
    s->bitmap|=1ULL<<(s->high-n);
    s->authenticated++;
    s->activity=now_us();
}
static void selftest(session_t *s)
{
    uint64_t u;
    REQUIRE(age(0,0,&u)==0 && age(100000,0,&u)==1 && age(0,500,&u)==5);
    REQUIRE(age(0,UINT64_MAX,&u)==5 && age(-1,0,&u)==5);
    commit(s,1);commit(s,65);commit(s,2);
    REQUIRE(!fresh(s,0) && !fresh(s,1) && !fresh(s,2) && fresh(s,3) && !fresh(s,65) && !fresh(s,MAX_SEQ+1));
    s->high=0;s->bitmap=0;s->authenticated=0;s->activity=0;
}

static void seal(session_t *s,frame *out,int type,const uint8_t *p)
{
    REQUIRE(s->tx_seq<MAX_SEQ-1024);
    int n=sizes[type];
    header(s,out,type,++s->tx_seq,n);
    size_t size;
    REQUIRE(!psa_aead_encrypt(s->key[s->master],PSA_ALG_CHACHA20_POLY1305,out->b+8,12,
        out->b,22,p,n,out->b+22,228,&size) && size==n+16);
}
static bool open_record(session_t *s,const frame *in,uint8_t *body)
{
    int type=in->b[3];
    bool expected=s->master?(type==READY || type==CONFIRM || type==REQUEST ||
        type==ACTIVATED || type==SAMPLE):(type==ANCHOR || type==CONFIRMED ||
        type==RECEIPT || type==COMBINED || type==REKEY);
    if(!framed(s,in) || !expected || in->len!=38+sizes[type] || sizes[type]!=in->b[21] ||
        memcmp(in->b+8,s->sid,8)) {s->malformed++;return false;}
    int64_t t=now_us();
    size_t got;
    int rc=psa_aead_decrypt(s->key[!s->master],PSA_ALG_CHACHA20_POLY1305,in->b+8,12,
        in->b,22,in->b+22,in->len-22,body,38,&got);
    s->verify_us+=now_us()-t;
    if(rc || got!=sizes[type]) {s->bad_tag++;return false;}
    if(!fresh(s,u32(in->b+16))) {s->replays++;return false;}
    return true;
}

static void wait_for(session_t *s,enum state next,const frame *out)
{
    s->state=next;s->waiting=*out;s->attempt=0;s->deadline=now_us()+250000;
}
static bool timeout(session_t *s)
{
    if(!s->deadline || now_us()<s->deadline) return true;
    if(s->attempt==3) return false;
    send_frame(s,&s->waiting);s->retries++;
    s->deadline+=250000<<++s->attempt;
    return true;
}
static void active(session_t *s)
{
    REQUIRE(s->mark);
    s->state=ACTIVE;s->deadline=0;
}
static void challenge(session_t *s,const frame *in,uint8_t *p,bool piggyback)
{
    frame out;
    random_id(s->pending,16);
    memcpy(p+(piggyback?5:0),s->pending,16);
    seal(s,&out,piggyback?COMBINED:ANCHOR,p);
    s->challenge_seq=s->tx_seq;
    if(in) remember(piggyback?&s->sample:&s->control,in,&out);
    if(s->mark) s->renewals++;
    s->pending_mark=now_us();
    send_frame(s,&out);
    wait_for(s,PENDING,&out);
}

static unsigned process_sample(session_t *s,const uint8_t *p)
{
    uint64_t id=u64(p+2),d=u64(p+26),bound=0;
    if(p[0] || p[1]!=1) {s->denied++;return 4;}
    if(!s->mark || memcmp(p+10,s->token,16)) {s->uncertain++;return 2;}
    if(id<=s->latest) {s->stale++;return 3;}
    s->latest=id;
    int result=age(now_us()-s->mark,d,&bound);
    if(result) {
        if(result==1) s->late++; else s->uncertain++;
        return result;
    }
    s->admitted++;
    // Serialized immediate historical sink. Nothing is queued for an actuator.
    if(!age(now_us()-s->mark,d,&bound)) {
        s->released++;
#ifdef CONFIG_FREERTOS_GENERATE_RUN_TIME_STATS
        if(s->link->count) {
            sample_time();
            if(s->test_mode==5 && (u32(p+34)>>24)<4) bench.stream[u32(p+34)>>24]++;
        }
#endif
        s->value=u32(p+34);s->last_age=bound;
        if(bound>s->age_max) s->age_max=bound;
    }
    return 0;
}

static bool healthy(session_t *s)
{
    int64_t now=now_us();
    if(now-s->derived>82000LL*R || s->tx_seq>=MAX_SEQ-1030 || s->high>=MAX_SEQ-1030) return false;
    if(!s->link->count && now>=s->next_update) {
        printf("LIVE,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u\n",
            s->link->id,s->epoch,(unsigned)s->state,s->authenticated,s->admitted,s->released,s->value,s->last_age,
            s->bad_tag,s->replays,s->late,s->uncertain,s->renewals,s->submitted,s->answers,s->misses,
            (unsigned)(s->answers?s->rtt_sum/s->answers:0),atomic_load(&s->link->overflow),
            s->malformed,(unsigned)(s->activity?(now-s->activity)/1000:999999),s->failed_tx);
        s->next_update=now+250000;
    }
    return !s->activity || now-s->activity<5000000;
}

static bool master_loop(session_t *s,int count)
{
    s->state=WAIT_READY;
    int64_t finish=0;
    uint8_t body[38],p[38]={0};
    frame in,out;
    unsigned samples=0;
    while(!count || now_us()-s->start<24000000+s->period*count) {
        if(finish && now_us()>=finish) return true;
        if(s->state==WAIT_READY && now_us()-s->start>=14984000) return false;
        if(!timeout(s) || !healthy(s)) return false;
        if(s->state==ACTIVE && s->deferred) {s->deferred=false;challenge(s,NULL,p,false);}
        if(!receive(s->link,&in,2)) continue;
        if(s->state==WAIT_READY && duplicate(s,&s->flight,&in)) continue;
        if(duplicate(s,&s->control,&in) || duplicate(s,&s->sample,&in)) continue;
        if(!open_record(s,&in,body)) continue;
        int type=in.b[3];
        uint32_t seq=u32(in.b+16);
        if(s->state==WAIT_READY) {
            if(type!=READY || seq!=1) continue;
            commit(s,seq);
            challenge(s,&in,p,false);
        } else if(type==CONFIRM && s->state==PENDING && u32(body)==s->challenge_seq &&
                  !memcmp(body+4,s->pending,16)) {
            commit(s,seq);
            s->mark=s->pending_mark;s->anchor_seq=s->challenge_seq;
            memcpy(s->token,s->pending,16);
            s->sample.in.len=0;
            put(p,seq);
            seal(s,&out,CONFIRMED,p);
            s->confirm_seq=s->tx_seq;
            remember(&s->control,&in,&out);
            send_frame(s,&out);
            wait_for(s,BARRIER,&out);
        } else if(type==ACTIVATED && s->state==BARRIER && u32(body)==s->confirm_seq &&
                  !memcmp(body+4,s->token,16)) {
            commit(s,seq);active(s);
            if(!samples) printf("ACTIVE,%lld\n",now_us()-s->start);
        } else if(type==REQUEST && s->mark && body[0]>=1 && body[0]<=3 && u32(body+1)==s->anchor_seq) {
            commit(s,seq);
            if(s->state==ACTIVE) challenge(s,&in,p,false);
            else if(s->state==BARRIER) s->deferred=true;
            else if(s->state==PENDING) {remember(&s->control,&in,&s->waiting);send_frame(s,&s->waiting);}
        } else if(type==SAMPLE && u64(body+2)) {
#ifdef CONFIG_FREERTOS_GENERATE_RUN_TIME_STATS
            if(count) {
                if(!samples) snapshot(0);
                bench.received++;
            }
#endif
            commit(s,seq);
            unsigned result=process_sample(s,body);
            bool closing=s->state==BARRIER && !result;
            if(closing) {active(s);if(!samples) printf("ACTIVE,%lld\n",now_us()-s->start);}
            samples++;
            if(s->test_mode==3 && s->epoch==1 && samples>=20) continue;
            put(p,seq);p[4]=result;
            // Reserve 50 ms to complete renewal before predicted expiry.
            if(s->state==ACTIVE && !closing && (!count || samples<(unsigned)count) &&
               (result==2 || result==5 || upper(now_us()-s->mark+s->period+50000)>s->horizon)) {
                challenge(s,&in,p,true);
            } else {
                seal(s,&out,RECEIPT,p);remember(&s->sample,&in,&out);send_frame(s,&out);
            }
            if(samples==(unsigned)count) {
#ifdef CONFIG_FREERTOS_GENERATE_RUN_TIME_STATS
                snapshot(1);
#endif
                finish=now_us()+500000;
            }
        }
    }
    return false;
}

// Receipts are paired by the authenticated request sequence. Retire in send
// order so a reordered reply cannot reset the consecutive-loss counter early.
typedef struct {uint32_t ref; int64_t sent,expires; bool answered;} ticket;

static bool sensor_loop(session_t *s,int count)
{
    frame in,out,first={0};
    uint8_t body[38],p[38]={0};
    seal(s,&out,READY,p);
    send_frame(s,&out);wait_for(s,WAIT_ANCHOR,&out);
    ticket tickets[4]={0};
    unsigned used=0,lost=0,slots=0;
    int64_t due=0,listen=0;
    while(!count || now_us()-s->start<24000000+s->period*count) {
        int64_t t=now_us();
        if(!timeout(s) || !healthy(s)) return false;
        while(used && (tickets[0].answered || t>=tickets[0].expires)) {
            if(tickets[0].answered) lost=0;
            else {
                s->misses++;
                if(++lost==3) return false;
            }
            --used;
            memmove(tickets,tickets+1,used*sizeof(ticket));
        }
        if(s->state==ACTIVE) {
            if(count && slots==(unsigned)count && !used && t>=listen) return true;
            if((!count || slots<(unsigned)count) && t>=due) {
                if(t>=due+s->period || used>=s->link->window) {
                    slots++;due+=s->period;s->misses++;continue;
                }
                if(upper(t-s->mark)>s->horizon) {
                    p[0]=2;put(p+1,s->anchor_seq);seal(s,&out,REQUEST,p);
                    send_frame(s,&out);wait_for(s,WAIT_ANCHOR,&out);
                    continue;
                }
                slots++;due+=s->period;
                p[0]=0;p[1]=1;put64(p+2,slots);memcpy(p+10,s->token,16);
                int64_t sent=now_us();
                put64(p+26,sent-s->mark);put(p+34,slots);
#ifdef CONFIG_FREERTOS_GENERATE_RUN_TIME_STATS
                if(count) {
                    if(!s->submitted) snapshot(0);
                    sample_time();
                    if(s->test_mode==5) put(p+34,((slots-1)%4u<<24)|slots);
                    if(s->test_mode>=6) {
                        const int ppm[]={-1000,1000,-50000,50000};
                        put64(p+26,(sent-s->mark)*(R+ppm[s->test_mode-6])/R);
                    }
                }
#endif
                seal(s,&out,SAMPLE,p);
                int64_t expires=due+(s->link->window-1)*s->period;
                if(expires>sent+250000) expires=sent+250000;
                tickets[used++]=(ticket){s->tx_seq,sent,expires,false};
                if(s->test_mode==1 && slots==1) {
                    first=out;
                    frame bad=out;bad.b[75]^=1;send_frame(s,&bad);
                }
                send_frame(s,&out);s->submitted++;
#ifdef CONFIG_FREERTOS_GENERATE_RUN_TIME_STATS
                if(count && slots==(unsigned)count) snapshot(1);
#endif
                if(s->test_mode==1 && slots==3) send_frame(s,&first);
            }
        }
        if(!receive(s->link,&in,1)) continue;
        if(duplicate(s,&s->activation,&in) || duplicate(s,&s->control,&in)) continue;
        int type=in.b[3];
        if(!open_record(s,&in,body)) continue;
        uint32_t seq=u32(in.b+16);
        if(type==REKEY) return false;
        if(type==CONFIRMED && s->state==WAIT_CONFIRM && u32(body)==s->confirm_seq) {
            commit(s,seq);
            s->mark=s->pending_mark;s->anchor_seq=s->challenge_seq;
            memcpy(s->token,s->pending,16);
            put(p,seq);memcpy(p+4,s->token,16);
            seal(s,&out,ACTIVATED,p);remember(&s->activation,&in,&out);
            if(!send_frame(s,&out)) return false;
            listen=now_us()+3800000;
            active(s);
            if(!due) {
                printf("ACTIVE,%lld\n",now_us()-s->start);
                due=now_us()+10000;
            } else s->renewals++;
            continue;
        }
        bool combined=type==COMBINED;
        bool receipt=type==RECEIPT || combined;
        if(receipt && (!u32(body) || body[4]>5)) continue;
        ticket *match=NULL;
        if(receipt) for(unsigned i=0;i<used;i++) {
            if(!tickets[i].answered && tickets[i].ref==u32(body) &&
               now_us()<tickets[i].expires) match=&tickets[i];
        }
        if(type==ANCHOR || combined) {
            if((s->state!=ACTIVE && s->state!=WAIT_ANCHOR) || seq<=s->anchor_seq ||
               (!s->anchor_seq && (combined || seq!=1))) continue;
            uint8_t *new_token=body+(combined?5:0);
            if(!memcmp(new_token,(uint8_t[16]){0},16) || !memcmp(s->token,new_token,16)) continue;
            s->pending_mark=now_us();
            memcpy(s->pending,new_token,16);
            s->challenge_seq=seq;
        } else if(!match) continue;
        commit(s,seq);
        if(match) {
            int64_t delta=now_us()-match->sent;
            if(count) s->rtt[s->answers]=delta;
            s->answers++;s->rtt_sum+=delta;
            match->answered=true;
            if(!body[4]) {s->admitted++;listen=0;}
            if(body[4]==4) return false;
        }
        if(type==ANCHOR || combined) {
            put(p,seq);memcpy(p+4,s->pending,16);
            seal(s,&out,CONFIRM,p);s->confirm_seq=s->tx_seq;
            remember(&s->control,&in,&out);
            if(!(s->test_mode==2 && !s->anchor_seq)) send_frame(s,&out);
            wait_for(s,WAIT_CONFIRM,&out);
        } else if(s->state==ACTIVE && (body[4]==2 || body[4]==5)) {
            p[0]=1;put(p+1,s->anchor_seq);seal(s,&out,REQUEST,p);
            send_frame(s,&out);wait_for(s,WAIT_ANCHOR,&out);
        }
    }
    return false;
}
static int cmp(const void *a,const void *b)
{
    int64_t x=*(const int64_t *)a,y=*(const int64_t *)b;
    return (x>y)-(x<y);
}
static bool attempt_session(session_t *s)
{
    selftest(s);
    s->master=s->link->master;s->test_mode=s->link->test;s->period=R/s->link->hz;s->horizon=plan();
    int count=s->link->count;
#ifdef CONFIG_FREERTOS_GENERATE_RUN_TIME_STATS
    if(count && s->test_mode==4) s->horizon=400000;
#endif
    random_id(s->cid[s->master],8);
    s->start=now_us();
    credentials(s,s->link->pin);
    bool ok=handshake(s);
    edhoc_context_deinit(&s->ctx);
    wipe(&s->ctx,sizeof(s->ctx));
    if(ok) {
        printf("SESSION,%lld,%lld\n",s->derived-s->start,s->horizon);
        ok=s->master?master_loop(s,count):sensor_loop(s,count);
    } else puts("HANDSHAKE_FAILED");
    for(int i=0;i<2;i++) if(s->key[i]) REQUIRE(!psa_destroy_key(s->key[i]));
    wipe(s->token,16);wipe(s->pending,16);
    if(!count) return ok;
#ifdef CONFIG_FREERTOS_GENERATE_RUN_TIME_STATS
    if(bench.first) {
        printf("BENCH,%lld,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u\n",
               bench.last-bench.first,bench.received,bench.sent,bench.bytes,
               (unsigned)esp_get_free_heap_size(),(unsigned)uxTaskGetStackHighWaterMark(NULL),
               bench.stamp[1]?(unsigned)(bench.stamp[1]-bench.stamp[0]):0,
               (unsigned)(bench.idle[1][0]-bench.idle[0][0]),(unsigned)(bench.idle[1][1]-bench.idle[0][1]),
               bench.stream[0],bench.stream[1],bench.stream[2],bench.stream[3]);
    }
#endif
    qsort(s->rtt,s->answers,sizeof(s->rtt[0]),cmp);
    printf("STATS,%d,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%llu,%llu,%llu,%lld\n",
        ok,s->authenticated,s->admitted,s->released,s->late,s->uncertain,s->denied,s->stale,s->bad_tag,s->replays,
        s->malformed,s->renewals,s->retries,s->misses,s->submitted,s->answers,s->failed_tx,s->verify_us,s->age_max,
        s->answers?s->rtt_sum/s->answers:0,s->answers?s->rtt[(s->answers*95+99)/100-1]:0);
    return ok;
}

void profile(link_t *link)
{
    session_t *s=calloc(1,sizeof(*s));
    REQUIRE(s);
    unsigned epoch=0,failures=0;
    for(;;) {
        s->link=link;
        s->epoch=++epoch;
        if(!link->count) printf("JOIN,%u,%u\n",link->id,epoch);
        attempt_session(s);
        bool served=s->master?s->released>0:s->answers>0;
        wipe(s,sizeof(*s));
        if(link->count) break;
        xQueueReset(link->inbox);
        // Same pinned identities. No sequence, anchor or session key survives.
        unsigned wait=0;
        if(!link->master) {
            failures=served?0:failures+1;
            wait=16020+esp_random()%1001;
            if(failures>=2) {wait=30040;failures=0;}
        } else wait=510;
        printf("RECOVER,%u,%u,%u\n",link->id,epoch,wait);
        vTaskDelay(pdMS_TO_TICKS(wait));
    }
    free(s);
    REQUIRE(!psa_destroy_key(wrapping));
    wipe(sealed,sizeof(sealed));
}
