from pathlib import Path


def test_required_repository_layout():
    root = Path(__file__).resolve().parents[1]
    required = [
        "README.md", "Makefile", ".env.example", ".gitignore", "docs/BITACORA.md",
        "src/estudiante/__init__.py", "src/estudiante/brian2_smoke.py",
        "bench/environment_bench.py", "envs/gmail", "envs/blender", "envs/fs", "envs/py",
        "tasks", "tests", "results", "data", "skills",
    ]
    missing = [item for item in required if not (root / item).exists()]
    assert not missing, missing


def test_gitignore_protects_credentials_and_venv():
    root = Path(__file__).resolve().parents[1]
    text = (root / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in text
    assert ".venv/" in text
