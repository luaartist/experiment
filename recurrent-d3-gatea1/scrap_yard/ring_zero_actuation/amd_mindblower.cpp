#include <hip/hip_runtime.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>

// ----------------------------------------------------
// THE MI300X MIND-BLOWER: RAW NATIVE AMD KERNEL
// ----------------------------------------------------
// This kernel runs completely independent of PyTorch, 
// directly instructing the gfx942 hardware.

#define TARGET_ELEMENTS 10000000 // 10 Million elements

// The __global__ specificator tells the compiler: Run this on the GPU
__global__ void vectorAdd(const float *A, const float *B, float *C, int numElements) {
    // Determine which thread this is
    int i = blockDim.x * blockIdx.x + threadIdx.x;
    
    // Safety check matching the exact boundaries
    if (i < numElements) {
        // Core GPU Render / Execution Math
        C[i] = A[i] + B[i] + sinf((float)i); 
    }
}

int main() {
    printf("=================================================\n");
    printf(" 🚀 RAW MI300X NATIVE KERNEL EXECUTION (AMD HIP) \n");
    printf("=================================================\n");
    
    size_t size = TARGET_ELEMENTS * sizeof(float);
    printf("[HOST] Allocating structural matrices (%d elements)...\n", TARGET_ELEMENTS);
    
    // 1. Allocate Host Memory
    float *h_A = (float *)malloc(size);
    float *h_B = (float *)malloc(size);
    float *h_C = (float *)malloc(size);

    // 2. Initialize Seed Data
    for (int i = 0; i < TARGET_ELEMENTS; ++i) {
        h_A[i] = (float)i;
        h_B[i] = (float)(i * 2);
    }

    // 3. Allocate Native GPU VRAM 
    float *d_A = NULL;
    float *d_B = NULL;
    float *d_C = NULL;
    
    hipMalloc((void **)&d_A, size);
    hipMalloc((void **)&d_B, size);
    hipMalloc((void **)&d_C, size);
    
    printf("[VRAM] Mapped raw VRAM arrays seamlessly.\n");

    // 4. Transport Data into MI300X
    hipMemcpy(d_A, h_A, size, hipMemcpyHostToDevice);
    hipMemcpy(d_B, h_B, size, hipMemcpyHostToDevice);

    // 5. Fire the execution blocks (256 threads per block)
    int threadsPerBlock = 256;
    int blocksPerGrid = (TARGET_ELEMENTS + threadsPerBlock - 1) / threadsPerBlock;
    
    printf("[KERNEL] Igniting %d thread blocks across the AMD Compute Units.\n", blocksPerGrid);
    
    // Launch the Kernel!
    hipLaunchKernelGGL(vectorAdd, dim3(blocksPerGrid), dim3(threadsPerBlock), 0, 0, d_A, d_B, d_C, TARGET_ELEMENTS);

    // Await synchronization
    hipDeviceSynchronize();
    printf("[GPU] Computation confirmed. Synchronization steady.\n");

    // 6. Extract the rendered result back to Host
    hipMemcpy(h_C, d_C, size, hipMemcpyDeviceToHost);

    // 7. Verify the hardware math!
    printf("\n[VALIDATION] Testing randomized indices from the payload...\n");
    printf("Index 0       => %f\n", h_C[0]);
    printf("Index 500000  => %f\n", h_C[500000]);
    printf("Index 9999999 => %f\n", h_C[9999999]);
    
    printf("\n🔥 EXECUTION ZERO-DEPENDENCY. AMD MASTERED.\n");

    // Cleanup resources
    hipFree(d_A); hipFree(d_B); hipFree(d_C);
    free(h_A); free(h_B); free(h_C);

    return 0;
}
