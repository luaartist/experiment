import torch
import numpy as np

def extract_vliw_priorities_via_svd(tph_tensor_layer, tph_keys, device='cpu'):
    """
    Surgically extracts VLIW priority routing via SVD/PCA.
    Bypasses standard transformer mean-pooling by treating the tensor 
    as a synthetic particle cloud and finding the dominant structural axis.
    
    Args:
        tph_tensor_layer: torch.Tensor, the loaded `.pth` layer weights 
                          representing the folder_layers for a specific clone.
        tph_keys: list of strings, the routing lanes (e.g., ['alu', 'valu', ...])
        device: string, 'cpu' or 'cuda'
        
    Returns:
        priorities: dict, mapping of tph_keys to their SVD-derived priority (0.0 to 1.0)
    """
    # Ensure tensor is 2D for SVD (flattening extra dimensions if needed)
    # If the loaded .pth is a state_dict, we need to extract a meaningful weight matrix.
    # We will simulate this extraction on the raw byte structure or the primary weight tensor.
    
    # 1. Flatten and normalize the tensor to create the "GPU forensic" particle cloud
    if isinstance(tph_tensor_layer, dict):
        # Extract the largest weight tensor as the primary structural anchor
        largest_key = max(tph_tensor_layer.keys(), key=lambda k: tph_tensor_layer[k].numel())
        tensor = tph_tensor_layer[largest_key].to(device).to(torch.float32)
    else:
        tensor = tph_tensor_layer.to(device).to(torch.float32)
        
    if tensor.dim() > 2:
        tensor = tensor.view(tensor.size(0), -1)
    elif tensor.dim() == 1:
        tensor = tensor.unsqueeze(0)
        
    # 2. Mean centering (Orphan tracking foundation)
    mean = torch.mean(tensor, dim=0)
    centered = tensor - mean
    
    # 3. SVD Calculation (The LHC-like interaction mapping)
    # We extract the first principal component (U * S) across the subset dimension 
    # to find the dominant structural axis without cross-lane pooling.
    try:
        # For computational efficiency on large meshes, we use a low-rank approximation if possible,
        # but torch.svd works for moderate sizes. We'll use PCA via SVD on the covariance if too large.
        if centered.size(0) > 1000 and centered.size(1) > 1000:
            # Random projection for massive tensors (GPU forensics optimization)
            U, S, V = torch.svd_lowrank(centered, q=len(tph_keys))
            # Column 0 of V represents dominant right singular vector
            dominant_axis = torch.abs(V[:len(tph_keys), 0])
        else:
            U, S, Vh = torch.linalg.svd(centered, full_matrices=False)
            # Row 0 of Vh represents dominant right singular vector
            dominant_axis = torch.abs(Vh[0, :len(tph_keys)]) 
    except Exception as e:
        print(f"[Surgery Error] SVD failed: {e}. Falling back to variance mapping.")
        dominant_axis = torch.var(centered, dim=0)[:len(tph_keys)]
        
    # If the tensor dimension is smaller than our keys, pad it
    if dominant_axis.size(0) < len(tph_keys):
        pad_size = len(tph_keys) - dominant_axis.size(0)
        dominant_axis = torch.cat([dominant_axis, torch.ones(pad_size, device=device)*0.1])
        
    # 4. Softmax normalization to distribute probabilities across the VLIW lanes
    priorities_tensor = torch.nn.functional.softmax(dominant_axis, dim=0)
    
    # Map back to keys
    priorities = {k: float(p) for k, p in zip(tph_keys, priorities_tensor.cpu().numpy())}
    
    return priorities

def orphan_scanning(priorities, threshold=0.05):
    """
    Identifies 'orphan' priorities (lanes with near-zero activation)
    that indicate a VLIW signature collapse or tamper anomaly.
    """
    orphans = [k for k, v in priorities.items() if v < threshold]
    return orphans
