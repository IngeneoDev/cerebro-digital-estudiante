PYTHON ?= .venv/bin/python
export PYTHONPATH := src

.PHONY: check bench install clean

install:
	python3 -m venv .venv
	.venv/bin/python -m pip install --upgrade pip
	.venv/bin/python -m pip install -e .

check:
	$(PYTHON) -m pytest -q

bench:
	$(PYTHON) bench/environment_bench.py --output results/f0_environment.csv

clean:
	rm -rf .pytest_cache build dist *.egg-info src/*.egg-info
