# Applied Cybernetics whitepaper: build and PoC runner.
# All targets run from this directory; nothing is written outside it except $(BUILD).
PY    := python3 -I
POC   := poc/control_loops.py poc/adaptive_lr.py poc/lr_seed_sweep.py poc/aimd_fairness.py poc/homeostat_robustness.py
SRC   := applied-cybernetics.md
BUILD ?= /tmp/applied-cybernetics-build
# Headings are numbered in the source; the leading H1 becomes the document title.
PANDOC_OPTS := --shift-heading-level-by=-1 --standalone --wrap=none

.PHONY: all poc paper pdf help
all: poc paper ## run the PoCs, then regenerate the paper

poc: ## run every PoC: rewrites figures/ and results/, fails if a claimed behaviour breaks
	@for s in $(POC); do echo "== $$s"; out=$$($(PY) $$s --out .); rc=$$?; \
	  printf '%s\n' "$$out" | grep -E "^(PASS|FAIL)"; [ $$rc -eq 0 ] || exit $$rc; done

paper: $(SRC) ## regenerate applied-cybernetics.tex and .html from the Markdown source
	pandoc $(SRC) $(PANDOC_OPTS) -t latex -o applied-cybernetics.tex
	pandoc $(SRC) $(PANDOC_OPTS) --math-method=mathml --toc -t html5 -o applied-cybernetics.html

pdf: paper ## needs a full LaTeX install (not present on the build host); output in $(BUILD)
	mkdir -p $(BUILD)
	pdflatex -interaction=nonstopmode -output-directory $(BUILD) applied-cybernetics.tex
	pdflatex -interaction=nonstopmode -output-directory $(BUILD) applied-cybernetics.tex

help: ## list targets
	@grep -E "^[a-z]+:.*## " $(MAKEFILE_LIST) | sed "s/:.*## /\t/"
