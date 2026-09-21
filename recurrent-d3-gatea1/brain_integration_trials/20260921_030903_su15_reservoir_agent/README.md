# Trial 20260921_030903 — su15 offline reservoir agent

Real arc_agi/arcengine loop. 64x64 int8 frames -> 729-d drive -> leaky reservoir (beta=0.35, gain=0.6, leak=0.35).

```json
{
  "game": "su15",
  "actions_taken": 20,
  "final_state": "NOT_FINISHED",
  "levels_completed": 0,
  "win_levels": 9,
  "success_proxy": 0.0,
  "total_reward": 0.0,
  "mean_waveform": 0.2782,
  "mean_phase_velocity": 0.00179,
  "escape_count": 1,
  "orphan_count": 8,
  "sieve_count": 0,
  "hypothesis_count": 3,
  "semantic_card_count": 3,
  "semantic_cards": [
    {
      "game": "su15",
      "step": 0,
      "somatic_state": "STATE_TRANSITION",
      "phase_velocity": 0.0,
      "recent_actions": [],
      "fatal_signatures_blocked": [],
      "high_variance_orphan": null,
      "available_actions": [
        6,
        7
      ],
      "trigger": "initial"
    },
    {
      "game": "su15",
      "step": 6,
      "somatic_state": "STATE_TRANSITION",
      "phase_velocity": 0.0006480642343356102,
      "recent_actions": [
        6,
        6,
        6,
        6,
        6
      ],
      "fatal_signatures_blocked": [],
      "high_variance_orphan": null,
      "available_actions": [
        6,
        7
      ],
      "trigger": "limit_cycle"
    },
    {
      "game": "su15",
      "step": 12,
      "somatic_state": "LIMIT_CYCLE_STUCK",
      "phase_velocity": 0.002968738666091042,
      "recent_actions": [
        7,
        7,
        7,
        7,
        6
      ],
      "fatal_signatures_blocked": [],
      "high_variance_orphan": {
        "x": 62,
        "y": 63,
        "score": 0.7411129474639893,
        "variance": 1.0,
        "correlation": 0.25888705253601074,
        "entropy_proxy": 1.0
      },
      "available_actions": [
        6,
        7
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
      "agency_surprise": 1.47666,
      "aperture_f_stop": 5.6
    },
    {
      "dominant_eigenvalue": "1.0000+0.0000j",
      "spectral_radius": 1.0,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 1.26153,
      "aperture_f_stop": 5.6
    },
    {
      "dominant_eigenvalue": "1.0076+0.0000j",
      "spectral_radius": 1.00755,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 1.09574,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9995+0.0000j",
      "spectral_radius": 0.99945,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.96994,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9995+0.0000j",
      "spectral_radius": 0.99949,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.87481,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9996+0.0000j",
      "spectral_radius": 0.99964,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.80302,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.2578+0.0000j",
      "spectral_radius": 1.25779,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.75142,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.1231+0.0000j",
      "spectral_radius": 1.12311,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.70337,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0173+0.0000j",
      "spectral_radius": 1.01729,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.67194,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9948+0.0962j",
      "spectral_radius": 0.99944,
      "phase_coherence": 0.09645,
      "is_periodic_attractor": true,
      "agency_surprise": 0.6483,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "1.0276+0.1300j",
      "spectral_radius": 1.03581,
      "phase_coherence": 0.12585,
      "is_periodic_attractor": true,
      "agency_surprise": 0.63053,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "1.1094+0.1875j",
      "spectral_radius": 1.12516,
      "phase_coherence": 0.16744,
      "is_periodic_attractor": false,
      "agency_surprise": 0.61943,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.3057+0.0000j",
      "spectral_radius": 1.30566,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.61648,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.1056+0.0870j",
      "spectral_radius": 1.109,
      "phase_coherence": 0.07854,
      "is_periodic_attractor": false,
      "agency_surprise": 0.60857,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0623+0.0907j",
      "spectral_radius": 1.06617,
      "phase_coherence": 0.08517,
      "is_periodic_attractor": false,
      "agency_surprise": 0.60267,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0102+0.0677j",
      "spectral_radius": 1.0125,
      "phase_coherence": 0.06695,
      "is_periodic_attractor": true,
      "agency_surprise": 0.59827,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "0.9698+0.0228j",
      "spectral_radius": 0.97006,
      "phase_coherence": 0.02355,
      "is_periodic_attractor": false,
      "agency_surprise": 0.59497,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0004+0.0000j",
      "spectral_radius": 1.00039,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.59249,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0032+0.0000j",
      "spectral_radius": 1.00318,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.59063,
      "aperture_f_stop": 22.0
    }
  ],
  "mean_agency_surprise": 0.73554,
  "mean_spectral_radius": 1.05158,
  "qutrit_total_reward": 1.52192,
  "mean_harmonic_consonance": 0.96854,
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
      "action": 7,
      "data": null,
      "hold_steps": 5,
      "reasoning": "Probing least-used candidate ACTION7",
      "trigger": "limit_cycle",
      "prompt": null
    },
    {
      "action": 6,
      "data": {
        "x": 62,
        "y": 63
      },
      "hold_steps": 17,
      "reasoning": "Targeting orphan (62, 63) score=0.741",
      "trigger": "limit_cycle",
      "prompt": null
    }
  ],
  "fatal_signatures": [],
  "elapsed_sec": 1.002,
  "errors": []
}
```
