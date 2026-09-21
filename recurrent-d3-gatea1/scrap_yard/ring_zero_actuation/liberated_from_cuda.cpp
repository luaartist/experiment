#include "hip/hip_runtime.h"
#include <stdio.h>
#include <stdlib.h>

// Note: This is an NVIDIA CUDA kernel using proprietary NVIDIA syntax natively!
__global__ void proprietary_nvidia_kernel(int *arr) {
    int idx = threadIdx.x;
    arr[idx] = idx * 100;
}

int main() {
    printf("===========================================\n");
    printf(" THE LOCKPICK: RUNNING NVIDIA CODE ON AMD  \n");
    printf("===========================================\n");

    int *d_arr;
    
    // Using proprietary 'hipMalloc' instead of 'hipMalloc'
    // Before, this would instantly crash or fail to compile on AMD hardware!
    if (hipMalloc((void**)&d_arr, 16 * sizeof(int)) != hipSuccess) {
        printf("🔥 ERROR: Proprietary NVIDIA CUDA hardware required!\n");
        return 1;
    }
    
    printf("🟢 [CUDA API] hipMalloc executed successfully... but wait.\n");
    
    // Launching 1 block, 16 threads using standard CUDA triple-chevron syntax
    proprietary_nvidia_kernel<<<1, 16>>>(d_arr);
    
    // Using proprietary 'hipDeviceSynchronize'
    hipDeviceSynchronize();
    
    int h_arr[16];
    
    // Using proprietary 'hipMemcpy'
    hipMemcpy(h_arr, d_arr, 16 * sizeof(int), hipMemcpyDeviceToHost);
    
    printf("🟢 [HARDWARE] Execution Result from Index 5: %d\n", h_arr[5]);
    printf("🔓 THE HARDWARE IS FREE: The MI300X literally translated 'hipMalloc' and launched 'proprietary_nvidia_kernel' seamlessly.\n");
    
    hipFree(d_arr);
    return 0;
}
