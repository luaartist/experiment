(* PyTorch on AMD MI300X directly from Wolfram *)
Print["=== Wolfram Engine + PyTorch (AMD HIP) Integration ==="];

(* Start an external Python session using the SYSTEM Python *)
session = StartExternalSession[<|"System" -> "Python", "Executable" -> "/usr/bin/python3"|>];

(* Run PyTorch in Python on the MI300X *)
pycmd = "
import torch
import time

def test_gpu_tensor():
    if torch.version.hip is None:
        return 'No HIP backend detected'
    
    # Create tensor directly on AMD GPU
    t1 = time.time()
    tensor_a = torch.ones((5000, 5000), device='cuda') 
    tensor_b = torch.ones((5000, 5000), device='cuda')
    result = torch.matmul(tensor_a, tensor_b)
    torch.cuda.synchronize()
    t2 = time.time()
    
    return {
        'hardware': torch.cuda.get_device_name(0),
        'hip_version': torch.version.hip,
        'calculation_time_ms': round((t2 - t1) * 1000, 2),
        'tensor_shape': list(result.shape)
    }

test_gpu_tensor()
";

Print["Executing PyTorch Matrix Multiplication on GPU..."];
result = ExternalEvaluate[session, pycmd];

Print["\n=== Results ==="];
Print["Hardware Detected: ", result["hardware"]];
Print["HIP Version: ", result["hip_version"]];
Print["Matrix shape: ", result["tensor_shape"]];
Print["GPU Time: ", result["calculation_time_ms"], " ms"];

DeleteObject[session];
