"""Point-in-time capture (pit.v1): injuries, starting quarterbacks and weather before kickoff.

Standalone and forward-only (2026 week 14 onward). Nothing here feeds predictions, models or
the site. See docs/CONTRACT.md, section Point-in-Time Capture Contract (pit.v1).
"""

from ensemblitz.pit.capture import CaptureResult, infer_week, run_capture
from ensemblitz.pit.validate import (
    ForwardOnlyError,
    assert_forward_only,
    is_forward_only,
    validate_record,
)

__all__ = [
    "CaptureResult",
    "ForwardOnlyError",
    "assert_forward_only",
    "infer_week",
    "is_forward_only",
    "run_capture",
    "validate_record",
]
