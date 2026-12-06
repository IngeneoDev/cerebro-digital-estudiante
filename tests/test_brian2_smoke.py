import os
import subprocess
import sys
from pathlib import Path


def test_brian2_cpp_smoke(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "brian2.csv"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "src")
    result = subprocess.run(
        [sys.executable, "-m", "estudiante.brian2_smoke", "--output", str(output)],
        capture_output=True, text=True, timeout=120, env=env,
    )
    assert result.returncode == 0, f"Brian2 smoke failed\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    assert "BRIAN2_OK" in result.stdout
    assert output.exists()
    text = output.read_text(encoding="utf-8")
    assert "cpp" in text
    assert len(text.strip().splitlines()) == 2
