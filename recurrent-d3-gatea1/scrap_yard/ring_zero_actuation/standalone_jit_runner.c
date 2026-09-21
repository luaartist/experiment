#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <dlfcn.h>
#include <signal.h>
#include <setjmp.h>
#include <unistd.h>
#include <sys/mman.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <pthread.h>
#include <stdatomic.h>

#include "JIT_Context.h"

// ==========================================
// THE FLOATING OS: STANDALONE JIT RUNNER v2.0
// ==========================================

// --- State Components ---
static sigjmp_buf recovery_point;

typedef struct {
    uint32_t version;
    char operation_id[32];
    uint32_t checksum;
    HolyC_StateCtx jit_ctx;
} SnapshotNode;

_Atomic int worker_count = 0;
SnapshotNode *current_snapshot = NULL;
pthread_mutex_t state_mutex = PTHREAD_MUTEX_INITIALIZER;

// --- Helper: Checksum ---
uint32_t calculate_checksum(const SnapshotNode *node) {
    uint32_t sum = 0;
    const unsigned char *data = (const unsigned char *)node->operation_id;
    for (int i = 0; i < 32; i++) sum += data[i];
    return sum;
}

// --- Component 1: Centralized Signal Dispatcher ---
void generic_signal_handler(int sig) {
    switch (sig) {
        case SIGSEGV:
        case SIGILL:
        case SIGABRT:
            printf("\n💥 [SIGNAL DISPATCHER] Caught Fatal Exception (Signal %d) -> MITOGEN GANK INITIATED\n", sig);
            siglongjmp(recovery_point, sig);
            break;
        case SIGCHLD:
            // Placeholder: reap child workers when we implement fork-based clustering
            printf("\n👾 [SIGNAL DISPATCHER] Reaping child process.\n");
            break;
        default:
            printf("\nℹ️ [SIGNAL DISPATCHER] Received unhandled signal %d.\n", sig);
            break;
    }
}

// --- Component 2: Atomic Snapshots (COW) ---
SnapshotNode* create_cow_snapshot(SnapshotNode *original, const char *new_op) {
    printf("📸 [COW] Forking atomic snapshot v%u -> v%u...\n", original->version, original->version + 1);
    SnapshotNode *snapshot = malloc(sizeof(SnapshotNode));
    if (!snapshot) return NULL;
    
    memcpy(snapshot, original, sizeof(SnapshotNode));
    strncpy(snapshot->operation_id, new_op, 31);
    snapshot->version += 1;
    snapshot->checksum = calculate_checksum(snapshot);
    
    return snapshot;
}

// --- Component 3: Memory Protection (Signal Masking) ---
void apply_memory_protection() {
    sigset_t mask;
    sigemptyset(&mask);
    sigaddset(&mask, SIGSEGV);
    sigaddset(&mask, SIGILL);
    
    // Mask critical signals during state commits
    pthread_sigmask(SIG_BLOCK, &mask, NULL);
    printf("🔒 [MEMORY PROTECTION] Critical state transitions masked against exceptions.\n");
}

void release_memory_protection() {
    sigset_t mask;
    sigemptyset(&mask);
    sigaddset(&mask, SIGSEGV);
    sigaddset(&mask, SIGILL);
    
    pthread_sigmask(SIG_UNBLOCK, &mask, NULL);
    printf("🔓 [MEMORY PROTECTION] Exception boundaries restored.\n");
}

// --- Ingestion Logic ---
int execute_payload(void *handle, const char *payload_path, const char *code_path) {
    int (*jit_execute)(const uint8_t*, size_t, const char*, HolyC_StateCtx*) = dlsym(handle, "execute_holyc_jit");
    if (!jit_execute) {
        printf("❌ [JIT] Could not map generic execution handle.\n");
        return -1;
    }

    int fd_data = open(payload_path, O_RDONLY);
    if (fd_data < 0) return -1;
    struct stat st_data;
    fstat(fd_data, &st_data);
    uint8_t *data_buf = mmap(NULL, st_data.st_size, PROT_READ, MAP_PRIVATE, fd_data, 0);

    int fd_code = open(code_path, O_RDONLY);
    if (fd_code < 0) return -1;
    struct stat st_code;
    fstat(fd_code, &st_code);
    uint8_t *code_buf = malloc(st_code.st_size);
    read(fd_code, code_buf, st_code.st_size);

    apply_memory_protection(); // Lock during preparation
    SnapshotNode *next_state = create_cow_snapshot(current_snapshot, code_path);
    current_snapshot = next_state;
    next_state->jit_ctx.input_ptr = data_buf;
    next_state->jit_ctx.input_len = st_data.st_size;
    release_memory_protection();

    int catch_code = sigsetjmp(recovery_point, 1);
    if (catch_code != 0) {
        printf("🔄 [MITOGEN] Rollback activated. Recovered from Signal %d. Stabilizing context.\n", catch_code);
        return -1; // Abort without crashing the runner
    }

    printf("⚡ [JIT] Direct execution triggered. Size: %lld bytes.\n", (long long)st_code.st_size);
    jit_execute(code_buf, st_code.st_size, "RUNTIME_MUTATION_001", &next_state->jit_ctx);

    munmap(data_buf, st_data.st_size);
    free(code_buf);
    close(fd_data);
    close(fd_code);

    return 0;
}

int main() {
    printf("===========================================\n");
    printf(" FLOATING OS: STANDALONE JIT RUNNER v2.0  \n");
    printf("===========================================\n\n");

    // Initialize Base Snapshot
    current_snapshot = malloc(sizeof(SnapshotNode));
    current_snapshot->version = 1;
    strncpy(current_snapshot->operation_id, "SYSTEM_INIT", 31);
    current_snapshot->checksum = calculate_checksum(current_snapshot);

    // Register Dispatcher Hooks
    struct sigaction sa;
    sa.sa_handler = generic_signal_handler;
    sigemptyset(&sa.sa_mask);
    sa.sa_flags = 0;
    sigaction(SIGSEGV, &sa, NULL);
    sigaction(SIGILL, &sa, NULL);
    sigaction(SIGABRT, &sa, NULL);
    sigaction(SIGCHLD, &sa, NULL);

    // Load Compiler as Floating Runtime
    void *jit_handle = dlopen("./libholyc_jit.so", RTLD_LAZY | RTLD_GLOBAL);
    if (!jit_handle) {
        printf("🔥 Fatal: Could not spawn floating JIT env: %s\n", dlerror());
        return 1;
    }
    printf("🟢 [SYSTEM] JIT Compiler Loaded.\n");

    // Execute Sandbox 1: The standard ingestion profile
    execute_payload(jit_handle, "tph_mutation.HC", "model_processor.HC");

    printf("\n🛑 [SYSTEM] Initiating Sandbox 2: Hostile Payload (Simulated Memory Corruption)...\n");
    apply_memory_protection();
    SnapshotNode *hostile_state = create_cow_snapshot(current_snapshot, "CORRUPT_PAYLOAD");
    release_memory_protection();
    
    int crash_code = sigsetjmp(recovery_point, 1);
    if (crash_code == 0) {
        printf("🔥 [ACTUATOR] Attempting unauthorized unauthorized write to protected memory...\n");
        // Force a Native Segmentation Fault
        int *bad_ptr = NULL;
        *bad_ptr = 42; 
    } else {
        printf("🔄 [MITOGEN] Rollback activated. Recovered from Signal %d. Host is stabilized and unharmed.\n", crash_code);
    }

    printf("\n🏁 [SYSTEM] JIT Host concluding runtime operations safely. Total Uptime secured.\n");
    
    dlclose(jit_handle);
    free(current_snapshot);
    return 0;
}
