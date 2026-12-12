import hashlib

import pytest

from scripts.download_finqa_adapter import verify_snapshot


def test_model_snapshot_verifier_checks_size_and_digest(tmp_path) -> None:
    artifact = tmp_path / "weights.bin"
    artifact.write_bytes(b"verified weights")
    expected = {
        artifact.name: (
            artifact.stat().st_size,
            hashlib.sha256(artifact.read_bytes()).hexdigest(),
        )
    }
    verify_snapshot(tmp_path, expected)

    artifact.write_bytes(b"corrupted")
    with pytest.raises(ValueError, match="unexpected size"):
        verify_snapshot(tmp_path, expected)
