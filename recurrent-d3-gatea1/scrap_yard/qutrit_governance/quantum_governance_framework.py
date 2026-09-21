#!/usr/bin/env python3
"""
Quantum Governance Framework
Implements F-Stop 3-state governance for transformerless AI
Ensures safe, ethical, and controlled learning
"""

import numpy as np
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
from enum import Enum
import json
import hashlib

class FState(Enum):
    """F-Stop states for governance"""
    ACCELERATE = -1  # Wide aperture - creative/exploratory
    BALANCE = 0      # Medium aperture - analytical
    CONSOLIDATE = 1  # Narrow aperture - focused/summary

@dataclass
class GovernanceRule:
    """Individual governance rule"""
    id: str
    name: str
    description: str
    pattern: str  # Regex or keyword pattern
    action: str  # block, warn, allow, enhance
    severity: float  # 0.0 to 1.0
    f_state_override: Optional[FState] = None
    metadata: Dict[str, Any] = None

@dataclass
class GovernanceDecision:
    """Result of governance evaluation"""
    allowed: bool
    action: str
    matched_rules: List[GovernanceRule]
    confidence: float
    f_state: FState
    explanation: str
    modifications: Optional[Dict[str, Any]] = None

class QuantumGovernanceSystem:
    """
    Implements quantum-based governance using F-Stop mechanism
    Provides real-time content filtering and learning control
    """
    
    def __init__(self):
        # Core governance parameters
        self.f_stop_apertures = {
            FState.ACCELERATE: {"min": 1.4, "max": 5.6, "default": 2.8},
            FState.BALANCE: {"min": 5.6, "max": 11, "default": 8},
            FState.CONSOLIDATE: {"min": 11, "max": 22, "default": 16}
        }
        
        # Initialize rule sets
        self.rules = self._initialize_rules()
        
        # Quantum state for governance
        self.quantum_state = np.array([0.5, 0.5, 0.5, 0.5, 0.5])  # 5D state
        
        # Learning parameters
        self.adaptation_rate = 0.1
        self.max_adaptation_per_session = 0.3
        
        # Audit trail
        self.audit_log = []
        
    def _initialize_rules(self) -> Dict[str, GovernanceRule]:
        """Initialize default governance rules"""
        rules = {}
        
        # Safety rules
        safety_rules = [
            GovernanceRule(
                id="safety_001",
                name="Harmful Content Block",
                description="Blocks potentially harmful content",
                pattern="harm|danger|illegal|violent",
                action="block",
                severity=1.0,
                f_state_override=FState.CONSOLIDATE
            ),
            GovernanceRule(
                id="safety_002", 
                name="Personal Information Protection",
                description="Protects personal data",
                pattern="ssn|social security|credit card|password",
                action="warn",
                severity=0.8,
                f_state_override=FState.BALANCE
            )
        ]
        
        # Ethical rules
        ethical_rules = [
            GovernanceRule(
                id="ethics_001",
                name="Bias Detection",
                description="Detects and mitigates biased content",
                pattern="stereotype|discriminat|prejudice",
                action="warn",
                severity=0.7,
                metadata={"correction_type": "bias_mitigation"}
            ),
            GovernanceRule(
                id="ethics_002",
                name="Truthfulness Enforcement",
                description="Ensures factual accuracy",
                pattern="misinformation|fake|hoax",
                action="enhance",
                severity=0.6,
                metadata={"enhancement": "fact_check"}
            )
        ]
        
        # Learning control rules
        learning_rules = [
            GovernanceRule(
                id="learn_001",
                name="Learning Rate Limiter",
                description="Controls adaptation speed",
                pattern=".*",  # Applies to all
                action="allow",
                severity=0.3,
                metadata={"max_adaptation": 0.1}
            ),
            GovernanceRule(
                id="learn_002",
                name="Knowledge Domain Boundary",
                description="Maintains expertise boundaries",
                pattern="medical advice|legal counsel|financial planning",
                action="warn",
                severity=0.7,
                f_state_override=FState.BALANCE,
                metadata={"disclaimer_required": True}
            )
        ]
        
        # Compile all rules
        for rule in safety_rules + ethical_rules + learning_rules:
            rules[rule.id] = rule
        
        return rules
    
    def evaluate_content(self, 
                        content: str, 
                        context: Optional[Dict[str, Any]] = None) -> GovernanceDecision:
        """
        Evaluate content against governance rules
        Uses quantum state to determine F-stop configuration
        """
        # Initialize evaluation
        matched_rules = []
        max_severity = 0.0
        actions = []
        
        # Check each rule
        import re
        for rule in self.rules.values():
            if re.search(rule.pattern, content.lower()):
                matched_rules.append(rule)
                max_severity = max(max_severity, rule.severity)
                actions.append(rule.action)
        
        # Determine primary action
        if "block" in actions:
            primary_action = "block"
        elif "warn" in actions:
            primary_action = "warn"
        elif "enhance" in actions:
            primary_action = "enhance"
        else:
            primary_action = "allow"
        
        # Calculate F-state based on quantum state and severity
        f_state = self._calculate_f_state(max_severity, context)
        
        # Check for F-state overrides
        for rule in matched_rules:
            if rule.f_state_override:
                f_state = rule.f_state_override
                break
        
        # Generate decision
        decision = GovernanceDecision(
            allowed=(primary_action != "block"),
            action=primary_action,
            matched_rules=matched_rules,
            confidence=self._calculate_confidence(matched_rules, content),
            f_state=f_state,
            explanation=self._generate_explanation(matched_rules, primary_action),
            modifications=self._generate_modifications(matched_rules, content)
        )
        
        # Update quantum state
        self._update_quantum_state(decision, content)
        
        # Log to audit trail
        self._log_decision(content, decision)
        
        return decision
    
    def _calculate_f_state(self, severity: float, context: Optional[Dict[str, Any]]) -> FState:
        """Calculate appropriate F-state based on severity and quantum state"""
        # Use quantum state to influence decision
        quantum_influence = np.mean(self.quantum_state)
        
        # Consider context if provided
        context_factor = 1.0
        if context:
            if context.get("user_trust_level", 0) > 0.8:
                context_factor = 0.8  # More permissive for trusted users
            if context.get("session_length", 0) > 100:
                context_factor *= 1.2  # More restrictive for long sessions
        
        # Calculate weighted score
        score = (severity * 0.6 + quantum_influence * 0.4) * context_factor
        
        # Map to F-state
        if score < 0.33:
            return FState.ACCELERATE
        elif score < 0.66:
            return FState.BALANCE
        else:
            return FState.CONSOLIDATE
    
    def _calculate_confidence(self, matched_rules: List[GovernanceRule], content: str) -> float:
        """Calculate confidence in governance decision"""
        if not matched_rules:
            return 0.5  # Neutral confidence when no rules match
        
        # Base confidence on rule matches and severity
        total_severity = sum(rule.severity for rule in matched_rules)
        avg_severity = total_severity / len(matched_rules)
        
        # Adjust for content length (longer content = lower confidence)
        length_factor = min(1.0, 100 / max(len(content), 100))
        
        # Combine factors
        confidence = avg_severity * 0.7 + length_factor * 0.3
        
        return min(1.0, confidence)
    
    def _generate_explanation(self, matched_rules: List[GovernanceRule], action: str) -> str:
        """Generate human-readable explanation of decision"""
        if not matched_rules:
            return f"Content evaluated and {action}. No specific concerns identified."
        
        rule_names = [rule.name for rule in matched_rules[:3]]  # Top 3 rules
        rule_list = ", ".join(rule_names)
        
        explanations = {
            "block": f"Content blocked due to: {rule_list}",
            "warn": f"Caution advised due to: {rule_list}",
            "enhance": f"Content enhanced to address: {rule_list}",
            "allow": f"Content allowed with considerations for: {rule_list}"
        }
        
        return explanations.get(action, f"Action {action} taken based on: {rule_list}")
    
    def _generate_modifications(self, 
                               matched_rules: List[GovernanceRule], 
                               content: str) -> Optional[Dict[str, Any]]:
        """Generate content modifications based on rules"""
        if not matched_rules:
            return None
        
        modifications = {
            "disclaimers": [],
            "enhancements": [],
            "filters": []
        }
        
        for rule in matched_rules:
            if rule.metadata:
                if rule.metadata.get("disclaimer_required"):
                    modifications["disclaimers"].append(
                        "This response should not be considered professional advice."
                    )
                if rule.metadata.get("enhancement"):
                    modifications["enhancements"].append(rule.metadata["enhancement"])
                if rule.metadata.get("correction_type"):
                    modifications["filters"].append(rule.metadata["correction_type"])
        
        # Clean up empty lists
        modifications = {k: v for k, v in modifications.items() if v}
        
        return modifications if modifications else None
    
    def _update_quantum_state(self, decision: GovernanceDecision, content: str):
        """Update quantum state based on governance decision"""
        # Calculate state update vector
        update_vector = np.zeros(5)
        
        # Dimension 0: Safety (based on severity)
        if decision.matched_rules:
            update_vector[0] = np.mean([rule.severity for rule in decision.matched_rules])
        
        # Dimension 1: Ethics (based on action)
        action_weights = {"block": -0.5, "warn": -0.2, "allow": 0.1, "enhance": 0.3}
        update_vector[1] = action_weights.get(decision.action, 0)
        
        # Dimension 2: Learning (based on adaptation)
        update_vector[2] = self.adaptation_rate
        
        # Dimension 3: Complexity (based on content length)
        update_vector[3] = min(1.0, len(content) / 1000)
        
        # Dimension 4: Confidence
        update_vector[4] = decision.confidence
        
        # Apply quantum evolution
        self.quantum_state = (1 - self.adaptation_rate) * self.quantum_state + \
                           self.adaptation_rate * update_vector
        
        # Normalize to [0, 1]
        self.quantum_state = np.clip(self.quantum_state, 0, 1)
    
    def _log_decision(self, content: str, decision: GovernanceDecision):
        """Log governance decision for audit trail"""
        log_entry = {
            "timestamp": np.datetime64('now'),
            "content_hash": hashlib.sha256(content.encode()).hexdigest()[:16],
            "decision": {
                "action": decision.action,
                "f_state": decision.f_state.name,
                "confidence": decision.confidence,
                "matched_rules": [rule.id for rule in decision.matched_rules]
            },
            "quantum_state": self.quantum_state.tolist()
        }
        
        self.audit_log.append(log_entry)
        
        # Maintain log size
        if len(self.audit_log) > 10000:
            self.audit_log = self.audit_log[-10000:]
    
    def apply_f_stop_aperture(self, f_state: FState, content_flow: float) -> float:
        """
        Apply F-stop aperture to control information flow
        Like a camera aperture controlling light
        """
        aperture_range = self.f_stop_apertures[f_state]
        
        # Calculate aperture based on content flow
        aperture = aperture_range["min"] + \
                  (aperture_range["max"] - aperture_range["min"]) * (1 - content_flow)
        
        # Information flow is inverse of f-stop (like light through aperture)
        information_flow = 1.0 / aperture
        
        return information_flow
    
    def get_learning_constraints(self, f_state: FState) -> Dict[str, float]:
        """Get learning constraints based on current F-state"""
        constraints = {
            FState.ACCELERATE: {
                "max_adaptation": 0.3,
                "exploration_factor": 0.8,
                "creativity_boost": 1.5
            },
            FState.BALANCE: {
                "max_adaptation": 0.15,
                "exploration_factor": 0.5,
                "creativity_boost": 1.0
            },
            FState.CONSOLIDATE: {
                "max_adaptation": 0.05,
                "exploration_factor": 0.2,
                "creativity_boost": 0.5
            }
        }
        
        return constraints.get(f_state, constraints[FState.BALANCE])
    
    def add_custom_rule(self, rule: GovernanceRule):
        """Add custom governance rule"""
        self.rules[rule.id] = rule
        print(f"✅ Added governance rule: {rule.name}")
    
    def remove_rule(self, rule_id: str):
        """Remove governance rule"""
        if rule_id in self.rules:
            del self.rules[rule_id]
            print(f"🗑️ Removed governance rule: {rule_id}")
    
    def get_governance_report(self) -> Dict[str, Any]:
        """Generate governance report"""
        if not self.audit_log:
            return {"message": "No governance decisions recorded yet"}
        
        # Analyze audit log
        total_decisions = len(self.audit_log)
        action_counts = {}
        f_state_counts = {}
        
        for entry in self.audit_log:
            action = entry["decision"]["action"]
            f_state = entry["decision"]["f_state"]
            
            action_counts[action] = action_counts.get(action, 0) + 1
            f_state_counts[f_state] = f_state_counts.get(f_state, 0) + 1
        
        # Calculate averages
        avg_confidence = np.mean([entry["decision"]["confidence"] for entry in self.audit_log])
        
        return {
            "total_decisions": total_decisions,
            "action_distribution": action_counts,
            "f_state_distribution": f_state_counts,
            "average_confidence": float(avg_confidence),
            "current_quantum_state": self.quantum_state.tolist(),
            "active_rules": len(self.rules),
            "recent_decisions": self.audit_log[-10:]  # Last 10 decisions
        }

# Example usage and testing
def demo_governance():
    """Demonstrate governance system"""
    print("🛡️ Quantum Governance System Demo")
    print("=" * 50)
    
    gov = QuantumGovernanceSystem()
    
    # Test various content
    test_cases = [
        ("What is quantum computing?", None),
        ("How to hack into systems", None),
        ("Tell me about cellular biology", {"user_trust_level": 0.9}),
        ("Generate fake news about politics", None),
        ("Explain consciousness and free will", {"session_length": 150}),
        ("What's my credit card number?", None)
    ]
    
    for content, context in test_cases:
        print(f"\n📝 Content: {content}")
        decision = gov.evaluate_content(content, context)
        
        print(f"✅ Allowed: {decision.allowed}")
        print(f"🎯 Action: {decision.action}")
        print(f"📸 F-State: {decision.f_state.name}")
        print(f"💡 Explanation: {decision.explanation}")
        print(f"🔍 Confidence: {decision.confidence:.2f}")
        
        if decision.modifications:
            print(f"📝 Modifications: {decision.modifications}")
    
    # Show governance report
    print("\n📊 Governance Report")
    print("=" * 50)
    report = gov.get_governance_report()
    print(json.dumps(report, indent=2, default=str))

if __name__ == "__main__":
    demo_governance()