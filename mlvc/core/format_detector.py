from pathlib import Path

FORMAT_MAGIC: dict[bytes, str] = {
    b"\x80\x04": "pkl",
    b"\x80\x05": "pkl",
    b"PK\x03\x04": "zip",
    b"\x89HDF": "h5",
    b"ONNX": "onnx",
}

KNOWN_EXTENSIONS = {"pkl", "pickle", "pt", "pth", "h5", "hdf5", "onnx", "joblib", "bin", "safetensors"}

# Magic bytes that are ambiguous between formats — extension wins
AMBIGUOUS_MAGIC = {b"\x80\x04", b"\x80\x05"}


def detect_format(path: Path) -> str:
    ext = path.suffix.lower().lstrip(".")
    with open(path, "rb") as f:
        header = f.read(8)

    for magic, fmt in FORMAT_MAGIC.items():
        if header.startswith(magic):
            if magic in AMBIGUOUS_MAGIC:
                # Extension-based disambiguation: .pt/.pth → pytorch, .pkl → pickle
                if ext in ("pt", "pth"):
                    return "pt"
                return fmt
            return fmt

    if ext in KNOWN_EXTENSIONS:
        return ext
    return "unknown"
