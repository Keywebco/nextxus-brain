"""Offline integration stage: executive -> receipts -> checkpoint -> restore.

Proposal-only. No network, no execution authority, no deployment.
Canon pin here is the pinned source-manifest commit digest supplied by caller;
it is an integrity anchor for the checkpoint, not a canon ruling.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import hashlib

from alpha_console import DemoProvider
from alpha_executive import AlphaExecutive
from checkpoint_store import load_checkpoint, save_checkpoint
from recovery_checkpoint import make_checkpoint, restore_checkpoint


@dataclass(frozen=True)
class IntegrationResult:
    stop_reason: str
    phases: tuple
    receipts: int
    checkpoint_sha256: str
    restored_receipts: int
    execution_allowed: bool = False


def run_offline_integration(question, *, checkpoint_dir: Path,
                            canon_sha256: str,
                            instance_id="hydraen-alpha",
                            session_id="offline-integration-2026-12-25",
                            clock=lambda: datetime.now(timezone.utc)):
    result = AlphaExecutive(DemoProvider(), instance_id=instance_id).run(
        question, session_id=session_id, clock=clock)
    if result.stop_reason != "review_required":
        return IntegrationResult(result.stop_reason, result.phases,
                                 len(result.journal.entries), "", 0)
    checkpoint = make_checkpoint(result.journal, instance_id=instance_id,
                                 canon_sha256=canon_sha256)
    save_checkpoint(Path(checkpoint_dir), checkpoint)
    restored = load_checkpoint(
        Path(checkpoint_dir), expected_sha256=checkpoint.sha256,
        expected_instance_id=instance_id, expected_canon_sha256=canon_sha256)
    # Tamper check: altered payload must be rejected against trusted digest.
    try:
        restore_checkpoint(checkpoint.payload + b" ",
                           expected_sha256=checkpoint.sha256,
                           expected_instance_id=instance_id,
                           expected_canon_sha256=canon_sha256)
    except ValueError:
        pass
    else:
        raise ValueError("tampered checkpoint was accepted")
    if restored.to_jsonl() != result.journal.to_jsonl():
        raise ValueError("restored journal differs from original")
    return IntegrationResult(result.stop_reason, result.phases,
                             len(result.journal.entries), checkpoint.sha256,
                             len(restored.entries))


def manifest_anchor(manifest_bytes: bytes) -> str:
    return hashlib.sha256(manifest_bytes).hexdigest()
