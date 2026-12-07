#-------------------------------------------------------------------------------
# Design root Makefile of the unit cl_ctrl (Block No. 2, Clock Lane Control) of ftel_dphy_rx, RTL verified in place.
# The RTL branch keeps its recipes in rtl.mk, the verification branch in verif.mk (the include of
# verification/flow/verif.mk that make_root.py writes).
# Run under a login shell:  bash -lc 'source work/flow_env.sh && make help'
#-------------------------------------------------------------------------------
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
.DEFAULT_GOAL := help
ROOT := $(abspath .)
VCS_HOME ?= /opt/synopsys/vcs/X-2025.06
VCS ?= $(VCS_HOME)/bin/vcs -full64
URG ?= $(VCS_HOME)/bin/urg -full64
PYTHON ?= python3
WORK := $(ROOT)/work

.PHONY: help
help:
	@echo "Targets (logs under work/):"
	@if [ -f rtl.mk ] ; then grep -h -E '^##H ' rtl.mk | sed 's/^##H /  /' ; fi
	@grep -h -E '^##H ' $(DPHY_RX_ROOT)/verification/flow/verif.mk 2>/dev/null | sed 's/^##H /  /'

-include rtl.mk
-include verif.mk
