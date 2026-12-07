PYTHON ?= .venv/bin/python
export PYTHONPATH := .:src

.PHONY: check env bench f1 f2 f3 f5 f6 web browser-install install clean

install:
	python3 -m venv .venv
	.venv/bin/python -m pip install --upgrade pip
	.venv/bin/python -m pip install -e .

check:
	$(PYTHON) -m pytest -q

f1:
	$(PYTHON) bench/f1_shiu.py --condition all --output-dir results

f2:
	$(PYTHON) bench/f2_lite.py --output-dir results

f3:
	$(PYTHON) bench/f3_spiking.py --output-dir results

f5:
	$(PYTHON) bench/f5_tasks.py --output-dir results

f6:
	$(PYTHON) bench/run_bench.py --output-dir results
	$(PYTHON) bench/analyze.py --output-dir results

bench: f6

web:
	$(PYTHON) webapp.py

browser-install:
	$(PYTHON) -m playwright install chromium

env:
	$(PYTHON) bench/environment_bench.py --output results/f0_environment.csv

clean:
	rm -rf .pytest_cache build dist *.egg-info src/*.egg-info
