import os

from huggingface_hub import snapshot_download

from scripts.benchmark_finqa_adapter import (
    ADAPTER_MODEL,
    ADAPTER_REVISION,
    BASE_MODEL,
    BASE_REVISION,
)


def main() -> None:
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    base_path = snapshot_download(BASE_MODEL, revision=BASE_REVISION, max_workers=1)
    adapter_path = snapshot_download(
        ADAPTER_MODEL, revision=ADAPTER_REVISION, max_workers=1
    )
    print(f"base={base_path}")
    print(f"adapter={adapter_path}")


if __name__ == "__main__":
    main()
