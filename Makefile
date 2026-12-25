PY := python3 -I

.PHONY: index check
index: ## Rebuild the README.md index
	$(PY) scripts/research.py index

check: ## Verify index, manifests, symlinks and duplicates (merge gate)
	$(PY) scripts/research.py check
