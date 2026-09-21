# Trial 20260921_030859 — ls20 offline reservoir agent

Real arc_agi/arcengine loop. 64x64 int8 frames -> 729-d drive -> leaky reservoir (beta=0.35, gain=0.6, leak=0.35).

```json
{
  "game": "ls20",
  "actions_taken": 20,
  "final_state": "NOT_FINISHED",
  "levels_completed": 0,
  "win_levels": 7,
  "success_proxy": 0.0,
  "total_reward": 0.0,
  "mean_waveform": 0.4266,
  "mean_phase_velocity": 0.35404,
  "escape_count": 0,
  "orphan_count": 18,
  "sieve_count": 0,
  "hypothesis_count": 2,
  "semantic_card_count": 2,
  "semantic_cards": [
    {
      "game": "ls20",
      "step": 0,
      "somatic_state": "STATE_TRANSITION",
      "phase_velocity": 0.0,
      "recent_actions": [],
      "fatal_signatures_blocked": [],
      "high_variance_orphan": null,
      "available_actions": [
        1,
        2,
        3,
        4
      ],
      "trigger": "initial"
    },
    {
      "game": "ls20",
      "step": 6,
      "somatic_state": "STATE_TRANSITION",
      "phase_velocity": 0.0045277022659493404,
      "recent_actions": [
        1,
        1,
        1,
        1,
        3
      ],
      "fatal_signatures_blocked": [],
      "high_variance_orphan": {
        "x": 34,
        "y": 35,
        "score": 0.5272045731544495,
        "variance": 0.5999999642372131,
        "correlation": 0.12132567167282104,
        "entropy_proxy": 0.5999999642372131
      },
      "available_actions": [
        1,
        2,
        3,
        4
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
      "agency_surprise": 1.61021,
      "aperture_f_stop": 5.6
    },
    {
      "dominant_eigenvalue": "1.0000+0.0000j",
      "spectral_radius": 1.0,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 1.4003,
      "aperture_f_stop": 5.6
    },
    {
      "dominant_eigenvalue": "1.2230+0.0000j",
      "spectral_radius": 1.22305,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 1.20449,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.1107+0.0000j",
      "spectral_radius": 1.1107,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 1.07129,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0468+0.0000j",
      "spectral_radius": 1.0468,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.96122,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9972+0.1866j",
      "spectral_radius": 1.01449,
      "phase_coherence": 0.18504,
      "is_periodic_attractor": true,
      "agency_surprise": 0.87715,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "1.0214+0.0000j",
      "spectral_radius": 1.02137,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.84131,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.9874+0.0000j",
      "spectral_radius": 0.98736,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.79097,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "0.8973+0.0394j",
      "spectral_radius": 0.89813,
      "phase_coherence": 0.04388,
      "is_periodic_attractor": false,
      "agency_surprise": 0.78244,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0799+0.0000j",
      "spectral_radius": 1.07992,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.72579,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0901+0.0000j",
      "spectral_radius": 1.09011,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.71335,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0878+0.0000j",
      "spectral_radius": 1.08783,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.70962,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0827+0.0000j",
      "spectral_radius": 1.08275,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.72992,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0595+0.0000j",
      "spectral_radius": 1.05949,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.68527,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0159+0.0640j",
      "spectral_radius": 1.01787,
      "phase_coherence": 0.0629,
      "is_periodic_attractor": true,
      "agency_surprise": 0.66625,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "1.0426+0.0940j",
      "spectral_radius": 1.04688,
      "phase_coherence": 0.08989,
      "is_periodic_attractor": true,
      "agency_surprise": 0.65571,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "0.9998+0.0727j",
      "spectral_radius": 1.00244,
      "phase_coherence": 0.07256,
      "is_periodic_attractor": true,
      "agency_surprise": 0.64693,
      "aperture_f_stop": 1.4
    },
    {
      "dominant_eigenvalue": "0.9942+0.0000j",
      "spectral_radius": 0.99419,
      "phase_coherence": 0.0,
      "is_periodic_attractor": false,
      "agency_surprise": 0.63682,
      "aperture_f_stop": 22.0
    },
    {
      "dominant_eigenvalue": "1.0101+0.0570j",
      "spectral_radius": 1.01168,
      "phase_coherence": 0.05635,
      "is_periodic_attractor": true,
      "agency_surprise": 0.63189,
      "aperture_f_stop": 1.4
    }
  ],
  "mean_agency_surprise": 0.81705,
  "mean_spectral_radius": 1.03875,
  "qutrit_total_reward": 2.91104,
  "mean_harmonic_consonance": 0.71752,
  "hypotheses": [
    {
      "action": 1,
      "data": null,
      "hold_steps": 5,
      "reasoning": "Probing least-used candidate ACTION1",
      "trigger": "initial",
      "prompt": null
    },
    {
      "action": 2,
      "data": null,
      "hold_steps": 5,
      "reasoning": "Probing least-used candidate ACTION2",
      "trigger": "limit_cycle",
      "prompt": null
    }
  ],
  "fatal_signatures": [],
  "elapsed_sec": 1.375,
  "errors": []
}
```
