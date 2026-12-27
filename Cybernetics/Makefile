PY ?= python3

.PHONY: help check lint test docs build poc paper
help: ## list targets
	@grep -E "^[a-z]+:.*## " $(MAKEFILE_LIST) | sed "s/:.*## /\t/"

check: lint test docs ## merge gate: lint, tests, generated pages, links, manifests

lint:
	ruff check .

test:
	$(PY) -m pytest -n 4

docs:
	$(PY) -I scripts/repo.py check

build: ## regenerate equations/README.md and the loop index
	$(PY) -I scripts/repo.py build

poc: ## rerun the experiments behind the paper
	$(MAKE) -C theory/applied-cybernetics poc

paper: ## regenerate the paper's .tex and .html (needs pandoc)
	$(MAKE) -C theory/applied-cybernetics paper
