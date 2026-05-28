from pathlib import Path
import pytest
from mlvc.core.format_detector import detect_format


def test_detect_pkl(tmp_path):
    import pickle, struct
    f = tmp_path / "model.pkl"
    f.write_bytes(b"\x80\x04" + b"\x00" * 10)
    assert detect_format(f) == "pkl"


def test_detect_pytorch_by_extension(tmp_path):
    f = tmp_path / "model.pt"
    f.write_bytes(b"\x80\x04" + b"\x00" * 10)
    assert detect_format(f) == "pt"


def test_detect_onnx(tmp_path):
    f = tmp_path / "model.onnx"
    f.write_bytes(b"ONNX" + b"\x00" * 10)
    assert detect_format(f) == "onnx"


def test_detect_h5(tmp_path):
    f = tmp_path / "model.h5"
    f.write_bytes(b"\x89HDF" + b"\x00" * 10)
    assert detect_format(f) == "h5"


def test_detect_unknown(tmp_path):
    f = tmp_path / "model.xyz"
    f.write_bytes(b"\xDE\xAD\xBE\xEF")
    assert detect_format(f) == "unknown"


def test_detect_joblib_extension(tmp_path):
    f = tmp_path / "model.joblib"
    f.write_bytes(b"\x80\x04" + b"\x00" * 10)
    # pkl magic but .joblib extension — magic wins for pkl
    assert detect_format(f) in ("pkl", "joblib")
