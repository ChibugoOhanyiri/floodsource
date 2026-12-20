"""FS-003 tests: receipts record files, fingerprints, settings and code version."""

import hashlib
import json
from pathlib import Path

import pytest

from floodsource.receipts import git_state, sha256_file, write_receipt

ROOT = Path(__file__).resolve().parents[1]


def test_sha256_textbook_value(tmp_path):
    # Official SHA-256 test vector (FIPS 180-2): the message "abc".
    p = tmp_path / "abc.txt"
    p.write_bytes(b"abc")
    assert sha256_file(p) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_sha256_large_file_matches_hashlib(tmp_path):
    data = b"0123456789" * 300_000  # 3 MB: more than one 1 MB chunk
    p = tmp_path / "big.bin"
    p.write_bytes(data)
    assert sha256_file(p) == hashlib.sha256(data).hexdigest()


def test_dummy_stage_receipt(tmp_path):
    inp = tmp_path / "dem.tif"
    inp.write_bytes(b"pretend DEM")
    outp = tmp_path / "streams.tif"
    outp.write_bytes(b"pretend streams")
    config = ROOT / "configs" / "test_synthetic.yaml"

    path = write_receipt(
        "dummy",
        receipts_dir=tmp_path / "receipts",
        config_path=config,
        inputs=[inp],
        outputs=[outp],
        parameters={"stream_threshold_km2": 0.01},
        repo_dir=ROOT,
    )

    assert path == tmp_path / "receipts" / "dummy.json"
    r = json.loads(path.read_text())
    assert r["stage"] == "dummy"
    assert r["parameters"] == {"stream_threshold_km2": 0.01}
    assert r["inputs"] == [{"path": str(inp), "sha256": sha256_file(inp)}]
    assert r["outputs"][0]["sha256"] == sha256_file(outp)
    assert r["config"]["sha256"] == sha256_file(config)
    assert len(r["git"]["commit"]) == 40  # this test runs inside the FloodSource repo
    assert r["software"]["python"].startswith("3.11")
    assert r["software"]["floodsource"] == "0.1.0"
    assert r["timestamp_utc"].endswith("+00:00")


def test_missing_input_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="does not exist"):
        write_receipt(
            "dummy",
            receipts_dir=tmp_path,
            config_path=ROOT / "configs" / "test_synthetic.yaml",
            inputs=[tmp_path / "missing.tif"],
        )


def test_bad_stage_name(tmp_path):
    with pytest.raises(ValueError):
        write_receipt("../escape", receipts_dir=tmp_path, config_path=ROOT / "configs" / "mbo.yaml")


def test_git_state_outside_repo(tmp_path):
    assert git_state(tmp_path)["commit"] == "unknown"
