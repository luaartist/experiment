# Simple Brain Layer (TRIBE v2 inspired mapping)
# Takes emergent reservoir vector + JEPA/gameform features → rule embedding or next action prediction

import torch
import torch.nn as nn

class SimpleBrainLayer(nn.Module):
    def __init__(self, input_dim=729, hidden_dim=256, output_dim=64):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim * 2, hidden_dim),  # reservoir left + right or concatenated features
            nn.ReLU(),
            nn.Linear(hidden_dim, output_dim),
        )
        self.output_dim = output_dim

    def forward(self, emergent_vector, jepa_features=None):
        if jepa_features is None:
            jepa_features = torch.zeros_like(emergent_vector)
        x = torch.cat([emergent_vector, jepa_features], dim=-1)
        return self.net(x)


# Add to BinauralInterface in next version:
# self.brain = SimpleBrainLayer()
# rule_embedding = self.brain(torch.from_numpy(combined_state), torch.from_numpy(jepa_vec))
