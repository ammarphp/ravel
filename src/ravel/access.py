"""Verify human-signed access grants for one frozen study.

This module only verifies. Signing, key custody, grant storage, replay and
withdrawal, and comparing `review` with what was actually consumed belong to
the caller. A valid result proves that the pinned key
signed these exact bytes. It does not prove that a person reviewed anything,
that data rights permit use, or that a result is scientifically acceptable.
"""

import hashlib
import re

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

_DOMAIN = b"ravel.access.grant.v1"
_STAGES = ("partial", "full")
_KEYS = {"stage", "expires", "review", "signature"}
_HEX64 = re.compile(r"[0-9a-f]{64}")
_SIG = re.compile(r"[0-9a-f]{128}")


def _hex64(name: str, value: object) -> None:
    # Lowercase only, so each digest has exactly one accepted spelling.
    if not isinstance(value, str) or not _HEX64.fullmatch(value):
        raise ValueError(f"{name} must be 64 lowercase hex characters")


def message(study: str, version: str, full: str, partial: str, stage: str,
            expires: int, review: str, previous: str) -> bytes:
    """Return the canonical bytes the custodian signs for one grant."""
    for name, value in (("study", study), ("version", version), ("full", full),
                        ("partial", partial), ("review", review)):
        _hex64(name, value)
    if stage not in _STAGES:
        raise ValueError("stage must be 'partial' or 'full'")
    if not isinstance(previous, str) or (stage == "partial") != (previous == ""):
        raise ValueError("only the first (partial) grant has an empty previous")
    if previous:
        _hex64("previous", previous)
    if type(expires) is not int or expires < 0:
        raise ValueError("expires must be a non-negative integer UTC epoch")
    # Every field has a fixed alphabet without newlines, so this join is unambiguous.
    fields = (stage, str(expires), study, version, full, partial, review, previous)
    return b"\n".join([_DOMAIN, *(f.encode() for f in fields)])


def verify_signature(public_key: bytes, signature: str, payload: bytes, refusal: str) -> None:
    """The one place a custodian signature is checked. Raise ValueError(refusal) if it does not match."""
    try:
        Ed25519PublicKey.from_public_bytes(public_key).verify(bytes.fromhex(signature), payload)
    except InvalidSignature:
        raise ValueError(refusal) from None


def verify_grants(public_key: bytes, *, study: str, version: str, full: str,
                  partial: str, grants: list[dict], now: int) -> str:
    """Return 'expected', 'partial' or 'full'; raise ValueError on any invalid grant."""
    if type(public_key) is not bytes or len(public_key) != 32:
        raise ValueError("public_key must be 32 raw Ed25519 bytes")
    for name, value in (("study", study), ("version", version), ("full", full), ("partial", partial)):
        _hex64(name, value)
    if partial == full:
        raise ValueError("partial sample must differ from the full source")
    if type(now) is not int:
        raise ValueError("now must be an integer UTC epoch")
    if not isinstance(grants, list) or len(grants) > len(_STAGES):
        raise ValueError("grants must be a list of at most one partial and one full grant")
    previous = ""
    for stage, grant in zip(_STAGES, grants):
        if not isinstance(grant, dict) or set(grant) != _KEYS:
            raise ValueError(f"grant must have exactly the keys {sorted(_KEYS)}")
        if grant["stage"] != stage:
            raise ValueError("grants must be one partial grant, then one full grant")
        signature = grant["signature"]
        if not isinstance(signature, str) or not _SIG.fullmatch(signature):
            raise ValueError("signature must be 128 lowercase hex characters")
        payload = message(study, version, full, partial, stage, grant["expires"], grant["review"], previous)
        # Every grant in the chain must still be current, including the partial one.
        if grant["expires"] <= now:
            raise ValueError(f"{stage} grant expired")
        verify_signature(public_key, signature, payload, f"{stage} grant signature does not match this study, sources and review")
        previous = hashlib.sha256(bytes.fromhex(signature)).hexdigest()
    return ("expected", *_STAGES)[len(grants)]
