import sys
with open('modal_d3_recurrent_loop.py', 'r') as f:
    lines = f.readlines()
# line numbers are 1-indexed
start_line = 229  # def mesh_forward
end_line = 265    # line before next def (tree_bridge_process at line 266)
# convert to 0-index
start_idx = start_line - 1
end_idx = end_line   # exclusive in slicing
new_lines = [
    'def mesh_forward(x, weights):\n',
    '    \"\"\"\n',
    '    x: tensor of shape (batch, 729)\n',
    '    weights: dict with keys as above\n',
    '    Returns: output of same shape (batch, 729)\n',
    '    \"\"\"\n',
    '    input_x = x\n',
    '    # mixer\n',
    '    mixer_w = weights[\"instance.0.variant.0.layer.0.mixer.weight\"]\n',
    '    mixer_b = weights.get(\"instance.0.variant.0.layer.0.mixer.bias\")\n',
    '    x = torch.nn.functional.linear(x, mixer_w, mixer_b)  # (batch, 512)\n',
    '    # norm1\n',
    '    norm1_w = weights[\"instance.0.variant.0.layer.0.norm1.weight\"]\n',
    '    norm1_b = weights.get(\"instance.0.variant.0.layer.0.norm1.bias\")\n',
    '    x = torch.nn.functional.layer_norm(x, normalized_shape=x.shape[1:], weight=norm1_w, bias=norm1_b)\n',
    '    # ff1\n',
    '    ff1_w = weights[\"instance.0.variant.0.layer.0.ff1.weight\"]\n',
    '    ff1_b = weights.get(\"instance.0.variant.0.layer.0.ff1.bias\")\n',
    '    x = torch.nn.functional.linear(x, ff1_w, ff1_b)  # (batch, 2048)\n',
    '    # ff2\n',
    '    ff2_w = weights[\"instance.0.variant.0.layer.0.ff2.weight\"]\n',
    '    ff2_b = weights.get(\"instance.0.variant.0.layer.0.ff2.bias\")\n',
    '    x = torch.nn.functional.linear(x, ff2_w, ff2_b)  # (batch, 512)\n',
    '    # norm2\n',
    '    norm2_w = weights[\"instance.0.variant.0.layer.0.norm2.weight\"]\n',
    '    norm2_b = weights.get(\"instance.0.variant.0.layer.0.norm2.bias\")\n',
    '    x = torch.nn.functional.layer_norm(x, normalized_shape=x.shape[1:], weight=norm2_w, bias=norm2_b)\n',
    '    # gate\n',
    '    gate_w = weights[\"instance.0.variant.0.layer.0.gate.weight\"]\n',
    '    gate_b = weights.get(\"instance.0.variant.0.layer.0.gate.bias\")\n',
    '    gate = torch.nn.functional.linear(x, gate_w, gate_b)  # (batch, 729)\n',
    '    # residual\n',
    '    return input_x + gate\n'
]
new_content = ''.join(lines[:start_idx] + new_lines + lines[end_idx:])
with open('modal_d3_recurrent_loop.py', 'w') as f:
    f.write(new_content)
print('Replacement done')
