"""
Complete DynamicFlux Core Implementation
=======================================

Based on the actual DynamicFlux algorithm: G'(t) = S - α(G(t)) + ΔM + U - F
Where:
- G(t) = Current flux (quantum state)
- S = Baseline growth (2.0)
- α = Decay factor (0.1)
- ΔM = Growth rate/Delta M
- U = Usage parameter
- F = Regulator signal (0 or 1)
"""

import torch
import torch.nn as nn
import numpy as np
from typing import Dict, List, Optional, Tuple
import json
from pathlib import Path

class DynamicFluxCore:
    """
    Core DynamicFlux algorithm implementation
    Formula: G'(t) = S - α(G(t)) + ΔM + U - F
    """
    
    def __init__(self, initial_flux=5.0):
        # Core parameters
        self.S = 2.0                    # Baseline growth
        self.alpha = 0.1                # Decay factor
        self.current_flux = initial_flux # G(t)
        self.delta_m = 0.5              # Growth rate
        self.U = 1.0                    # Usage parameter
        self.regulator_active = False   # F (0 or 1)
        self.threshold_barrier = 50.0   # Maximum allowed flux
        
        # Safety mechanism
        self.safe_alert_threshold = 30.0
        self.required_safe_periods = 3
        self.current_safe_period_count = 0
        self.current_alert_level = 0.0
        
        # History tracking
        self.previous_flux = initial_flux
        self.flux_history = []
        
    def calculate_dynamic_flux_prime(self):
        """Calculate G'(t) using the DynamicFlux formula"""
        F = 1.0 if self.regulator_active else 0.0
        dynamic_flux_prime = self.S - (self.alpha * self.current_flux) + self.delta_m + self.U - F
        return dynamic_flux_prime
        
    def update_dynamic_flux(self):
        """Update the dynamic flux value"""
        # Store previous for rollback
        self.previous_flux = self.current_flux
        
        # Calculate new flux
        dynamic_flux_prime = self.calculate_dynamic_flux_prime()
        
        # If regulator active, halt growth
        if self.regulator_active:
            dynamic_flux_prime = 0
            
        # Update flux
        self.current_flux += dynamic_flux_prime
        
        # Check threshold barrier
        if self.current_flux > self.threshold_barrier:
            print(f"ALERT: Threshold barrier ({self.threshold_barrier}) exceeded! Rolling back...")
            self.current_flux = self.previous_flux
            
        # Store in history
        self.flux_history.append(self.current_flux)
        if len(self.flux_history) > 1000:
            self.flux_history.pop(0)
            
    def evaluate_alert_level(self, alert_level):
        """Evaluate alert level and set regulator"""
        self.current_alert_level = alert_level
        
        was_active = self.regulator_active
        self.regulator_active = alert_level > 50
        
        if self.regulator_active and not was_active:
            print("ALERT: Alert level exceeded 50. Regulator signal set to HALT (1)")
            self.current_safe_period_count = 0
            
    def check_for_safe_recovery(self):
        """Check if conditions are safe for sustained period"""
        if self.regulator_active:
            if self.current_alert_level < self.safe_alert_threshold:
                self.current_safe_period_count += 1
                
                if self.current_safe_period_count >= self.required_safe_periods:
                    self.regulator_active = False
                    self.current_safe_period_count = 0
                    print("SAFETY: F-stop regulator reset after sustained safe conditions")
            else:
                if self.current_safe_period_count > 0:
                    self.current_safe_period_count = 0

class DynamicFluxTensor(nn.Module):
    """PyTorch implementation of DynamicFlux for neural networks"""
    
    def __init__(self, dimensions=512, initial_flux=5.0):
        super().__init__()
        self.dimensions = dimensions
        
        # DynamicFlux parameters as learnable tensors
        self.S = nn.Parameter(torch.full((dimensions,), 2.0))
        self.alpha = nn.Parameter(torch.full((dimensions,), 0.1))
        self.delta_m = nn.Parameter(torch.full((dimensions,), 0.5))
        self.U = nn.Parameter(torch.full((dimensions,), 1.0))
        
        # State tracking
        self.register_buffer('current_flux', torch.full((dimensions,), initial_flux))
        self.register_buffer('threshold_barrier', torch.full((dimensions,), 50.0))
        self.register_buffer('regulator_active', torch.zeros(dimensions, dtype=torch.bool))
        
    def forward(self, x, alert_levels=None):
        """
        Apply DynamicFlux transformation to input tensor
        x: Input tensor [batch_size, dimensions]
        alert_levels: Optional alert levels [batch_size, dimensions]
        """
        batch_size = x.shape[0]
        
        # Update alert levels if provided
        if alert_levels is not None:
            self.regulator_active = alert_levels > 50
            
        # Calculate F (regulator signal)
        F = self.regulator_active.float()
        
        # Calculate dynamic flux prime for each dimension
        # G'(t) = S - α(G(t)) + ΔM + U - F
        dynamic_flux_prime = (self.S - 
                             self.alpha * self.current_flux + 
                             self.delta_m + 
                             self.U - 
                             F)
        
        # Apply to input
        output = x * dynamic_flux_prime.unsqueeze(0)
        
        # Update current flux
        with torch.no_grad():
            new_flux = self.current_flux + dynamic_flux_prime
            
            # Apply threshold barrier
            exceeded = new_flux > self.threshold_barrier
            new_flux = torch.where(exceeded, self.current_flux, new_flux)
            
            self.current_flux.copy_(new_flux)
            
        return output

class QuantumDynamicFluxCore(nn.Module):
    """5D Quantum implementation of DynamicFlux"""
    
    def __init__(self, base_dim=512, quantum_dims=5):
        super().__init__()
        self.base_dim = base_dim
        self.quantum_dims = quantum_dims
        
        # DynamicFlux core for each quantum dimension
        self.flux_cores = nn.ModuleList([
            DynamicFluxTensor(base_dim) for _ in range(quantum_dims)
        ])
        
        # Quantum entanglement weights
        self.entanglement = nn.Parameter(torch.randn(quantum_dims, quantum_dims) * 0.1)
        
        # F-stop aperture control
        self.aperture = nn.Parameter(torch.tensor(2.8))
        
    def forward(self, quantum_state):
        """
        Process 5D quantum state through DynamicFlux
        quantum_state: [batch_size, quantum_dims, base_dim]
        """
        batch_size = quantum_state.shape[0]
        
        # Process each quantum dimension
        flux_outputs = []
        for i in range(self.quantum_dims):
            flux_out = self.flux_cores[i](quantum_state[:, i])
            flux_outputs.append(flux_out)
            
        # Stack outputs
        flux_tensor = torch.stack(flux_outputs, dim=1)
        
        # Apply quantum entanglement
        entangled = torch.einsum('bqd,qr->brd', flux_tensor, self.entanglement)
        
        # Apply aperture control
        aperture_factor = torch.sigmoid((self.aperture - 1.4) / 20.6)
        
        # Full 5D at f/1.4, restricted to 3D at f/22
        gated_output = flux_tensor * (1 - aperture_factor) + entangled * aperture_factor
        
        return gated_output

class DynaLLMWithDynamicFlux(nn.Module):
    """Complete Dyna LLM using proper DynamicFlux algorithm"""
    
    def __init__(self, vocab_size=50000, d_model=512, n_blocks=6):
        super().__init__()
        self.vocab_size = vocab_size
        self.d_model = d_model
        self.n_blocks = n_blocks
        
        # Token embeddings
        self.token_embed = nn.Embedding(vocab_size, d_model)
        self.pos_embed = nn.Embedding(2048, d_model)
        
        # DynamicFlux blocks
        self.flux_blocks = nn.ModuleList([
            QuantumDynamicFluxCore(d_model, quantum_dims=5)
            for _ in range(n_blocks)
        ])
        
        # Output projection
        self.output_norm = nn.LayerNorm(d_model * 5)
        self.lm_head = nn.Linear(d_model * 5, vocab_size)
        
        # Alert level predictor (for regulator control)
        self.alert_predictor = nn.Linear(d_model, 1)
        
    def forward(self, tokens):
        """Forward pass through Dyna LLM with DynamicFlux"""
        B, T = tokens.shape
        
        # Embeddings
        tok_emb = self.token_embed(tokens)
        pos_emb = self.pos_embed(torch.arange(T, device=tokens.device))
        x = tok_emb + pos_emb
        
        # Convert to 5D quantum state
        quantum_state = self.to_quantum_state(x)
        
        # Process through DynamicFlux blocks
        for block in self.flux_blocks:
            # Predict alert levels
            alert_levels = torch.sigmoid(self.alert_predictor(x)) * 100
            
            # Apply DynamicFlux
            quantum_state = block(quantum_state)
            
            # Update x from quantum state
            x = quantum_state.mean(dim=1)  # Collapse quantum dimensions
            
        # Final output
        output = quantum_state.reshape(B, T, -1)
        output = self.output_norm(output)
        logits = self.lm_head(output)
        
        return logits
        
    def to_quantum_state(self, x):
        """Convert regular tensor to 5D quantum state"""
        B, T, D = x.shape
        
        # Create 5D representation
        quantum_state = torch.zeros(B * T, 5, D, device=x.device)
        
        # Spatial dimensions (x, y, z)
        quantum_state[:, 0] = x.reshape(B * T, D)
        quantum_state[:, 1] = torch.roll(x.reshape(B * T, D), shifts=1, dims=1)
        quantum_state[:, 2] = torch.roll(x.reshape(B * T, D), shifts=-1, dims=1)
        
        # Gravity dimension (information density)
        quantum_state[:, 3] = torch.norm(x.reshape(B * T, D), dim=1, keepdim=True) * x.reshape(B * T, D)
        
        # Spatial field dimension (stochastic)
        quantum_state[:, 4] = x.reshape(B * T, D) + torch.randn_like(x.reshape(B * T, D)) * 0.1
        
        return quantum_state.reshape(B, T, 5, D).mean(dim=1)  # Average over sequence

# Portfolio optimization using DynamicFlux
class DynamicFluxPortfolio:
    """Investment strategy using DynamicFlux algorithm"""
    
    def __init__(self, initial_investment=1000.0):
        self.flux_core = DynamicFluxCore()
        self.initial_investment = initial_investment
        self.current_value = initial_investment
        self.history = []
        
    def simulate_cycle(self, market_conditions):
        """Simulate one investment cycle"""
        # Set DynamicFlux parameters based on market
        self.flux_core.delta_m = market_conditions.get('growth_rate', 0.5)
        self.flux_core.U = market_conditions.get('usage', 1.0)
        alert_level = market_conditions.get('volatility', 0) * 100
        
        # Evaluate alert and update flux
        self.flux_core.evaluate_alert_level(alert_level)
        self.flux_core.check_for_safe_recovery()
        self.flux_core.update_dynamic_flux()
        
        # Calculate portfolio growth
        growth_factor = self.flux_core.calculate_dynamic_flux_prime() / 10
        self.current_value *= (1 + growth_factor)
        
        # Record history
        self.history.append({
            'value': self.current_value,
            'flux': self.flux_core.current_flux,
            'roi': ((self.current_value - self.initial_investment) / self.initial_investment) * 100,
            'regulator': self.flux_core.regulator_active
        })
        
        return self.current_value
        
    def get_roi(self):
        """Calculate return on investment"""
        return ((self.current_value - self.initial_investment) / self.initial_investment) * 100


if __name__ == "__main__":
    # Test DynamicFlux Core
    print("Testing DynamicFlux Core Algorithm")
    print("==================================")
    
    flux = DynamicFluxCore()
    print(f"Initial flux: {flux.current_flux}")
    print(f"Formula: G'(t) = S - α(G(t)) + ΔM + U - F")
    print(f"Where: S={flux.S}, α={flux.alpha}, ΔM={flux.delta_m}, U={flux.U}, F={0}")
    
    # Simulate a few cycles
    for i in range(5):
        flux.update_dynamic_flux()
        print(f"Cycle {i+1}: G(t) = {flux.current_flux:.2f}, G'(t) = {flux.calculate_dynamic_flux_prime():.2f}")
    
    # Test Dyna LLM
    print("\n\nTesting Dyna LLM with DynamicFlux")
    print("==================================")
    
    model = DynaLLMWithDynamicFlux(vocab_size=50000, d_model=256, n_blocks=4)
    total_params = sum(p.numel() for p in model.parameters())
    print(f"Model parameters: {total_params:,}")
    print(f"Model size: {total_params * 4 / 1024 / 1024:.2f} MB")
    
    # Test forward pass
    test_tokens = torch.randint(0, 50000, (2, 64))
    logits = model(test_tokens)
    print(f"Output shape: {logits.shape}")
    
    # Test portfolio simulation
    print("\n\nTesting DynamicFlux Portfolio")
    print("=============================")
    
    portfolio = DynamicFluxPortfolio(1000)
    
    # Simulate market conditions
    for i in range(10):
        conditions = {
            'growth_rate': np.random.random() * 1.5 - 0.2,
            'usage': np.random.random() * 2.0,
            'volatility': np.random.random() * 0.8
        }
        
        value = portfolio.simulate_cycle(conditions)
        roi = portfolio.get_roi()
        
        print(f"Cycle {i+1}: Value=${value:.2f}, ROI={roi:.2f}%, Flux={portfolio.flux_core.current_flux:.2f}")
    
    print(f"\nFinal ROI: {portfolio.get_roi():.2f}%")