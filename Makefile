.PHONY: prepare prepare-make test run deploy-make all

UV ?= uv

prepare:
	$(UV) sync --extra dev
	$(UV) run market-agent prepare-make

prepare-make:
	$(UV) run market-agent prepare-make

test:
	$(UV) run pytest -v

run:
	$(UV) run market-agent run

deploy-make:
	$(UV) run market-agent deploy-make

all: prepare test run
