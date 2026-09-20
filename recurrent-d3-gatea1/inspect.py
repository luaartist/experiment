import torch
from safetensors.torch import load_file
state = load_file('/weights/model-001.safetensors')
print('token_embedding.weight shape:', state['token_embedding.weight'].shape)
print('output.weight shape:', state['output.weight'].shape)
print('ln_f.weight shape:', state['ln_f.weight'].shape)
print('ln_f.bias shape:', state['ln_f.bias'].shape)
