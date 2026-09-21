#include <stdio.h>
#include <stdlib.h>
#include <dlfcn.h>
#include <stdint.h>

// HIP API Function Pointers (Dynamic Dispatch)
typedef int (*hipInit_t)(unsigned int);
typedef int (*hipGetDeviceCount_t)(int *);
typedef int (*hipGetDeviceProperties_t)(void *, int);
typedef int (*hipMalloc_t)(void **, size_t);
typedef int (*hipFree_t)(void *);

// Stripped down hipDeviceProp_t structure for MI300X
typedef struct {
    char name[256];
    size_t totalGlobalMem;
    int sharedMemPerBlock;
    int regsPerBlock;
    int warpSize;
    int maxThreadsPerBlock;
    int maxThreadsDim[3];
    int maxGridSize[3];
    int clockRate;
    int computeMode;
} SimpleHipDeviceProp_t;

int main() {
    printf("==========================================\n");
    printf(" AMD MI300X NATIVE C ACTUATOR (DYNAMIC)   \n");
    printf("==========================================\n\n");

    // 1. Load AMD ROCm Runtime
    void *hip_lib = dlopen("libamdhip64.so", RTLD_LAZY);
    if (!hip_lib) {
        printf("🔥 ERROR: Could not map AMD HIP runtime: %s\n", dlerror());
        return 1;
    }
    printf("🟢 [ROCm] libamdhip64.so successfully mapped to virtual address space.\n");

    // 2. Resolve AMD Execution Symbols
    hipInit_t hipInit = (hipInit_t)dlsym(hip_lib, "hipInit");
    hipGetDeviceCount_t hipGetDeviceCount = (hipGetDeviceCount_t)dlsym(hip_lib, "hipGetDeviceCount");
    hipGetDeviceProperties_t hipGetDeviceProperties = (hipGetDeviceProperties_t)dlsym(hip_lib, "hipGetDeviceProperties");
    hipMalloc_t hipMalloc = (hipMalloc_t)dlsym(hip_lib, "hipMalloc");
    hipFree_t hipFree = (hipFree_t)dlsym(hip_lib, "hipFree");

    if (!hipInit || !hipGetDeviceCount || !hipMalloc) {
        printf("🔥 ERROR: Missing required HIP symbols.\n");
        return 1;
    }

    // 3. Initialize the AMD AI Hardware
    if (hipInit(0) != 0) {
        printf("🔥 ERROR: hipInit failed to awaken the GPU.\n");
        return 1;
    }
    printf("⚡ [ROCm] AMD Instinct GPU Initialized Successfully.\n");

    int device_count = 0;
    hipGetDeviceCount(&device_count);
    printf("🔍 [ROCm] Discovered %d compute-enabled AMD block(s).\n", device_count);

    if (device_count > 0) {
        SimpleHipDeviceProp_t props;
        hipGetDeviceProperties(&props, 0);
        printf("\n   [TARGET ACQUIRED] Device 0:\n");
        printf("   - Name: %s\n", props.name);
        printf("   - VRAM: %lu GB\n", props.totalGlobalMem / (1024*1024*1024));
        printf("   - Warp Size: %d\n", props.warpSize);
        printf("   - Max Block Threads: %d\n", props.maxThreadsPerBlock);

        // 4. Execute a raw VRAM Allocation (The payload bridge)
        void *d_memory = NULL;
        size_t allocation_size = 100 * 1024 * 1024; // 100 MB Tensor block
        printf("\n📈 [VRAM] Requesting 100MB of direct GPU memory via hipMalloc...\n");
        
        int alloc_status = hipMalloc(&d_memory, allocation_size);
        if (alloc_status == 0 && d_memory != NULL) {
            printf("✅ [VRAM] Memory mapped successfully at device pointer: %p\n", d_memory);
            
            printf("🧹 [VRAM] Cleaning up. Freeing block...\n");
            hipFree(d_memory);
            printf("✅ [VRAM] GPU block released to ROCm pool.\n");
        } else {
            printf("🔥 ERROR: hipMalloc failed (Code: %d)\n", alloc_status);
        }
    }

    dlclose(hip_lib);
    printf("\n🏁 Actuator Sequence Complete.\n");
    return 0;
}
