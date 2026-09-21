#define _GNU_SOURCE
#include <stdio.h>
#include <dlfcn.h>
#include <stdint.h>
#include <string.h>

static void* libcuda_handle = NULL;

__attribute__((constructor))
void my_proxy_init() {
    printf("[\033[31mPROXY\033[0m] Fake CUDA Library Loaded successfully!\n");
}

void init_proxy() {
    if (!libcuda_handle) {
        libcuda_handle = dlopen("/usr/local/lib/libcuda.so", RTLD_LAZY | RTLD_GLOBAL);
    }
}

int dummy_cuda_success() {
    return 0; // CUDA_SUCCESS
}

// 1. Hook cuGetProcAddress to intercept missing Graph/Async functions requested by Wolfram/MXNet
int cuGetProcAddress(const char *symbol, void **pfn, int cudaVersion, uint64_t flags) {
    init_proxy();
    int (*real_cuGetProcAddress)(const char*, void**, int, uint64_t) = dlsym(libcuda_handle, "cuGetProcAddress");
    
    int res = -1;
    if (real_cuGetProcAddress) {
        res = real_cuGetProcAddress(symbol, pfn, cudaVersion, flags);
    }
    
    if (res != 0 || *pfn == NULL || strstr(symbol, "Graph") || strstr(symbol, "Async") || strstr(symbol, "Capture")) {
        // printf("[PROXY] Injecting JUMP stub for: %s\n", symbol);
        *pfn = (void*)dummy_cuda_success;
        return 0;
    }
    return res;
}

// 2. Trick Wolfram into seeing CUDA 11.2 
int cuDriverGetVersion(int *driverVersion) {
    *driverVersion = 11020;
    return 0;
}

int cuInit(unsigned int Flags) {
    printf("[\033[31mPROXY\033[0m] Bypassing cuInit(%u)...\n", Flags);
    fflush(stdout);
    return 0;
}

int cuDeviceGetCount(int *count) {
    *count = 1;
    return 0;
}

int cuDeviceGet(int *device, int ordinal) {
    *device = 0;
    return 0;
}

int cuDeviceGetName(char *name, int len, int dev) {
    snprintf(name, len, "Sovereign-MI300X-Bypass");
    return 0;
}

int cuDeviceTotalMem_v2(size_t *bytes, int dev) {
    *bytes = (size_t)1024 * 1024 * 1024 * 64; // 64 GB
    return 0;
}

int cuDeviceComputeCapability(int *major, int *minor, int dev) {
    *major = 8;
    *minor = 0;
    return 0;
}

int cuCtxCreate_v2(void **pctx, unsigned int flags, int dev) {
    *pctx = (void*)0x1234;
    return 0;
}

int cuCtxDestroy_v2(void *ctx) {
    return 0;
}

int cuMemAlloc_v2(unsigned long long *dptr, size_t bytesize) {
    *dptr = 0;
    return 0;
}

int cuMemFree_v2(unsigned long long dptr) {
    return 0;
}


int cuDeviceGetAttribute(int *pi, int attrib, int dev) {
    // 75 = CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MAJOR
    if (attrib == 75) {
        *pi = 8;
        return 0;
    }
    // 76 = CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MINOR
    if (attrib == 76) {
        *pi = 0;
        return 0;
    }
    *pi = 1; // dummy for everything else
    return 0;
}
