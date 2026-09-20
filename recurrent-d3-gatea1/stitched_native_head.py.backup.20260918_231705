"""Exact-width stitched diagnostic; output semantics remain unverified.

Uses the supplied backbone and BitLinear computation unchanged, but exposes
raw head outputs rather than assuming decimal-digit groups. No decoder added.
"""

def construct_stitched_native(source, state):
    import torch

    # Use output weight as the arithmetic head weight
    weight = state['output.weight']
    if weight.ndim != 2:
        raise ValueError('output.weight must be a matrix')
    width, hidden = weight.shape
    vocab, embedding_hidden = state['token_embedding.weight'].shape
    if hidden != embedding_hidden or width <= 0:
        raise ValueError('Head and embedding dimensions are incompatible')
    layers = sorted({int(k.split('.')[1]) for k in state if k.startswith('blocks.')})
    if layers != list(range(len(layers))):
        raise ValueError('Block indices must be contiguous')

    class StitchedHead(torch.nn.Module):
        def __init__(self, source_model, state):
            super().__init__()
            self.token_embedding = source_model.token_embedding
            self.position_embedding = source_model.position_embedding
            self.blocks = source_model.folder_layers
            # Build ln_f from state dict
            ln_f_weight = state['ln_f.weight']
            ln_f_bias = state['ln_f.bias']
            hidden_size = ln_f_weight.shape[0]
            self.ln_f = torch.nn.LayerNorm(hidden_size, elementwise_affine=True)
            self.ln_f.weight = torch.nn.Parameter(ln_f_weight)
            self.ln_f.bias = torch.nn.Parameter(ln_f_bias)
            # Extract head weight and bias from state
            weight = state['output.weight']
            if weight.ndim != 2:
                raise ValueError('output.weight must be a matrix')
            in_features, out_features = weight.shape
            self.arithmetic_head = torch.nn.Linear(in_features, out_features, bias=False)
            if 'output.bias' in state:
                self.arithmetic_head.bias = torch.nn.Parameter(state['output.bias'])
            else:
                self.arithmetic_head.bias = None

        def forward(self, input_ids, tap_layer=None):
            length = input_ids.size(1)
            x = self.token_embedding(input_ids) + self.position_embedding[:length]
            for i, block in enumerate(self.blocks):
                x = block(x)
                if tap_layer is not None and i == tap_layer:
                    break
            return self.arithmetic_head(self.ln_f(x))

    with torch.device('meta'):
        model = StitchedHead(source, state)
    return model


def verify_direct_head(model, ids):
    """Compare wrapper output to a separate head call on captured head input."""
    import torch

    captured = []
    hook = model.arithmetic_head.register_forward_pre_hook(
        lambda module, args: captured.append(args[0].detach().clone()))
    try:
        with torch.inference_mode():
            output = model(ids, tap_layer=None)
    finally:
        hook.remove()
    if len(captured) != 1:
        raise AssertionError('Expected exactly one head invocation')
    with torch.inference_mode():
        direct = model.arithmetic_head(captured[0])
    assert torch.isfinite(output).all(), 'Nonfinite native head output'
    assert torch.equal(output, direct), 'Native output differs from direct head output'
    assert output.shape == (*ids.shape, model.arithmetic_head.out_features)
    return {'shape': list(output.shape), 'finite': True, 'exact_equal': True,
            'max_abs_difference': float((output - direct).abs().max())}


def load_stitched_native(source, state):
    print('LOAD_STITCHED_NATIVE CALLED', flush=True)
    model = construct_stitched_native(source, state)
    # The backbone is already loaded via the source model, and the head is set from state.
    # We do not load the state dict again to avoid overwriting our head.
    return model.eval()
