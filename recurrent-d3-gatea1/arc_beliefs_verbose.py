"""
Verbose belief system patches for arc_beliefs.py

Adds detailed logging of:
- Every hypothesis proposal with full context
- Every verification step with predicted vs observed delta
- Every contradiction with corrective action
- Belief state transitions with timestamps
"""
import logging
from datetime import datetime

logger = logging.getLogger('arc_beliefs')


def verbose_propose(ledger, hid, prediction, step, text=""):
    """Extended proposal logging."""
    item = ledger.propose(hid, prediction, step, text)
    logger.info(f"[STEP {step}] HYPOTHESIS PROPOSED: {hid}")
    logger.info(f"  Text: {text[:200]}")
    if prediction:
        logger.info(f"  Prediction kind: {prediction.get('kind')}")
        logger.info(f"  Prediction cells: {prediction.get('cells', [])}")
        logger.info(f"  Prediction coords: {[(c[0],c[1]) for c in (prediction.get('cells') or [])]}")
    logger.info(f"  Status: {item['status']}")
    return item


def verbose_verify(ledger, hid, verdict, delta, step):
    """Extended verification logging with predicted vs observed comparison."""
    item = ledger.items.get(hid)
    if item is None:
        logger.warning(f"[STEP {step}] VERIFY FAILED: {hid} not in ledger")
        return "unregistered"
    
    pred_cells = [(c[0], c[1]) for c in (item.get('prediction',{}).get('cells') or [])]
    obs_cells = [(c[0], c[1]) for c in (delta or {}).get('cells', [])]
    
    logger.info(f"[STEP {step}] HYPOTHESIS VERIFIED: {hid}")
    logger.info(f"  Verdict: {verdict}")
    logger.info(f"  Predicted cells ({len(pred_cells)}): {pred_cells[:10]}")
    logger.info(f"  Observed delta cells ({len(obs_cells)}): {obs_cells[:10]}")
    logger.info(f"  Changed: {delta.get('changed') if delta else 'N/A'}")
    logger.info(f"  N cells changed: {delta.get('n_cells') if delta else 'N/A'}")
    if delta and delta.get('min_distance_from_click') is not None:
        logger.info(f"  Min distance from click: {delta['min_distance_from_click']}")
        logger.info(f"  Max distance from click: {delta['max_distance_from_click']}")
    logger.info(f"  Prior falsifications: {item['times_falsified']}")
    logger.info(f"  New status: {verdict}")
    
    result = ledger.verify(hid, verdict, delta, step)
    logger.info(f"  Verification result: {result}")
    return result


def verbose_correction(ledger, hid, verdict, delta):
    """Extended correction logging."""
    corr = ledger.correction(hid, verdict, delta)
    logger.info(f"[CORRECTION] {corr}")
    if verdict == "contradicted":
        cells = (delta or {}).get('cells', [])[:5]
        logger.info(f"  Contradicted at cells: {cells}")
        logger.info(f"  Suggested new hypothesis ID: {ledger.next_id()}")
    return corr


def verbose_state(ledger):
    """Log full belief state."""
    state = ledger.state()
    logger.info("="*60)
    logger.info("BELIEF STATE SNAPSHOT")
    logger.info(f"  Active hypotheses: {state['active_hypotheses']}")
    logger.info(f"  Falsified hypotheses: {state['falsified_hypotheses']}")
    for hid, info in state['items'].items():
        logger.info(f"  [{hid}] status={info['status']} falsified={info['times_falsified']} pred={info['prediction']} text={info['text'][:80]}")
    logger.info("="*60)
    return state
