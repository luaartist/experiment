#!/usr/bin/env python3
"""
Symbolic Governance for Function Registry Persistence

This module implements symbolic governance for data security in the DynoFlux
function registry. It uses protocol-based decision making and dimensional
constraints to ensure data integrity and security.

The symbolic governance system provides:
1. Access Control: Protocol-based decision making for data access
2. Integrity Verification: Dimensional constraints for data integrity
3. Security Policies: Rule-based security policies for data protection
4. Audit Logging: Comprehensive logging of data access and modifications
"""

import os
import sys
import time
import json
import logging
import hashlib
import numpy as np
from typing import Dict, Any, List, Optional, Tuple, Union, Callable
from datetime import datetime
import uuid
import base64
import hmac
import threading
import re

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("symbolic_governance.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("SymbolicGovernance")

class SymbolicGovernance:
    """
    Symbolic governance for data security.
    
    This class implements protocol-based decision making and dimensional
    constraints to ensure data integrity and security in the function registry.
    """
    
    def __init__(self, dimensions: int = 5, security_level: str = "medium",
                 audit_logging: bool = True):
        """
        Initialize the symbolic governance system.
        
        Args:
            dimensions: Number of dimensions for constraints
            security_level: Security level (low, medium, high)
            audit_logging: Whether to enable audit logging
        """
        self.dimensions = dimensions
        self.security_level = security_level
        self.audit_logging = audit_logging
        
        # Security key
        self.security_key = os.urandom(32)
        
        # Access control lists
        self.access_control = {
            "read": set(),
            "write": set(),
            "execute": set(),
            "admin": set()
        }
        
        # Security policies
        self.security_policies = self._create_security_policies()
        
        # Dimensional constraints
        self.dimensional_constraints = self._create_dimensional_constraints()
        
        # Audit log
        self.audit_log = []
        self.audit_log_lock = threading.RLock()
        
        # Statistics
        self.stats = {
            "access_checks": 0,
            "access_granted": 0,
            "access_denied": 0,
            "integrity_checks": 0,
            "integrity_violations": 0,
            "policy_violations": 0
        }
        
        logger.info(f"Initialized symbolic governance with {dimensions} dimensions "
                   f"and {security_level} security level")
    
    def _create_security_policies(self) -> Dict[str, Dict[str, Any]]:
        """
        Create security policies based on security level.
        
        Returns:
            Dictionary of security policies
        """
        policies = {
            "data_access": {
                "require_authentication": True,
                "require_authorization": True,
                "max_failed_attempts": 5,
                "lockout_duration": 300  # 5 minutes
            },
            "data_integrity": {
                "verify_checksums": True,
                "verify_dimensional_constraints": True,
                "integrity_check_frequency": 10  # Check every 10 operations
            },
            "data_encryption": {
                "encrypt_sensitive_data": True,
                "encryption_algorithm": "AES-256",
                "key_rotation_frequency": 86400  # 24 hours
            }
        }
        
        # Adjust policies based on security level
        if self.security_level == "low":
            policies["data_access"]["max_failed_attempts"] = 10
            policies["data_access"]["lockout_duration"] = 60
            policies["data_integrity"]["integrity_check_frequency"] = 100
            policies["data_encryption"]["encrypt_sensitive_data"] = False
        elif self.security_level == "high":
            policies["data_access"]["max_failed_attempts"] = 3
            policies["data_access"]["lockout_duration"] = 900
            policies["data_integrity"]["integrity_check_frequency"] = 1
            policies["data_encryption"]["key_rotation_frequency"] = 3600
        
        return policies
    
    def _create_dimensional_constraints(self) -> List[Callable[[np.ndarray], bool]]:
        """
        Create dimensional constraints for data integrity.
        
        Returns:
            List of constraint functions
        """
        constraints = []
        
        # Constraint 1: Sum of dimensions should be within bounds
        def sum_constraint(values: np.ndarray) -> bool:
            return -self.dimensions <= np.sum(values) <= self.dimensions
        
        # Constraint 2: No single dimension should exceed bounds
        def bound_constraint(values: np.ndarray) -> bool:
            return np.all(np.abs(values) <= 1.0)
        
        # Constraint 3: Variance should be within bounds
        def variance_constraint(values: np.ndarray) -> bool:
            return 0.0 <= np.var(values) <= 1.0
        
        # Constraint 4: At least one dimension should be positive
        def positive_constraint(values: np.ndarray) -> bool:
            return np.any(values > 0.0)
        
        # Constraint 5: At least one dimension should be negative
        def negative_constraint(values: np.ndarray) -> bool:
            return np.any(values < 0.0)
        
        # Add constraints based on security level
        constraints.append(sum_constraint)
        constraints.append(bound_constraint)
        
        if self.security_level in ["medium", "high"]:
            constraints.append(variance_constraint)
        
        if self.security_level == "high":
            constraints.append(positive_constraint)
            constraints.append(negative_constraint)
        
        return constraints
    
    def _check_dimensional_constraints(self, values: np.ndarray) -> bool:
        """
        Check if values satisfy dimensional constraints.
        
        Args:
            values: Values to check
        
        Returns:
            True if constraints are satisfied, False otherwise
        """
        # Ensure values has the right dimensions
        if len(values) != self.dimensions:
            return False
        
        # Check each constraint
        for constraint in self.dimensional_constraints:
            if not constraint(values):
                return False
        
        return True
    
    def _generate_hmac(self, data: bytes) -> str:
        """
        Generate HMAC for data.
        
        Args:
            data: Data to generate HMAC for
        
        Returns:
            HMAC as string
        """
        h = hmac.new(self.security_key, data, hashlib.sha256)
        return h.hexdigest()
    
    def _verify_hmac(self, data: bytes, hmac_value: str) -> bool:
        """
        Verify HMAC for data.
        
        Args:
            data: Data to verify HMAC for
            hmac_value: HMAC to verify
        
        Returns:
            True if HMAC is valid, False otherwise
        """
        calculated_hmac = self._generate_hmac(data)
        return hmac.compare_digest(calculated_hmac, hmac_value)
    
    def _log_audit_event(self, event_type: str, details: Dict[str, Any]) -> None:
        """
        Log an audit event.
        
        Args:
            event_type: Type of event
            details: Event details
        """
        if not self.audit_logging:
            return
        
        with self.audit_log_lock:
            event = {
                "event_id": str(uuid.uuid4()),
                "event_type": event_type,
                "timestamp": datetime.now().isoformat(),
                "details": details
            }
            
            self.audit_log.append(event)
            
            # Limit audit log size
            max_log_size = 1000
            if len(self.audit_log) > max_log_size:
                self.audit_log = self.audit_log[-max_log_size:]
    
    def add_access_control(self, entity_id: str, permission: str) -> bool:
        """
        Add an access control entry.
        
        Args:
            entity_id: Entity ID to add
            permission: Permission to grant (read, write, execute, admin)
        
        Returns:
            True if successful, False otherwise
        """
        if permission not in self.access_control:
            logger.warning(f"Invalid permission: {permission}")
            return False
        
        self.access_control[permission].add(entity_id)
        
        # Log audit event
        self._log_audit_event("access_control_added", {
            "entity_id": entity_id,
            "permission": permission
        })
        
        logger.info(f"Added {permission} permission for {entity_id}")
        return True
    
    def remove_access_control(self, entity_id: str, permission: str) -> bool:
        """
        Remove an access control entry.
        
        Args:
            entity_id: Entity ID to remove
            permission: Permission to revoke (read, write, execute, admin)
        
        Returns:
            True if successful, False otherwise
        """
        if permission not in self.access_control:
            logger.warning(f"Invalid permission: {permission}")
            return False
        
        if entity_id in self.access_control[permission]:
            self.access_control[permission].remove(entity_id)
            
            # Log audit event
            self._log_audit_event("access_control_removed", {
                "entity_id": entity_id,
                "permission": permission
            })
            
            logger.info(f"Removed {permission} permission for {entity_id}")
            return True
        
        return False
    
    def check_access(self, entity_id: str, permission: str) -> bool:
        """
        Check if an entity has a permission.
        
        Args:
            entity_id: Entity ID to check
            permission: Permission to check (read, write, execute, admin)
        
        Returns:
            True if entity has permission, False otherwise
        """
        # Update statistics
        self.stats["access_checks"] += 1
        
        # Admin permission grants all permissions
        if entity_id in self.access_control["admin"]:
            self.stats["access_granted"] += 1
            return True
        
        # Check specific permission
        if permission in self.access_control and entity_id in self.access_control[permission]:
            # Log audit event
            self._log_audit_event("access_granted", {
                "entity_id": entity_id,
                "permission": permission
            })
            
            self.stats["access_granted"] += 1
            return True
        
        # Log audit event
        self._log_audit_event("access_denied", {
            "entity_id": entity_id,
            "permission": permission
        })
        
        self.stats["access_denied"] += 1
        return False
    
    def secure_data(self, data: Any, entity_id: str) -> Dict[str, Any]:
        """
        Secure data with symbolic governance.
        
        Args:
            data: Data to secure
            entity_id: Entity ID securing the data
        
        Returns:
            Dictionary with secured data and metadata
        """
        # Check write permission
        if not self.check_access(entity_id, "write"):
            raise PermissionError(f"Entity {entity_id} does not have write permission")
        
        # Convert data to bytes
        if isinstance(data, str):
            data_bytes = data.encode('utf-8')
        elif isinstance(data, bytes):
            data_bytes = data
        else:
            try:
                data_bytes = json.dumps(data, default=str).encode('utf-8')
            except:
                data_bytes = str(data).encode('utf-8')
        
        # Generate HMAC
        hmac_value = self._generate_hmac(data_bytes)
        
        # Create dimensional representation
        representation = np.zeros(self.dimensions)
        
        # Use HMAC to seed the representation
        for i in range(min(len(hmac_value) // 2, self.dimensions)):
            # Take 2 hex characters (1 byte) and convert to float in [-1, 1]
            byte_val = int(hmac_value[i*2:i*2+2], 16)
            representation[i] = (byte_val / 127.5) - 1.0
        
        # Check dimensional constraints
        if not self._check_dimensional_constraints(representation):
            # Adjust representation to satisfy constraints
            # This is a simplified approach - in a real system, this would be more sophisticated
            representation = np.clip(representation, -1.0, 1.0)
        
        # Create metadata
        metadata = {
            "entity_id": entity_id,
            "hmac": hmac_value,
            "representation": representation.tolist(),
            "timestamp": datetime.now().isoformat(),
            "security_level": self.security_level
        }
        
        # Convert data to base64
        data_b64 = base64.b64encode(data_bytes).decode('utf-8')
        
        # Log audit event
        self._log_audit_event("data_secured", {
            "entity_id": entity_id,
            "data_size": len(data_bytes),
            "timestamp": metadata["timestamp"]
        })
        
        return {
            "data": data_b64,
            "metadata": metadata
        }
    
    def verify_data(self, secured_data: Dict[str, Any], entity_id: str) -> bool:
        """
        Verify secured data.
        
        Args:
            secured_data: Secured data to verify
            entity_id: Entity ID verifying the data
        
        Returns:
            True if data is valid, False otherwise
        """
        # Check read permission
        if not self.check_access(entity_id, "read"):
            raise PermissionError(f"Entity {entity_id} does not have read permission")
        
        # Update statistics
        self.stats["integrity_checks"] += 1
        
        # Extract data and metadata
        data_b64 = secured_data["data"]
        metadata = secured_data["metadata"]
        
        # Convert from base64
        data_bytes = base64.b64decode(data_b64)
        
        # Verify HMAC
        hmac_value = metadata["hmac"]
        if not self._verify_hmac(data_bytes, hmac_value):
            logger.warning(f"HMAC verification failed")
            self.stats["integrity_violations"] += 1
            
            # Log audit event
            self._log_audit_event("integrity_violation", {
                "entity_id": entity_id,
                "violation_type": "hmac_mismatch",
                "timestamp": datetime.now().isoformat()
            })
            
            return False
        
        # Verify dimensional constraints
        representation = np.array(metadata["representation"])
        if not self._check_dimensional_constraints(representation):
            logger.warning(f"Dimensional constraints violated")
            self.stats["integrity_violations"] += 1
            
            # Log audit event
            self._log_audit_event("integrity_violation", {
                "entity_id": entity_id,
                "violation_type": "dimensional_constraints",
                "timestamp": datetime.now().isoformat()
            })
            
            return False
        
        # Log audit event
        self._log_audit_event("data_verified", {
            "entity_id": entity_id,
            "data_size": len(data_bytes),
            "timestamp": datetime.now().isoformat()
        })
        
        return True
    
    def access_data(self, secured_data: Dict[str, Any], entity_id: str) -> Any:
        """
        Access secured data.
        
        Args:
            secured_data: Secured data to access
            entity_id: Entity ID accessing the data
        
        Returns:
            Original data
        """
        # Verify data
        if not self.verify_data(secured_data, entity_id):
            raise ValueError("Data verification failed")
        
        # Extract data
        data_b64 = secured_data["data"]
        
        # Convert from base64
        data_bytes = base64.b64decode(data_b64)
        
        # Try to parse as JSON
        try:
            data = json.loads(data_bytes.decode('utf-8'))
        except:
            # If not JSON, return as string
            try:
                data = data_bytes.decode('utf-8')
            except:
                # If not string, return as bytes
                data = data_bytes
        
        # Log audit event
        self._log_audit_event("data_accessed", {
            "entity_id": entity_id,
            "data_size": len(data_bytes),
            "timestamp": datetime.now().isoformat()
        })
        
        return data
    
    def get_audit_log(self, entity_id: str, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Get audit log entries.
        
        Args:
            entity_id: Entity ID requesting the log
            filters: Optional filters for log entries
        
        Returns:
            List of audit log entries
        """
        # Check admin permission
        if not self.check_access(entity_id, "admin"):
            raise PermissionError(f"Entity {entity_id} does not have admin permission")
        
        # Apply filters
        if filters is None:
            return self.audit_log
        
        filtered_log = []
        for entry in self.audit_log:
            match = True
            
            for key, value in filters.items():
                # Handle nested keys (e.g., "details.entity_id")
                if "." in key:
                    parts = key.split(".")
                    entry_value = entry
                    for part in parts:
                        if part in entry_value:
                            entry_value = entry_value[part]
                        else:
                            match = False
                            break
                    
                    if match and entry_value != value:
                        match = False
                else:
                    if key in entry and entry[key] != value:
                        match = False
            
            if match:
                filtered_log.append(entry)
        
        return filtered_log
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get governance statistics.
        
        Returns:
            Dictionary of statistics
        """
        stats = self.stats.copy()
        
        # Add access control stats
        for permission, entities in self.access_control.items():
            stats[f"{permission}_permissions"] = len(entities)
        
        # Add audit log stats
        stats["audit_log_entries"] = len(self.audit_log)
        
        return stats

# Example usage
if __name__ == "__main__":
    # Create governance system
    governance = SymbolicGovernance(
        dimensions=5,
        security_level="medium",
        audit_logging=True
    )
    
    # Add access control
    entity_id = "user123"
    governance.add_access_control(entity_id, "read")
    governance.add_access_control(entity_id, "write")
    
    admin_id = "admin456"
    governance.add_access_control(admin_id, "admin")
    
    # Test data
    test_data = {
        "function_name": "calculate_pi",
        "parameters": ["precision", "algorithm"],
        "return_type": "float",
        "source_code": "def calculate_pi(precision=10, algorithm='leibniz'):\n    # Implementation\n    return 3.14159",
        "metadata": {
            "author": "DynoFlux",
            "version": "1.0.0",
            "created_at": "2023-01-01T00:00:00Z"
        }
    }
    
    # Secure data
    print("Securing data...")
    secured_data = governance.secure_data(test_data, entity_id)
    print(f"HMAC: {secured_data['metadata']['hmac']}")
    print(f"Dimensional representation: {secured_data['metadata']['representation']}")
    
    # Verify data
    print("\nVerifying data...")
    is_valid = governance.verify_data(secured_data, entity_id)
    print(f"Data is valid: {is_valid}")
    
    # Access data
    print("\nAccessing data...")
    accessed_data = governance.access_data(secured_data, entity_id)
    print(f"Accessed data: {json.dumps(accessed_data, indent=2)}")
    
    # Get audit log
    print("\nAudit log:")
    audit_log = governance.get_audit_log(admin_id)
    for entry in audit_log[-5:]:  # Show last 5 entries
        print(f"  {entry['timestamp']} - {entry['event_type']}")
    
    # Get statistics
    print("\nGovernance statistics:")
    stats = governance.get_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")
