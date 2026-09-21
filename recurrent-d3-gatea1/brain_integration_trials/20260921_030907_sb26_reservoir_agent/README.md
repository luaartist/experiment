# Trial 20260921_030907 — sb26 offline reservoir agent

Real arc_agi/arcengine loop. 64x64 int8 frames -> 729-d drive -> leaky reservoir (beta=0.35, gain=0.6, leak=0.35).

```json
{
  "game": "sb26",
  "actions_taken": 20,
  "final_state": "NOT_FINISHED",
  "levels_completed": 0,
  "win_levels": 8,
  "success_proxy": 0.0,
  "total_reward": 0.0,
  "mean_waveform": 0.2675,
  "mean_phase_velocity": 0.00194,
  "escape_count": 0,
  "orphan_count": 18,
  "sieve_count": 0,
  "hypothesis_count": 2,
  "semantic_card_count": 2,
  "semantic_cards": [
    {
      "game": "sb26",
      "step": 0,
      "somatic_state": "STATE_TRANSITION",
      "phase_velocity": 0.0,
      "recent_actions": [],
      "fatal_signatures_blocked": [],
      "high_variance_orphan": null,
      "available_actions": [
        5,
        6,
        7
      ],
      "trigger": "initial"
    },
    {
      "game": "sb26",
      "step": 6,
      "somatic_state": "STATE_TRANSITION",
      "phase_velocity": 0.00498241992325088,
      "recent_actions": [
        5,
        5,
        5,
        5,
        6
      ],
      "fatal_signatures_blocked": [],
      "high_variance_orphan": {
        "x": 20,
        "y": 27,
        "score": 0.7471886277198792,
        "variance": 1.0,
        "correlation": 0.25281137228012085,
        "entropy_proxy": 1.0
      },
      "available_actions": [
        5,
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
      "agency_surprise": 1.42894,
      "aperture_f_stop": 5.6
    },
    {
      "dominant_eigenvalue": "1.0000+0.0000j",
      "spectral_radius": 1.0,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 1.22314,
      "aperture_f_stop": 5.6
    },
    {
      "dominant_eigenvalue": "1.0047+0.0000j",
      "spectral_radius": 1.00469,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 1.06349,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9921+0.0000j",
      "spectral_radius": 0.99212,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.94196,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9476+0.0000j",
      "spectral_radius": 0.94758,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.84985,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.3420+0.0000j",
      "spectral_radius": 1.342,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.77488,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9495+0.0580j",
      "spectral_radius": 0.95122,
      "phase_coherence": 0.06096,
      "is_periodic_attractor": true,
      "agency_surprise": 0.72299,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "0.9369+0.0141j",
      "spectral_radius": 0.93698,
      "phase_coherence": 0.01506,
      "is_periodic_attractor": false,
      "agency_surprise": 0.68333,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9664+0.0000j",
      "spectral_radius": 0.96641,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.65358,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9744+0.0000j",
      "spectral_radius": 0.97442,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.63125,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9794+0.0000j",
      "spectral_radius": 0.97939,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.61449,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9833+0.0000j",
      "spectral_radius": 0.9833,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.60191,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9867+0.0000j",
      "spectral_radius": 0.98672,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.59246,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9899+0.0000j",
      "spectral_radius": 0.98985,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.58535,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9927+0.0000j",
      "spectral_radius": 0.99275,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.58001,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0103+0.0000j",
      "spectral_radius": 1.01027,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.576,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9930+0.0000j",
      "spectral_radius": 0.99303,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.57297,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9992+0.0000j",
      "spectral_radius": 0.99919,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.5707,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0012+0.0000j",
      "spectral_radius": 1.00118,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.56898,
      "aperture_f_stop": 22.0
    }
  ],
  "mean_agency_surprise": 0.71181,
  "mean_spectral_radius": 1.00255,
  "qutrit_total_reward": 1.49497,
  "mean_harmonic_consonance": 0.96854,
  "hypotheses": [
    {
      "action": 5,
      "data": null,
      "hold_steps": 5,
      "reasoning": "Probing least-used candidate ACTION5",
      "trigger": "initial",
      "prompt": null
    },
    {
      "action": 6,
      "data": {
        "x": 20,
        "y": 27
      },
      "hold_steps": 17,
      "reasoning": "Targeting orphan (20, 27) score=0.747",
      "trigger": "limit_cycle",
      "prompt": null
    }
  ],
  "fatal_signatures": [],
  "elapsed_sec": 1.887,
  "errors": []
}
```
