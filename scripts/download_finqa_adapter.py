import hashlib
import os
from pathlib import Path

from scripts.benchmark_finqa_adapter import (
    ADAPTER_MODEL,
    ADAPTER_REVISION,
    BASE_MODEL,
    BASE_REVISION,
)

BASE_FILES = {
    "model-00001-of-00003.safetensors": (
        3_957_900_840,
        "328a91d3122359d5547f9d79521205bc0a46e1f79a792dfe650e99fc2d651223",
    ),
    "model-00002-of-00003.safetensors": (
        3_987_450_520,
        "6cd087b316306a68c562436b5492edbcf6e16c6dba3a1308279caa5a58e21ca5",
    ),
    "model-00003-of-00003.safetensors": (
        99_630_640,
        "e4bf436957184f4eeb86a80e9db394503f1f56446b2e6b7edeac5b81470f4ca1",
    ),
}
ADAPTER_FILES = {
    "adapter_model.safetensors": (
        66_127_776,
        "a8c9561b4fc6e560a53d5104c0118e5d088fcfbb579b57b8bfb24714c559902b",
    )
}


def verify_snapshot(root: Path, expected: dict[str, tuple[int, str]]) -> None:
    for name, (size, digest) in expected.items():
        path = root / name
        if not path.is_file() or path.stat().st_size != size:
            raise ValueError(f"model artifact has an unexpected size: {name}")
        hasher = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
                hasher.update(chunk)
        actual = hasher.hexdigest()
        if actual != digest:
            raise ValueError(f"model artifact failed SHA-256 verification: {name}")


def main() -> None:
    from huggingface_hub import snapshot_download

    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    base_path = snapshot_download(BASE_MODEL, revision=BASE_REVISION, max_workers=1)
    adapter_path = snapshot_download(ADAPTER_MODEL, revision=ADAPTER_REVISION, max_workers=1)
    verify_snapshot(Path(base_path), BASE_FILES)
    verify_snapshot(Path(adapter_path), ADAPTER_FILES)
    print(f"base={base_path}")
    print(f"adapter={adapter_path}")


if __name__ == "__main__":
    main()
