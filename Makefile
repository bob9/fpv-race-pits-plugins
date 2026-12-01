# Shortcuts for the registry's tools. Everything is plain Python 3.9+ (plus node, python3 or go for code plugins).
PY ?= python3
P ?=

.PHONY: help validate check test smoke new run registry docs sync-sdk

help:            ## list the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | sed -E 's/:.*## /\t/' | expand -t 16

validate:        ## check every plugin and template (P=plugins/x for one)
	$(PY) scripts/validate.py $(P)

check:           ## everything CI runs: plugins (tests, smoke runs, packages), the tools' tests, the Go SDK, the docs
	$(PY) scripts/validate.py --run-tests --smoke --package
	$(PY) -m unittest discover -s scripts -p "test_*.py"
	cd sdk/go && go vet ./... && go test ./...
	$(PY) scripts/build-docs.py --check

test:            ## the tools' own tests
	$(PY) -m unittest discover -s scripts -p "test_*.py"

smoke:           ## start P=plugins/x in the stand-in app and play it a heat
	$(PY) scripts/devhost.py $(P) --check

run:             ## run P=plugins/x with a simulated heat
	$(PY) scripts/devhost.py $(P) --race

new:             ## TYPE=overlay ID=com.yourclub.x NAME="X" GITHUB=you: start a plugin from a template
	$(PY) scripts/new-plugin.py --type "$(TYPE)" --id "$(ID)" --name "$(NAME)" --github "$(GITHUB)"

registry:        ## build packages/ and registry.json (CI does this after merge)
	$(PY) scripts/build-registry.py

docs:            ## write llms-full.txt and check the docs' links
	$(PY) scripts/build-docs.py

sync-sdk:        ## copy sdk/ into the templates, and list plugins carrying an older SDK
	@for d in templates/*/; do \
	  [ -f $$d/fpvracepits.mjs ] && cp sdk/js/fpvracepits.mjs $$d/; \
	  [ -f $$d/fpvracepits.py ] && cp sdk/python/fpvracepits.py $$d/; \
	done; true
	@for f in plugins/*/fpvracepits.mjs; do cmp -s $$f sdk/js/fpvracepits.mjs || echo "older JS SDK: $$f"; done; true
	@for f in plugins/*/fpvracepits.py; do cmp -s $$f sdk/python/fpvracepits.py || echo "older Python SDK: $$f"; done; true
