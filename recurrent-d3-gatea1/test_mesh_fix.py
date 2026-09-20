import torch
import sys
sys.path.insert(0, '.')
with open('modal_d3_recurrent_loop.py', 'r') as f:
    code = f.read()
exec(code, globals())
weights = {}
weights['instance.0.variant.0.layer.0.mixer.weight'] = torch.randn(512, 729)
weights['instance.0.variant.0.layer.0.mixer.bias'] = torch.randn(512)
weights['instance.0.variant.0.layer.0.norm1.weight'] = torch.randn(512)
weights['instance.0.variant.0.layer.0.norm1.bias'] = torch.randn(512)
weights['instance.0.variant.0.layer.0.ff1.weight'] = torch.randn(2048, 512)
weights['instance.0.variant.0.layer.0.ff1.bias'] = torch.randn(2048)
weights['instance.0.variant.0.layer.0.ff2.weight'] = torch.randn(512, 2048)
weights['instance.0.variant.0.layer.0.ff2.bias'] = torch.randn(512)
weights['instance.0.variant.0.layer.0.norm2.weight'] = torch.randn(512)
weights['instance.0.variant.0.layer.0.norm2.bias'] = torch.randn(512)
weights['instance.0.variant.0.layer.0.gate.weight'] = torch.randn(729, 512)
weights['instance.0.variant.0.layer.0.gate.bias'] = torch.randn(729)
x = torch.randn(2, 729)
out = mesh_forward(x, weights)
print('Input shape:', x.shape)
print('Output shape:', out.shape)
assert out.shape == x.shape, f'Shape mismatch: {out.shape} vs {x.shape}'
print('Shape test passed.')
assert not torch.isnan(out).any(), 'Output contains NaN'
print('No NaN.')
