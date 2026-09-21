#ifndef JIT_CONTEXT_H
#define JIT_CONTEXT_H

#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

// Sovereign VLIW In-Memory State Profile (Phase 4 / State 11)
typedef struct {
    uint8_t   cpu_id;
    uint32_t  vliw_cycle;
    void*     input_ptr;           // Pointer to raw data (e.g. model weights)
    size_t    input_len;           // Length of raw data
    double    tensor_metrics[8];   
    int8_t    phase_stagger[8];    
    char      blake_signature[129]; 
} HolyC_StateCtx;

// Compiles and directly executes the HolyC VLIW payload at Ring-0 equivalent speed
int execute_holyc_jit(const uint8_t* byte_payload, size_t length, const char* caller_signature, HolyC_StateCtx* out_ctx);

#ifdef __cplusplus
}
#endif

#endif // JIT_CONTEXT_H
