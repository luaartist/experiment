"""
Elite Stagger Cache - MUTAGEN-style persistence across runs.

Saves elite pool to JSON so knowledge accumulates across Python process restarts.
"""
import json
import os
import time
from typing import List, Dict, Optional

CACHE_FILE = os.path.join(os.path.dirname(__file__), '.elite_cache.json')


def load_elite_pool() -> tuple:
    """
    Load elite pool from disk cache.

    Returns:
        (elite_staggers: list, elite_threshold: float or None)
    """
    if not os.path.exists(CACHE_FILE):
        return [], None

    try:
        with open(CACHE_FILE, 'r') as f:
            data = json.load(f)

        elite_staggers = data.get('elite_staggers', [])
        elite_threshold = data.get('elite_threshold', None)

        print(f"  [CACHE] Loaded {len(elite_staggers)} elite patterns from disk")
        return elite_staggers, elite_threshold

    except (json.JSONDecodeError, IOError) as e:
        print(f"  [CACHE] Warning: Could not load cache ({e}), starting fresh")
        return [], None


def save_elite_pool(elite_staggers: List[Dict], elite_threshold: Optional[float]) -> bool:
    """
    Save elite pool to disk cache.

    Args:
        elite_staggers: List of {stagger, bundle_count, run_id, timestamp, vote_weight}
        elite_threshold: Current threshold for elite membership

    Returns:
        True if saved successfully
    """
    try:
        data = {
            'elite_staggers': elite_staggers,
            'elite_threshold': elite_threshold,
            'saved_at': time.time(),
            'version': 1
        }

        with open(CACHE_FILE, 'w') as f:
            json.dump(data, f, indent=2)

        return True

    except IOError as e:
        print(f"  [CACHE] Warning: Could not save cache ({e})")
        return False


def clear_cache() -> bool:
    """Clear the elite cache file."""
    if os.path.exists(CACHE_FILE):
        os.remove(CACHE_FILE)
        print("  [CACHE] Cleared elite cache")
        return True
    return False


def get_cache_stats() -> Dict:
    """Get statistics about the cache."""
    if not os.path.exists(CACHE_FILE):
        return {'exists': False}

    try:
        with open(CACHE_FILE, 'r') as f:
            data = json.load(f)

        return {
            'exists': True,
            'count': len(data.get('elite_staggers', [])),
            'threshold': data.get('elite_threshold'),
            'saved_at': data.get('saved_at'),
            'file_size': os.path.getsize(CACHE_FILE)
        }
    except:
        return {'exists': True, 'error': 'Could not read cache'}


class EliteCacheManager:
    """
    Manager class that wraps elite pool with automatic persistence.

    Use this instead of raw list to get automatic save/load.
    """

    def __init__(self, max_pool_size: int = 20, auto_save: bool = True):
        self.max_pool_size = max_pool_size
        self.auto_save = auto_save

        # Load from disk on init
        self.elite_staggers, self.elite_threshold = load_elite_pool()
        self.run_counter = len(set(e.get('run_id', 0) for e in self.elite_staggers))

    def add(self, stagger: list, bundle_count: int, run_id: int = None) -> bool:
        """
        Add a stagger to elite pool if it meets threshold.

        Returns True if added, False if rejected or duplicate.
        """
        import time

        # Set threshold on first good result (5% tolerance)
        if self.elite_threshold is None:
            self.elite_threshold = bundle_count * 1.05
            print(f"  [ELITE] Threshold set: {self.elite_threshold:.1f} bundles")

        # Only add if meets threshold
        if bundle_count > self.elite_threshold:
            return False

        entry = {
            'stagger': list(stagger),
            'bundle_count': bundle_count,
            'run_id': run_id if run_id is not None else self.run_counter,
            'timestamp': time.time(),
            'vote_weight': 1.0 / bundle_count if bundle_count > 0 else 0
        }

        # Check for duplicates
        for existing in self.elite_staggers:
            if existing['stagger'] == entry['stagger']:
                if bundle_count < existing['bundle_count']:
                    existing.update(entry)
                    if self.auto_save:
                        save_elite_pool(self.elite_staggers, self.elite_threshold)
                return False

        self.elite_staggers.append(entry)
        print(f"  [ELITE] Added: {stagger} -> {bundle_count} bundles (pool: {len(self.elite_staggers)})")

        # Prune if over limit
        if len(self.elite_staggers) > self.max_pool_size:
            self.elite_staggers.sort(key=lambda x: x['bundle_count'])
            self.elite_staggers = self.elite_staggers[:self.max_pool_size]

        # Tighten threshold if we have enough data
        if len(self.elite_staggers) >= 5:
            self.elite_staggers.sort(key=lambda x: x['bundle_count'])
            top5_avg = sum(e['bundle_count'] for e in self.elite_staggers[:5]) / 5
            new_threshold = top5_avg * 1.05
            if new_threshold < self.elite_threshold:
                self.elite_threshold = new_threshold

        # Auto-save
        if self.auto_save:
            save_elite_pool(self.elite_staggers, self.elite_threshold)

        return True

    def get_patterns(self) -> List[list]:
        """Get all stagger patterns in the pool."""
        return [e['stagger'] for e in self.elite_staggers]

    def get_best(self) -> Optional[list]:
        """Get the best stagger pattern."""
        if not self.elite_staggers:
            return None
        self.elite_staggers.sort(key=lambda x: x['bundle_count'])
        return self.elite_staggers[0]['stagger']

    def increment_run(self):
        """Increment run counter for tracking."""
        self.run_counter += 1

    def save(self):
        """Force save to disk."""
        save_elite_pool(self.elite_staggers, self.elite_threshold)

    def __len__(self):
        return len(self.elite_staggers)

    def __repr__(self):
        return f"EliteCacheManager({len(self)} patterns, threshold={self.elite_threshold})"
