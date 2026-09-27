#!/usr/bin/env python3
"""
DynaLLM Full Model Implementation
=================================
Properly loads and uses the full 733M parameter transformer model for text generation.
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
from pathlib import Path
import json
from typing import Optional, List, Dict, Tuple

class TransformerBlock(nn.Module):
    """Single transformer block with quantum projection"""
    def __init__(self, d_model, n_heads):
        super().__init__()
        self.ln1 = nn.LayerNorm(d_model)
        self.ln2 = nn.LayerNorm(d_model)
        self.attn = nn.MultiheadAttention(d_model, n_heads, batch_first=True)
        self.mlp = nn.Sequential(
            nn.Linear(d_model, 4 * d_model),
            nn.GELU(),
            nn.Linear(4 * d_model, d_model)
        )
        # Quantum projection layer (projects to 7 quantum dimensions)
        # Note: nn.Linear(in_features, out_features) so d_model -> 7
        self.quantum_proj = nn.Linear(d_model, 7)
        # Quantum integration layer (projects back from 7 to d_model)
        self.quantum_integrate = nn.Linear(7, d_model)
    
    def forward(self, x, use_quantum=False):
        # Self-attention with residual
        normed = self.ln1(x)
        attn_out, _ = self.attn(normed, normed, normed)
        x = x + attn_out
        
        # MLP with residual
        normed = self.ln2(x)
        mlp_out = self.mlp(normed)
        x = x + mlp_out
        
        # Optional quantum projection with integration
        if use_quantum:
            quantum_features = self.quantum_proj(x)  # [batch, seq, 7]
            # Integrate quantum features back into main dimension space
            quantum_integrated = self.quantum_integrate(quantum_features)  # [batch, seq, d_model]
            # Add quantum contribution with small weight to maintain stability
            x = x + 0.1 * quantum_integrated
        
        return x

class DynaLLMModel(nn.Module):
    """Full DynaLLM model with 20 transformer blocks"""
    def __init__(self, vocab_size=50000, d_model=1536, n_heads=24, n_layers=20, max_seq_len=8192):
        super().__init__()
        self.d_model = d_model
        self.n_heads = n_heads
        self.n_layers = n_layers
        self.vocab_size = vocab_size
        
        # Token and position embeddings
        self.token_embedding = nn.Embedding(vocab_size, d_model)
        self.position_embedding = nn.Embedding(max_seq_len, d_model)
        
        # 20 Transformer blocks (as found in checkpoint)
        self.blocks = nn.ModuleList([
            TransformerBlock(d_model, n_heads) for _ in range(n_layers)
        ])
        
        # Final layer norm and output projection
        self.ln_f = nn.LayerNorm(d_model)
        self.output = nn.Linear(d_model, vocab_size)
        
    def forward(self, input_ids, use_quantum=False):
        batch_size, seq_len = input_ids.shape
        device = input_ids.device
        
        # Create position indices
        positions = torch.arange(seq_len, device=device).unsqueeze(0).expand(batch_size, -1)
        
        # Embeddings
        token_emb = self.token_embedding(input_ids)
        pos_emb = self.position_embedding(positions)
        x = token_emb + pos_emb
        
        # Pass through all transformer blocks
        for block in self.blocks:
            x = block(x, use_quantum=use_quantum)
        
        # Final layer norm and output projection
        x = self.ln_f(x)
        logits = self.output(x)
        
        return logits
    
    @torch.no_grad()
    def generate(self, 
                 input_ids: torch.Tensor,
                 max_length: int = 100,
                 temperature: float = 0.8,
                 top_k: int = 50,
                 top_p: float = 0.9,
                 use_quantum: bool = True,
                 eos_token_id: int = 3) -> torch.Tensor:
        """Generate text using the model"""
        self.eval()
        
        device = input_ids.device
        batch_size = input_ids.shape[0]
        generated = input_ids.clone()
        
        # Track which sequences are done
        unfinished_sequences = torch.ones(batch_size, dtype=torch.long, device=device)
        
        for _ in range(max_length):
            # Only process unfinished sequences
            if unfinished_sequences.sum() == 0:
                break
                
            # Get logits for the last position
            logits = self(generated, use_quantum=use_quantum)
            next_token_logits = logits[:, -1, :] / temperature
            
            # Apply repetition penalty
            for i in range(batch_size):
                for prev_token in generated[i].tolist()[-10:]:  # Look at last 10 tokens
                    next_token_logits[i, prev_token] /= 1.2  # Reduce probability
            
            # Apply top-k filtering
            if top_k > 0:
                top_k_logits, top_k_indices = torch.topk(next_token_logits, top_k)
                indices_to_remove = next_token_logits < top_k_logits[..., -1, None]
                next_token_logits[indices_to_remove] = -float('Inf')
            
            # Apply top-p (nucleus) filtering
            if top_p < 1.0:
                sorted_logits, sorted_indices = torch.sort(next_token_logits, descending=True)
                cumulative_probs = torch.cumsum(F.softmax(sorted_logits, dim=-1), dim=-1)
                
                # Remove tokens with cumulative probability above the threshold
                sorted_indices_to_remove = cumulative_probs > top_p
                sorted_indices_to_remove[..., 1:] = sorted_indices_to_remove[..., :-1].clone()
                sorted_indices_to_remove[..., 0] = 0
                
                indices_to_remove = sorted_indices_to_remove.scatter(1, sorted_indices, sorted_indices_to_remove)
                next_token_logits[indices_to_remove] = -float('Inf')
            
            # Sample from the distribution
            probs = F.softmax(next_token_logits, dim=-1)
            
            # Add a small epsilon to avoid zero probabilities
            probs = probs + 1e-10
            probs = probs / probs.sum(dim=-1, keepdim=True)
            
            try:
                next_token = torch.multinomial(probs, num_samples=1)
            except RuntimeError:
                # Fallback to argmax if multinomial fails
                next_token = torch.argmax(probs, dim=-1, keepdim=True)
            
            # Only append tokens for unfinished sequences
            next_token = next_token * unfinished_sequences.unsqueeze(-1)
            
            # Append to generated sequence
            generated = torch.cat([generated, next_token], dim=1)
            
            # Update which sequences are finished
            unfinished_sequences = unfinished_sequences * (next_token.squeeze(-1) != eos_token_id).long()
        
        return generated

class DynaLLMFullInterface:
    """Interface for using the full DynaLLM model"""
    
    def __init__(self, checkpoint_path: Optional[str] = None):
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.checkpoint_path = checkpoint_path or "/workspace/dynallm-nvidia-6000-ada-807ef7d6173c/checkpoints/quantum_epoch2_master.pt"
        self.model = None
        self.tokenizer = None
        
    def load_model(self):
        """Load the full model from checkpoint"""
        print("Loading DynaLLM full model...")
        
        # Load checkpoint first to check structure
        checkpoint = torch.load(self.checkpoint_path, map_location=self.device)
        state_dict = checkpoint['model_state_dict']
        
        # Count transformer blocks in checkpoint
        block_count = 0
        for key in state_dict.keys():
            if 'blocks.' in key and '.ln1.weight' in key:
                # Extract block number from keys like 'blocks.0.ln1.weight'
                parts = key.split('.')
                if len(parts) >= 2 and parts[1].isdigit():
                    block_num = int(parts[1])
                    block_count = max(block_count, block_num + 1)
        
        print(f"Checkpoint has {block_count} transformer blocks")
        
        # Initialize model with correct number of layers
        self.model = DynaLLMModel(
            vocab_size=50000,
            d_model=1536,
            n_heads=24,
            n_layers=block_count,  # Use actual block count from checkpoint
            max_seq_len=8192
        ).to(self.device)
        
        # Create a mapping for mismatched keys
        new_state_dict = {}
        for key, value in state_dict.items():
            # Skip quantum integration layers (not in checkpoint)
            if 'quantum_integrate' in key:
                continue
                
            new_state_dict[key] = value
        
        # Load state dict with strict=False to handle missing keys
        missing_keys, unexpected_keys = self.model.load_state_dict(new_state_dict, strict=False)
        
        if missing_keys:
            print(f"Missing keys: {len(missing_keys)} (likely quantum_integrate layers)")
            # Initialize quantum_integrate layers if missing
            for key in missing_keys:
                if 'quantum_integrate' in key:
                    # These are new layers not in checkpoint, will use random init
                    pass
        
        if unexpected_keys:
            print(f"Unexpected keys: {unexpected_keys[:5]}...")  # Show first 5
        
        self.model.eval()
        
        print(f"✓ Loaded model with {sum(p.numel() for p in self.model.parameters()) / 1e6:.1f}M parameters")
        print(f"✓ Model on {self.device}")
        
        return self.model
    
    def set_tokenizer(self, tokenizer):
        """Set the tokenizer to use"""
        self.tokenizer = tokenizer
    
    def generate_text(self, 
                      prompt: str, 
                      max_length: int = 100,
                      temperature: float = 0.8,
                      top_k: int = 50,
                      top_p: float = 0.9,
                      use_quantum: bool = True) -> str:
        """Generate text from a prompt"""
        if self.model is None:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        if self.tokenizer is None:
            raise RuntimeError("Tokenizer not set. Call set_tokenizer() first.")
        
        # Encode prompt
        if hasattr(self.tokenizer, 'encode'):
            input_ids = self.tokenizer.encode(prompt)
        elif hasattr(self.tokenizer, 'tokenize'):
            input_ids = self.tokenizer.tokenize(prompt)
        else:
            raise RuntimeError("Tokenizer must have encode() or tokenize() method")
        
        # Ensure we have some tokens
        if not input_ids or len(input_ids) == 0:
            # Fallback encoding
            input_ids = [ord(c) % self.model.vocab_size for c in prompt]
        
        # Limit input length
        max_input_length = 512
        if len(input_ids) > max_input_length:
            input_ids = input_ids[:max_input_length]
        
        # Convert to tensor
        input_ids = torch.tensor([input_ids], dtype=torch.long, device=self.device)
        
        # Generate
        with torch.no_grad():
            generated_ids = self.model.generate(
                input_ids,
                max_length=len(input_ids[0]) + max_length,  # Total length including prompt
                temperature=temperature,
                top_k=top_k,
                top_p=top_p,
                use_quantum=use_quantum
            )
        
        # Extract only the generated part (after the prompt)
        prompt_length = len(input_ids[0])
        generated_only = generated_ids[0, prompt_length:].cpu().tolist()
        
        # Decode
        if hasattr(self.tokenizer, 'decode'):
            text = self.tokenizer.decode(generated_only)
        else:
            # Improved character decoding
            chars = []
            for idx in generated_only:
                if idx == 3:  # EOS token
                    break
                if 32 <= idx <= 126:  # Printable ASCII range
                    chars.append(chr(idx))
                elif idx < 256:
                    # Map to printable character
                    chars.append(chr(32 + (idx % 95)))
            text = ''.join(chars)
        
        return text.strip()

def main():
    """Demo of using the full model"""
    print("DynaLLM Full Model Demo")
    print("=" * 50)
    
    # Load model
    interface = DynaLLMFullInterface()
    interface.load_model()
    
    # For demo, use simple character tokenizer
    class SimpleTokenizer:
        def encode(self, text):
            return [ord(c) % 50000 for c in text]
        
        def decode(self, ids):
            return ''.join([chr(id % 256) for id in ids if id != 3])  # 3 is EOS
    
    interface.set_tokenizer(SimpleTokenizer())
    
    # Generate text
    prompts = [
        "Hello, I am",
        "The quantum",
        "In the future,"
    ]
    
    for prompt in prompts:
        print(f"\nPrompt: {prompt}")
        generated = interface.generate_text(prompt, max_length=50, temperature=0.8)
        print(f"Generated: {generated}")

if __name__ == "__main__":
    main()