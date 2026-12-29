PY := python3 -I

.PHONY: index check final-equation check-final-equation
FE := Mathematics/Final-Equation/FINAL-EQUATION

index: ## Rebuild the README.md index
	$(PY) scripts/research.py index

check: ## Verify index, manifests, symlinks and duplicates (merge gate)
	$(PY) scripts/research.py check

final-equation: ## Refresh the results in FINAL-EQUATION.md, the .tex built from it and their manifest rows (numpy, pandoc)
	$(PY) scripts/final_equation_example.py --write
	sed -e 's/[$$]`/$$/g; s/`[$$]/$$/g; s/```math/$$$$/; s/```/$$$$/' $(FE).md | pandoc -s -f markdown -t latex --shift-heading-level-by=-1 \
	  -V geometry:margin=2cm,a4paper -V fontsize=9pt -V documentclass=extarticle -V mainfont="DejaVu Serif" -V colorlinks=true -o $(FE).tex
	$(PY) scripts/final_equation_example.py --manifest

check-final-equation: ## Recompute the example and every claim, compare with FINAL-EQUATION.md (numpy)
	$(PY) scripts/final_equation_example.py --check
