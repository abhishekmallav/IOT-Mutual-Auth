#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <psa/crypto.h>
#include "handshake_driver.h"
#include "edhoc_cipher_suite_4.h"
#include "cipher_suite_0/test_vector.h"

#define CHECK(expr) do { int rc = (expr); if (rc != 0) { \
    printf("FAIL line %d: %s = %d\n", __LINE__, #expr, rc); abort(); \
} } while (0)

_Static_assert(CONFIG_LIBEDHOC_MAX_LEN_OF_CONN_ID >= 8, "CID too short");
_Static_assert(sizeof(psa_key_id_t) == CONFIG_LIBEDHOC_KEY_ID_LEN, "key handle size");

static void wipe(void *p, size_t n)
{
    volatile unsigned char *b = p;
    while (n--) *b++ = 0;
}

static void setup(struct edhoc_context *ctx, struct handshake_endpoint *ep)
{
    static const struct edhoc_platform platform = {.zeroize = wipe};
    static const struct edhoc_credentials creds = {
        .select_local = hs_cred_select_local,
        .authenticate_peer = hs_cred_authenticate_peer,
    };
    const enum edhoc_method method = EDHOC_METHOD_0;
    CHECK(edhoc_context_init(ctx));
    CHECK(edhoc_set_methods(ctx, &method, 1));
    CHECK(edhoc_set_cipher_suites(ctx, edhoc_cipher_suite_4_get_suite(), 1));
    CHECK(edhoc_set_connection_id(ctx, &ep->connection_id));
    CHECK(edhoc_set_user_context(ctx, ep));
    CHECK(edhoc_bind_crypto(ctx, edhoc_cipher_suite_4_get_crypto()));
    CHECK(edhoc_bind_platform(ctx, &platform));
    CHECK(edhoc_bind_credentials(ctx, &creds));
}

static void record_test(const uint8_t *key, const uint8_t *sid)
{
    psa_key_attributes_t attr = PSA_KEY_ATTRIBUTES_INIT;
    psa_set_key_type(&attr, PSA_KEY_TYPE_CHACHA20);
    psa_set_key_usage_flags(&attr, PSA_KEY_USAGE_ENCRYPT | PSA_KEY_USAGE_DECRYPT);
    psa_set_key_algorithm(&attr, PSA_ALG_CHACHA20_POLY1305);
    psa_key_id_t id;
    CHECK(psa_import_key(&attr, key, 32, &id));
    uint8_t nonce[12] = {0}, hdr[22] = {0x49,0x41,2,0x20,0,0,0,1};
    uint8_t payload[38] = {1}, out[54], decoded[38];
    memcpy(nonce, sid, 8);
    nonce[11] = 4;
    memcpy(hdr+8, nonce, 12);
    hdr[21] = sizeof(payload);
    size_t len, got;
    CHECK(psa_aead_encrypt(id, PSA_ALG_CHACHA20_POLY1305, nonce, 12, hdr, 22,
                           payload, 38, out, sizeof(out), &len));
    CHECK(len != sizeof(out));
    CHECK(psa_aead_decrypt(id, PSA_ALG_CHACHA20_POLY1305, nonce, 12, hdr, 22,
                           out, len, decoded, sizeof(decoded), &got));
    CHECK(got != sizeof(payload) || memcmp(decoded, payload, got));
    out[len-1] ^= 1;
    CHECK(psa_aead_decrypt(id, PSA_ALG_CHACHA20_POLY1305, nonce, 12, hdr, 22,
                          out, len, decoded, sizeof(decoded), &got) != PSA_ERROR_INVALID_SIGNATURE);
    CHECK(psa_destroy_key(id));
    puts("PASS 76-byte AEAD layout and invalid-tag rejection");
}

void app_main(void)
{
    CHECK(psa_crypto_init());
    puts("Starting LAB-only suite 4 self-test");
    static struct edhoc_context ctx[2];
    struct hs_identity ids[2] = {0};
    struct handshake_endpoint ep[2] = {0};
    uint8_t cid[2][8] = {{1},{2}};
    uint8_t ccs[2][50];
    for (int i = 0; i < 2; ++i) {
        const uint8_t prefix[] = {0xa1,8,0xa1,1,0xa4,1,1,2,0x44,0,0,0,i+1,0x20,6,0x21,0x58,0x20};
        const uint8_t *pk = i ? PK_R : PK_I;
        memcpy(ccs[i], prefix, sizeof(prefix));
        memcpy(ccs[i]+sizeof(prefix), pk, 32);
        ids[i] = (struct hs_identity){
            .cose_header = EDHOC_COSE_HEADER_KID, .kid = ccs[i]+9, .kid_length = 4,
            .credential = ccs[i], .credential_length = sizeof(ccs[i]),
            .credential_format = EDHOC_CREDENTIAL_FORMAT_CBOR_ENCODED,
            .private_key = i ? SK_R : SK_I, .private_key_length = sizeof(SK_I),
            .key_import = HS_KEY_RAW_ED25519, .public_key = pk, .public_key_length = 32,
        };
        ep[i] = (struct handshake_endpoint){
            .role = i ? EDHOC_ROLE_RESPONDER : EDHOC_ROLE_INITIATOR,
            .connection_id = {.value=cid[i], .length=8}, .expected_cipher_suite=4,
            .own=&ids[i], .peer=&ids[1-i],
        };
        setup(&ctx[i], &ep[i]);
    }
    uint8_t msg[228];
    size_t len;
#define FLIGHT(n,src,dst) do { \
    CHECK(edhoc_message_##n##_compose(&ctx[src],msg,sizeof(msg),&len)); \
    printf("EDHOC message %d: %u bytes\n", n, (unsigned)len); \
    CHECK(edhoc_message_##n##_process(&ctx[dst],msg,len)); \
} while (0)
    FLIGHT(1,0,1);
    CHECK(len != 45);
    FLIGHT(2,1,0);
    FLIGHT(3,0,1);
    FLIGHT(4,1,0);
    uint8_t context[78] = "IOT-AUTH";
    context[8]=2; context[9]=1; context[17]=1; context[21]=2; context[25]=1; context[29]=1;
    memcpy(context+30,cid,16);
    const uint8_t fixture[58] = {
        [0]=1, [2]=1, [4]=5, [11]=1, [12]=0x86, [13]=0xa0,
        [33]=50, [37]=50, [43]=0x0f, [44]=0x42, [45]=0x40,
        [54]=3, [55]=0xe8,
    };
    CHECK(psa_hash_compute(PSA_ALG_SHA_256,fixture,sizeof(fixture),context+46,32,&len));
    uint8_t exports[3][32], other[32];
    for (int i=0; i<3; ++i) {
        const size_t size = i==2 ? 8 : 32;
        CHECK(edhoc_export_raw(&ctx[0],32768+i,context,78,exports[i],size));
        CHECK(edhoc_export_raw(&ctx[1],32768+i,context,78,other,size));
        CHECK(memcmp(exports[i],other,size));
    }
    CHECK(!memcmp(exports[0],exports[1],32));
    context[8]=1;
    CHECK(edhoc_export_raw(&ctx[1],32768,context,78,other,32));
    CHECK(!memcmp(exports[0],other,32));
    puts("PASS exporters 32768/32769/32770 and context separation");
    record_test(exports[0],exports[2]);
    CHECK(edhoc_context_deinit(&ctx[0]));
    CHECK(edhoc_context_deinit(&ctx[1]));
    wipe(exports,sizeof(exports));
    wipe(other,sizeof(other));
    for (int verifier=0; verifier<2; ++verifier) {
        struct hs_identity wrong = ids[1-verifier];
        uint8_t wrong_ccs[50];
        memcpy(wrong_ccs, wrong.credential, sizeof(wrong_ccs));
        wrong.public_key = ids[verifier].public_key;
        memcpy(wrong_ccs+18, wrong.public_key, 32);
        wrong.credential = wrong_ccs;
        ep[verifier].peer = &wrong;
        setup(&ctx[0], &ep[0]);
        setup(&ctx[1], &ep[1]);
        FLIGHT(1,0,1);
        if (verifier == 0) {
            CHECK(edhoc_message_2_compose(&ctx[1], msg, sizeof(msg), &len));
            CHECK(edhoc_message_2_process(&ctx[0], msg, len) != EDHOC_ERROR_INVALID_SIGN_OR_MAC_2);
            puts("PASS wrong master pin rejected");
        } else {
            FLIGHT(2,1,0);
            CHECK(edhoc_message_3_compose(&ctx[0], msg, sizeof(msg), &len));
            CHECK(edhoc_message_3_process(&ctx[1], msg, len) != EDHOC_ERROR_INVALID_SIGN_OR_MAC_3);
            puts("PASS wrong sensor pin rejected");
        }
        CHECK(edhoc_context_deinit(&ctx[0]));
        CHECK(edhoc_context_deinit(&ctx[1]));
        ep[verifier].peer = &ids[1-verifier];
    }
    puts("SUITE4_PROBE_PASS");
}
