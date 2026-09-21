(* --- WOLFRAM + MI300X BAREMETAL GPU RENDERING --- *)
Print["[SYSTEM] Booting Wolfram Engine -> AMD GPU Rendering Bridge..."];

(* 1. Launch the External AMD ROCm Tunnel *)
session = StartExternalSession[<|"System" -> "Python", "Executable" -> "/usr/bin/python3"|>];

(* 2. Define the Python payload that commands the MI300X to render a fractal explicitly on the GPU *)
pyRenderPayload = "
import torch
import time
import numpy as np

def render_mandelbrot_on_amd(width=2000, height=2000, max_iter=200):
    if torch.version.hip is None:
        return 'ERROR: HIP Backend Missing'
        
    t0 = time.time()
    
    # Generate spatial coordinates natively on the AMD Instinct hardware
    y, x = torch.meshgrid(torch.linspace(-1.5, 1.5, height, device='cuda'), 
                          torch.linspace(-2.0, 1.0, width, device='cuda'))
    c = x + 1j * y
    z = torch.zeros_like(c)
    
    # Allocate the image render buffer on the GPU
    render_buffer = torch.zeros((height, width), dtype=torch.int32, device='cuda')
    
    # Execute the massive parallel compute block
    for i in range(max_iter):
        mask = torch.abs(z) <= 2.0
        z[mask] = z[mask]**2 + c[mask]
        render_buffer[mask] += 1
        
    torch.cuda.synchronize()
    t1 = time.time()
    
    # Normalize and convert for Wolfram interpretation
    normalized = (render_buffer.float() / max_iter).cpu().numpy()
    
    return {
        'hardware': torch.cuda.get_device_name(0),
        'gpu_time_ms': round((t1 - t0) * 1000, 2),
        'image_matrix': normalized.tolist()
    }

render_mandelbrot_on_amd()
";

Print["[GPU] Dispatching 2000x2000 rendering matrix to the MI300X Compute Units..."];
result = ExternalEvaluate[session, pyRenderPayload];

Print["\n=== RENDERING COMPLETE ==="];
Print["Target Active: ", result["hardware"]];
Print["GPU Execution Time: ", result["gpu_time_ms"], " ms"];

(* 3. Pull the AMD Tensor calculation directly into Wolfram's Visual Graphics Engine *)
Print["[WOLFRAM] Ingesting raw AMD Tensor output into Graphics Kernel..."];
matrixData = result["image_matrix"];

gpuImage = Colorize[Image[matrixData]];
outputPath = "/root/workspace/vessel-production/Prologue/010_compiler_playground/wolfram_gpu_render.png";

Export[outputPath, gpuImage];

Print["✅ Render saved directly to disk: ", outputPath];
DeleteObject[session];
