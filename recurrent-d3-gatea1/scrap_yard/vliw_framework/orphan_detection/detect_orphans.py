#!/usr/bin/env python3
"""
Sovereign Prologue Orphan Module Scanner
========================================

Scans the Prologue directory (including imported Quantum Frameworks and 
VLIW Clones) for kernel and module files that aren't documented in the active 
hash registry. It identifies "orphan" logic gates that lack structural locks.

Usage:
    python detect_orphans.py                          # Use defaults
    python detect_orphans.py --generate-report        # Create recovery plan
    python detect_orphans.py --run-undocumented       # Check internal structural locks
"""

import argparse
import json
import subprocess
import sys
import time
import hashlib
from pathlib import Path
from typing import List, Dict, Optional, Set
import re

# Default paths
DEFAULT_PROLOGUE_DIR = Path(__file__).parent.parent.resolve()
DEFAULT_SIGS_FILE = DEFAULT_PROLOGUE_DIR / '001_boot' / 'ACTIVE_HASH_REGISTRY.json'
DEFAULT_MODULES_DIRS = [DEFAULT_PROLOGUE_DIR]

class OrphanScanner:
    def __init__(self,
                 sigs_file: Path = DEFAULT_SIGS_FILE,
                 prologue_dir: Path = DEFAULT_PROLOGUE_DIR):
        self.sigs_file = Path(sigs_file)
        self.prologue_dir = Path(prologue_dir)

        self.documented_files: Set[str] = set()
        self.actual_files: Set[str] = set()
        self.undocumented: List[Path] = []
        self.orphan_details: List[Dict] = []

    def load_documented_files(self) -> Set[str]:
        """Load list of documented files from ACTIVE_HASH_REGISTRY.json."""
        if not self.sigs_file.exists():
            print(f"WARNING: Registry not found: {self.sigs_file} (Will consider all modules orphans)")
            self.documented_files = set(['vessel_pacemaker.py']) # Mock to save the heart
            return self.documented_files

        try:
            with open(self.sigs_file) as f:
                sigs = json.load(f)
            
            documented = set()
            for key, meta in sigs.items():
                file_path = meta.get('file', '')
                if file_path:
                    documented.add(file_path)
            
            self.documented_files = documented
            return documented
        except Exception:
            return set()

    def scan_prologue(self) -> Set[str]:
        """Scan Prologue directories for un-hashed/orphan Python and OpenCL files."""
        actual = set()
        for ext in ('*.py', '*.cl', '*.co', '*.json', '*.wl'):
            for f in self.prologue_dir.rglob(ext):
                # Ignore standard libraries, pycache, or irrelevant folders
                if '__pycache__' not in str(f) and 'venv' not in str(f):
                    actual.add(str(f.relative_to(self.prologue_dir)))

        self.actual_files = actual
        return actual

    def find_undocumented(self) -> List[Path]:
        self.load_documented_files()
        self.scan_prologue()

        undocumented_names = self.actual_files - self.documented_files

        self.undocumented = [
            Path(name)
            for name in sorted(undocumented_names)
        ]
        return self.undocumented

    def analyze_undocumented(self) -> List[Dict]:
        self.orphan_details = []

        for kernel_path in self.undocumented:
            full_path = self.prologue_dir / kernel_path
            if not full_path.exists(): continue
            stat = full_path.stat()

            # Generate Blake2b Hash for structural locking
            try:
                with open(full_path, 'rb') as f:
                    file_hash = hashlib.blake2b(f.read(), digest_size=32).hexdigest()
            except Exception:
                file_hash = "UNREADABLE"

            # Extract category
            category = 'core_prologue'
            if 'quantum' in full_path.parts:
                category = 'quantum_framework'
            elif 'VLIW' in full_path.parts or 'kernel-build' in full_path.parts:
                category = 'vliw_engine'
            elif 'ibm-quantum' in full_path.parts:
                category = 'prototype_q_gate'

            detail = {
                'path': str(full_path),
                'relative_path': str(kernel_path),
                'filename': full_path.name,
                'size_bytes': stat.st_size,
                'modified_date': time.strftime('%Y-%m-%d %H:%M', time.localtime(stat.st_mtime)),
                'blake2b_hash': file_hash,
                'category': category,
                'recommendation': 'investigate',
                'status': 'undocumented'
            }

            self.orphan_details.append(detail)

        return self.orphan_details

    def run_undocumented_kernels(self, timeout: int = 120) -> List[Dict]:
        print("\n" + "=" * 60)
        print("     SCOUTING FOR NATIVE @STRUCTURAL_LOCKS")
        print("=" * 60)

        for i, detail in enumerate(self.orphan_details):
            full_path = Path(detail['path'])
            print(f"\n[{i + 1}/{len(self.orphan_details)}] Scouting: {detail['relative_path']}")

            try:
                if full_path.suffix == '.py':
                    content = full_path.read_text(errors='ignore')
                    if '@structural_lock' in content:
                        detail['recommendation'] = 'locked_but_unregistered'
                        print(f"  Result: Found structural lock decoration. Needs registry entry.")
                    else:
                        detail['recommendation'] = 'unlocked_orphan'
                        print(f"  Result: Missing @structural_lock decoration.")
                else:
                     detail['recommendation'] = 'binary_or_config_unregistered'
                     print(f"  Result: Non-python file. Requires explicit hash registry.")
                
            except Exception as e:
                detail['status'] = 'error'
                detail['error'] = str(e)
                print(f"  ERROR: {e}")

        return self.orphan_details

    def generate_recovery_report(self) -> str:
        report = ["# PROLOGUE ORPHAN DETECTION REPORT\n"]
        report.append(f"**Generated**: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        report.append(f"**Target Directory**: {self.prologue_dir}\n\n")

        report.append(f"- **Documented Active Keys**: {len(self.documented_files)}\n")
        report.append(f"- **Physical Logic Files**: {len(self.actual_files)}\n")
        report.append(f"- **Undocumented Orphans**: {len(self.undocumented)}\n\n")

        if not self.orphan_details:
            report.append("*No undocumented modules found. Prologue is airtight.*\n")
            return '\n'.join(report)

        by_category: Dict[str, List[Dict]] = {}
        for detail in self.orphan_details:
            cat = detail.get('category', 'unknown')
            if cat not in by_category:
                by_category[cat] = []
            by_category[cat].append(detail)

        report.append("## Structural Orphans by Zone\n\n")

        for category, kernels in sorted(by_category.items()):
            report.append(f"### {category.replace('_', ' ').title()}\n\n")

            for detail in kernels:
                report.append(f"#### `{detail['relative_path']}`\n")
                report.append(f"- **Size**: {detail['size_bytes']:,} bytes\n")
                report.append(f"- **Blake2b Hash**: `{detail['blake2b_hash']}`\n")
                report.append(f"- **Lock State**: {detail.get('recommendation', 'unknown')}\n\n")

        # Generate JSON template for quick integration
        report.append("## Registry Integration Template\n\n")
        report.append("Add to `ACTIVE_HASH_REGISTRY.json`:\n\n```json\n")
        
        for detail in self.orphan_details:
            name = detail['filename'].replace('.py', '').replace('.cl', '').replace('.json', '')
            template = {
                'blake2b_signature': detail['blake2b_hash'],
                'file': detail['relative_path'],
                'status': 'verified_active',
                'zone': detail['category']
            }
            report.append(f'"{name}": {json.dumps(template, indent=2)},\n')
        report.append("```\n")
        return '\n'.join(report)

    def print_summary(self):
        print("\n" + "=" * 60)
        print("     PROLOGUE WIRING DISCOVERY SUMMARY")
        print("=" * 60)

        print(f"\nDocumented System Keys: {len(self.documented_files)}")
        print(f"Physical Target Modules: {len(self.actual_files)}")
        print(f"Undocumented Orphans:   {len(self.undocumented)}")

        if self.undocumented:
            print("\n⚠ PROLOGUE HAS UNWIRED ENDPOINTS:")
            # Just print the first 10 so we don't spam the console
            for detail in self.orphan_details[:10]:
                print(f"  - [{detail['category']}] {detail['relative_path']}")
                if detail.get('recommendation'):
                    print(f"    Lock State: {detail['recommendation']}")
            if len(self.undocumented) > 10:
                print(f"  ... and {len(self.undocumented) - 10} more orphans.")
        else:
            print("\n✓ All engine modules are explicitly wired!")

def main():
    parser = argparse.ArgumentParser(description='Prologue Orphan Wiring Detection')
    parser.add_argument('--sigs-file', type=Path, default=DEFAULT_SIGS_FILE, help='Path to ACTIVE_HASH_REGISTRY.json')
    parser.add_argument('--generate-report', action='store_true', help='Generate recovery plan markdown')
    parser.add_argument('--run-undocumented', action='store_true', help='Search inside scripts for native @structural_lock decorations')
    parser.add_argument('--output', type=Path, help='Output file path (JSON or MD)')
    parser.add_argument('--quiet', action='store_true', help='Suppress console output')

    args = parser.parse_args()

    scanner = OrphanScanner(sigs_file=args.sigs_file)
    scanner.find_undocumented()
    scanner.analyze_undocumented()

    if args.run_undocumented:
        scanner.run_undocumented_kernels()

    if not args.quiet:
        scanner.print_summary()

    if args.generate_report or (args.output and args.output.suffix == '.md'):
        report = scanner.generate_recovery_report()
        if args.output and args.output.suffix == '.md':
            with open(args.output, 'w') as f:
                f.write(report)
            print(f"\nOrphan report saved to: {args.output}")
        else:
            print("\n" + report)

    if args.output and args.output.suffix == '.json':
        output_data = {'orphans': scanner.orphan_details}
        with open(args.output, 'w') as f:
            json.dump(output_data, f, indent=2)

    if scanner.undocumented:
        sys.exit(1)
    else:
        sys.exit(0)

if __name__ == '__main__':
    main()
