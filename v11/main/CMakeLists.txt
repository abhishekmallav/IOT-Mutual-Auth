set(lib "$ENV{LIBEDHOC_PATH}")
set(CONFIG_LIBEDHOC_CIPHER_SUITE_4_ENABLE 1)
include("${lib}/cmake/sources.cmake")
include("${lib}/cmake/externals_sources.cmake")
set(driver "${lib}/tests/host/integration/driver")
idf_component_register(
    SRCS radio.c profile.c "${driver}/handshake_credentials.c"
        ${LIBEDHOC_CORE_SOURCES} ${LIBEDHOC_BACKEND_CBOR_SOURCES}
        ${LIBEDHOC_CIPHER_SUITE_SOURCES} ${LIBEDHOC_ZCBOR_SOURCES}
        ${LIBEDHOC_COMPACT25519_SOURCES}
    PRIV_INCLUDE_DIRS "${driver}" "${driver}/../test_vectors"
        ${LIBEDHOC_PUBLIC_INCLUDE_DIR} ${LIBEDHOC_INTERNAL_INCLUDE_DIR}
        ${LIBEDHOC_CIPHER_SUITE_INCLUDE_DIRS} ${LIBEDHOC_BACKEND_CBOR_INCLUDE_DIR}
        ${LIBEDHOC_BACKEND_MEM_INCLUDE_DIR} ${LIBEDHOC_BACKEND_LOG_INCLUDE_DIR}
        ${LIBEDHOC_ZCBOR_INCLUDE_DIR} ${LIBEDHOC_COMPACT25519_INCLUDE_DIRS}
    PRIV_REQUIRES mbedtls esp_wifi esp_event esp_netif nvs_flash esp_timer esp_hw_support)
set(CONFIG_LIBEDHOC_ENABLE 1)
set(CONFIG_LIBEDHOC_KEY_ID_LEN 4)
set(CONFIG_LIBEDHOC_MAX_NR_OF_CIPHER_SUITES 1)
set(CONFIG_LIBEDHOC_MAX_NR_OF_METHODS 1)
set(CONFIG_LIBEDHOC_MAX_LEN_OF_CONN_ID 8)
set(CONFIG_LIBEDHOC_MAX_LEN_OF_KEM_ENCAPSULATION_KEY 32)
set(CONFIG_LIBEDHOC_MAX_LEN_OF_KEM_CIPHERTEXT 32)
set(CONFIG_LIBEDHOC_MAX_LEN_OF_MAC 32)
set(CONFIG_LIBEDHOC_MAX_NR_OF_EAD_TOKENS 3)
set(CONFIG_LIBEDHOC_MAX_LEN_OF_CRED_KEY_ID 32)
set(CONFIG_LIBEDHOC_MAX_NR_OF_CERTS_IN_X509_CHAIN 2)
set(CONFIG_LIBEDHOC_LOG_LEVEL 0)
set(CONFIG_LIBEDHOC_MEM_BACKEND 0)
foreach(suite 0 2 24 PQC_1)
    set(CONFIG_LIBEDHOC_CIPHER_SUITE_${suite}_ENABLE 0)
endforeach()
configure_file("${lib}/cmake/edhoc_config.h.in" edhoc_config.h @ONLY)
target_include_directories(${COMPONENT_LIB} PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")
target_compile_definitions(${COMPONENT_LIB} PRIVATE ZCBOR_CANONICAL)
option(V11_REJECT_SENSOR "Lab sensor with deliberately mismatched enrollment key" OFF)
if(V11_REJECT_SENSOR)
    get_filename_component(output_name "${CMAKE_BINARY_DIR}" NAME)
    if(NOT output_name STREQUAL "build-reject")
        message(FATAL_ERROR "Use -B build-reject for the rejection fixture")
    endif()
    target_compile_definitions(${COMPONENT_LIB} PRIVATE V11_REJECT_SENSOR=1)
endif()
option(V11_OPTIMIZE "Optimize protocol, libedhoc and bundled portable crypto" ON)
if(V11_OPTIMIZE)
    target_compile_options(${COMPONENT_LIB} PRIVATE -O2)
    # zcbor's half-float converter aliases integer and floating point storage.
    set_source_files_properties("${lib}/externals/zcbor/src/zcbor_common.c"
        PROPERTIES COMPILE_OPTIONS "-fno-strict-aliasing")
endif()
