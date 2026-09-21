# Trial 20260921_030911 — tn36 offline reservoir agent

Real arc_agi/arcengine loop. 64x64 int8 frames -> 729-d drive -> leaky reservoir (beta=0.35, gain=0.6, leak=0.35).

```json
{
  "game": "tn36",
  "actions_taken": 20,
  "final_state": "NOT_FINISHED",
  "levels_completed": 0,
  "win_levels": 7,
  "success_proxy": 0.0,
  "total_reward": 0.0,
  "mean_waveform": 0.3664,
  "mean_phase_velocity": 0.00795,
  "escape_count": 1,
  "orphan_count": 18,
  "sieve_count": 0,
  "hypothesis_count": 2,
  "semantic_card_count": 2,
  "semantic_cards": [
    {
      "game": "tn36",
      "step": 0,
      "somatic_state": "STATE_TRANSITION",
      "phase_velocity": 0.0,
      "recent_actions": [],
      "fatal_signatures_blocked": [],
      "high_variance_orphan": null,
      "available_actions": [
        6
      ],
      "trigger": "initial"
    },
    {
      "game": "tn36",
      "step": 12,
      "somatic_state": "LIMIT_CYCLE_STUCK",
      "phase_velocity": 0.004982209531348758,
      "recent_actions": [
        6,
        6,
        6,
        6,
        6
      ],
      "fatal_signatures_blocked": [],
      "high_variance_orphan": {
        "x": 53,
        "y": 1,
        "score": 0.3888222873210907,
        "variance": 0.8571428060531616,
        "correlation": 0.5463739633560181,
        "entropy_proxy": 0.8571428060531616
      },
      "available_actions": [
        6
      ],
      "trigger": "limit_cycle"
    }
  ],
  "spectral_telemetry": [
    {
      "dominant_eigenvalue": "1.0000+0.0000j",
      "spectral_radius": 1.0,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.0,
      "aperture_f_stop": 5.6
    },
    {
      "dominant_eigenvalue": "1.0000+0.0000j",
      "spectral_radius": 1.0,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 1.95816,
      "aperture_f_stop": 5.6
    },
    {
      "dominant_eigenvalue": "1.0000+0.0000j",
      "spectral_radius": 1.0,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 1.65835,
      "aperture_f_stop": 5.6
    },
    {
      "dominant_eigenvalue": "0.9731+0.2454j",
      "spectral_radius": 1.00358,
      "phase_coherence": 0.24706,
      "is_periodic_attractor": true,
      "agency_surprise": 1.42741,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "0.9555+0.1744j",
      "spectral_radius": 0.97127,
      "phase_coherence": 0.18053,
      "is_periodic_attractor": true,
      "agency_surprise": 1.25382,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "0.9907+0.1893j",
      "spectral_radius": 1.00859,
      "phase_coherence": 0.18885,
      "is_periodic_attractor": true,
      "agency_surprise": 1.1225,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "1.0161+0.1921j",
      "spectral_radius": 1.0341,
      "phase_coherence": 0.18687,
      "is_periodic_attractor": true,
      "agency_surprise": 1.02651,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "1.0483+0.1961j",
      "spectral_radius": 1.0665,
      "phase_coherence": 0.1849,
      "is_periodic_attractor": false,
      "agency_surprise": 0.95414,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0747+0.1942j",
      "spectral_radius": 1.09207,
      "phase_coherence": 0.1788,
      "is_periodic_attractor": false,
      "agency_surprise": 0.9028,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0716+0.1753j",
      "spectral_radius": 1.08589,
      "phase_coherence": 0.16217,
      "is_periodic_attractor": false,
      "agency_surprise": 0.86591,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0641+0.1597j",
      "spectral_radius": 1.07601,
      "phase_coherence": 0.14896,
      "is_periodic_attractor": false,
      "agency_surprise": 0.83478,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0602+0.1500j",
      "spectral_radius": 1.07077,
      "phase_coherence": 0.14053,
      "is_periodic_attractor": false,
      "agency_surprise": 0.81282,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0636+0.1466j",
      "spectral_radius": 1.07366,
      "phase_coherence": 0.13695,
      "is_periodic_attractor": false,
      "agency_surprise": 0.79606,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0643+0.1388j",
      "spectral_radius": 1.0733,
      "phase_coherence": 0.1297,
      "is_periodic_attractor": false,
      "agency_surprise": 0.78386,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0646+0.1299j",
      "spectral_radius": 1.07249,
      "phase_coherence": 0.12138,
      "is_periodic_attractor": false,
      "agency_surprise": 0.77432,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0659+0.1228j",
      "spectral_radius": 1.073,
      "phase_coherence": 0.11468,
      "is_periodic_attractor": false,
      "agency_surprise": 0.76791,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0406+0.1024j",
      "spectral_radius": 1.04563,
      "phase_coherence": 0.09812,
      "is_periodic_attractor": true,
      "agency_surprise": 0.76294,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "1.0261+0.0876j",
      "spectral_radius": 1.02981,
      "phase_coherence": 0.08513,
      "is_periodic_attractor": true,
      "agency_surprise": 0.76137,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "1.0134+0.0742j",
      "spectral_radius": 1.01611,
      "phase_coherence": 0.07308,
      "is_periodic_attractor": true,
      "agency_surprise": 0.75755,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "1.0070+0.0629j",
      "spectral_radius": 1.00896,
      "phase_coherence": 0.06239,
      "is_periodic_attractor": true,
      "agency_surprise": 0.75583,
      "aperture_f_stop": 1.4
    }
  ],
  "mean_agency_surprise": 0.94885,
  "mean_spectral_radius": 1.04009,
  "qutrit_total_reward": 2.71895,
  "mean_harmonic_consonance": 0.66043,
  "hypotheses": [
    {
      "action": 6,
      "data": null,
      "hold_steps": 5,
      "reasoning": "Probing least-used candidate ACTION6",
      "trigger": "initial",
      "prompt": null
    },
    {
      "action": 6,
      "data": null,
      "hold_steps": 5,
      "reasoning": "Probing least-used candidate ACTION6",
      "trigger": "limit_cycle",
      "prompt": null
    }
  ],
  "fatal_signatures": [],
  "elapsed_sec": 0.822,
  "errors": []
}
```
