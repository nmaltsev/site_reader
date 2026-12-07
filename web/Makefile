PYTHON := python3
VENV := .venv
BIN := $(VENV)/bin

.PHONY: all venv install run clean

all: install

venv:
	$(PYTHON) -m venv $(VENV)

install: venv
	$(BIN)/pip install --upgrade pip
	$(BIN)/pip install -r requirements.txt
	mkdir -p debug

run:
	$(BIN)/python app.py

clean:
	rm -rf $(VENV)
	rm -rf __pycache__