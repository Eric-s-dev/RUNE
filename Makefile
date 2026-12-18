# Optional shortcuts. The Python entry points work without Make.
PYTHON ?= python3
RUNTIME = $(PYTHON) -I -S -B

.PHONY: help demo intake support doctor quick test version
help:
	@printf '%s\n' 'RUNE — Reach Users, No Exceptions' \
	  'make demo     Run the local guided demo with synthetic data' \
	  'make intake   Try form import and withdrawal with synthetic data' \
	  'make support  Review synthetic tickets, replace a revision and withdraw it' \
	  'make doctor   Compare read-only MCP calls with our CLI, without a host' \
	  'make quick    Run the focused offline checks' \
	  'make test     Run all offline test suites (JSON)' \
	  'make version  Show the application version and license'

demo:
	$(RUNTIME) run.py demo --guided

intake:
	$(RUNTIME) run.py intake-demo

support:
	$(RUNTIME) run.py intake-demo --kind support

doctor:
	@$(RUNTIME) run.py doctor

quick:
	$(RUNTIME) verify.py

test:
	@$(RUNTIME) verify.py --full --json

version:
	@$(RUNTIME) run.py --version
