#-------------------------------------------------------------------------------
# Copyright (c) 2026 FPT Telecom. All rights reserved.
#
# This source code and the associated design are the proprietary
# and confidential information of FPT Telecom.
# Any unauthorized use, reproduction, or disclosure is strictly prohibited.
#-------------------------------------------------------------------------------
# Origin          : the flow kit of the reference IP of the in-house RTL flow, copied on 2026-11-28 by
#                   Ho Khanh Linh (linhhk26@fpt.com). The logic is that of the source: lock.py proves it and
#                   LOCK.json records the source (kind copy: names and comments only; kind adapted: the
#                   recorded changes only).
#-------------------------------------------------------------------------------
#-------------------------------------------------------------------------------
# Shared recipes of the verification branch of the RTL flow (contract shell, assertions, testbench, regression,
# mutation, coverage, inspection, records of Gate 5), for every unit of ftel_dphy_rx. Copied from the kit of the
# reference IP of the flow (LOCK.json).
# The verif.mk of a design root made by verification/flow/make_root.py includes this file; the values of the unit
# come from unit.json at the design root (copy of verification/<unit>/flow/unit.json), turned into work/unit.mk by
# verification/flow/unit.py. The root Makefile defines ROOT, WORK, VCS, URG, PYTHON and DPHY_RX_ROOT. Every tool
# command is visible here; logs go under work/. Run under a login shell:  bash -lc 'source work/flow_env.sh && make <target>'
#-------------------------------------------------------------------------------
FLOW_KIT := $(DPHY_RX_ROOT)/verification/flow
UNIT_MK  := $(WORK)/unit.mk

$(UNIT_MK): $(ROOT)/unit.json $(FLOW_KIT)/unit.py
	@mkdir -p $(WORK)
	$(PYTHON) $(FLOW_KIT)/unit.py $(ROOT)/unit.json --make > $@.tmp && mv $@.tmp $@

include $(UNIT_MK)

# The build scripts of the flow read the design root and its rule files from the environment.
export FTEL_RTL_ROOT := $(ROOT)
export FTEL_RTL_RULE ?= $(patsubst $(ROOT)/%,%,$(firstword $(wildcard $(ROOT)/spec_template/*_RTL_Design_Rule.md)))
export FTEL_VER_RULE ?= $(patsubst $(ROOT)/%,%,$(firstword $(wildcard $(ROOT)/spec_template/*_Verification_Rule.md)))

VEC_DIR  := $(WORK)/vectors
TC       ?= $(firstword $(TCS))
SEED     ?= 1
JOBS     ?= 8
VCS_SIM_OPTS := -sverilog -timescale=1ns/1ps -assert enable_diag +lint=TFIPC-L -noIncrComp
F_CONTRACT := -f $(ROOT)/src/verification/filelist_contract.f
F_ADAPTER  := -f $(ROOT)/src/verification/filelist_adapter.f
F_SVA      := -f $(ROOT)/src/sva/filelist_sva.f
F_TB       := -f $(ROOT)/src/tb/filelist_tb.f
F_RTL      := -f $(ROOT)/src/rtl/filelist.f
CM         := line+cond+fsm+tgl+branch
MUT_DIR    := $(WORK)/mutation

.PHONY: unit-check vectors sva-compile tb-compile dut-compile tc regression mutation-schema mutation coverage \
        inspection report dashboard compare

##H unit-check         unit.json of the design root complete (keys and types)
unit-check:
	$(PYTHON) $(FLOW_KIT)/unit.py $(ROOT)/unit.json

##H vectors            stimulus and expected values of every test from the reference model -> work/vectors/
vectors:
	@mkdir -p $(VEC_DIR)
	if [ -n "$(HAS_VECTORS)" ] ; then \
	    $(PYTHON) $(ROOT)/src/tb/gen_vectors.py --model-repo $(DPHY_RX_ROOT) --out $(VEC_DIR) | tee $(WORK)/vectors.log ; \
	else echo "unit $(UNIT): no vectors (unit.json vectors false)" ; fi

##H sva-compile        checker against the contract shell, syntax and elaboration only -> work/contract/sva_compile.log
sva-compile:
	@mkdir -p $(WORK)/contract/sva
	cd $(ROOT) && $(VCS) $(VCS_SIM_OPTS) $(F_CONTRACT) $(F_SVA) $(CONTRACT_TOPS) \
	    -Mdir=$(WORK)/contract/sva/csrc -o $(WORK)/contract/sva/simv -l $(WORK)/contract/sva_compile.log

##H tb-compile         testbench and checker against the contract shell, syntax and elaboration only -> work/contract/tb_compile.log
tb-compile:
	@mkdir -p $(WORK)/contract/tb
	cd $(ROOT) && $(VCS) $(VCS_SIM_OPTS) $(F_CONTRACT) $(F_SVA) $(F_TB) -top $(TB_TOP) \
	    -Mdir=$(WORK)/contract/tb/csrc -o $(WORK)/contract/tb/simv -l $(WORK)/contract/tb_compile.log

##H dut-compile        RTL, adapter, checker and testbench -> work/sim/simv (COV=1 adds code coverage of the DUT)
dut-compile:
	@mkdir -p $(WORK)/sim
	cd $(ROOT) && $(VCS) $(VCS_SIM_OPTS) $(if $(COV),-cm $(CM) -cm_hier $(ROOT)/src/verification/cm_hier.cfg -cm_dir $(WORK)/sim/cov.vdb) \
	    $(F_RTL) $(F_ADAPTER) $(F_SVA) $(F_TB) -top $(TB_TOP) -Mdir=$(WORK)/sim/csrc -o $(WORK)/sim/simv -l $(WORK)/sim/compile.log

##H tc TC=<test>       one test on the compiled DUT -> work/sim/<TC>.log; fails unless the log ends with RESULT: ALL PASS
tc:
	@cd $(ROOT) && { $(WORK)/sim/simv +TC=$(TC) +VEC=$(VEC_DIR) +ntb_random_seed=$(SEED) +vcs+lic+wait \
	    $(if $(COV),-cm $(CM) -cm_dir $(WORK)/sim/cov.vdb -cm_name $(TC)_s$(SEED)) -l $(WORK)/sim/$(TC).log > /dev/null ; \
	    echo "exit status of simv: $$?" >> $(WORK)/sim/$(TC).log ; }
	@grep -E "^(RESULT|TIMING worst|exit status)" $(WORK)/sim/$(TC).log
	@grep -q "^RESULT: ALL PASS" $(WORK)/sim/$(TC).log && grep -q "^exit status of simv: 0" $(WORK)/sim/$(TC).log

##H regression         every test of unit.json on the compiled DUT -> work/sim/regression.txt; fails if one test fails
regression:
	@rm -f $(WORK)/sim/regression.txt ; fail=0 ; \
	for t in $(TCS) ; do \
	    if $(MAKE) --no-print-directory tc TC=$$t SEED=$(SEED) COV=$(COV) > $(WORK)/sim/$$t.make 2>&1 ; then s=PASS ; else s=FAIL ; fail=1 ; fi ; \
	    echo "$$t $$s $$(grep -E '^RESULT' $(WORK)/sim/$$t.log | head -1)" | tee -a $(WORK)/sim/regression.txt ; \
	done ; exit $$fail

##H mutation-schema    copy of the RTL with every mutant selected by +MUT=<id>, compiled once -> work/mutation/simv
mutation-schema:
	@mkdir -p $(MUT_DIR)
	cd $(ROOT) && $(PYTHON) $(FLOW_KIT)/mutate.py --rtl $(ROOT)/src/rtl --out $(MUT_DIR) --max-per-site $(MUT_MAX) \
	    $(if $(MUT_SKIP),--skip $(MUT_SKIP)) | tee $(MUT_DIR)/schema.log
	cd $(ROOT) && $(VCS) $(VCS_SIM_OPTS) -f $(MUT_DIR)/rtl/filelist.f $(F_ADAPTER) $(F_SVA) $(F_TB) -top $(TB_TOP) \
	    -Mdir=$(MUT_DIR)/csrc -o $(MUT_DIR)/simv -l $(MUT_DIR)/compile.log

##H mutation JOBS=8    every mutant against the tests (order of unit.json, stop at the first fail) -> work/mutation/results.json
mutation: mutation-schema
	cd $(ROOT) && $(PYTHON) $(FLOW_KIT)/run_mutation.py --simv $(MUT_DIR)/simv --vec $(VEC_DIR) \
	    --out $(MUT_DIR) --tests $(MUT_TCS) --jobs $(JOBS) --seed $(SEED) --timeout $(MUT_TIMEOUT) | tee $(MUT_DIR)/run.log

##H coverage           DUT with code coverage, regression at the seeds of unit.json, urg report -> work/sim/cov_summary.json
coverage:
	rm -rf $(WORK)/sim/cov.vdb $(WORK)/sim/cov_report
	$(MAKE) --no-print-directory dut-compile COV=1
	for s in $(COV_SEEDS) ; do $(MAKE) --no-print-directory regression COV=1 SEED=$$s || exit 1 ; done
	cd $(ROOT) && $(URG) -dir $(WORK)/sim/cov.vdb -report $(WORK)/sim/cov_report -format text -log $(WORK)/sim/urg.log
	cd $(ROOT) && $(PYTHON) $(FLOW_KIT)/cov_summary.py --unit $(ROOT)/unit.json --report $(WORK)/sim/cov_report \
	    --out $(WORK)/sim/cov_summary.json --version-log $(WORK)/sim/compile.log

##H inspection         lint of the RTL branch again, then the mechanical checks of the requirements the ports cannot show -> work/inspection.json
inspection:
	@mkdir -p $(WORK)/rtl
	@if [ -f $(ROOT)/rtl.mk ] ; then $(MAKE) --no-print-directory rtl-lint > $(WORK)/rtl/inspection_lint.log 2>&1 \
	    || echo "rtl-lint failed: work/rtl/inspection_lint.log (the lint check of the inspection fails)" ; \
	    tail -n 20 $(WORK)/rtl/lint_summary.txt 2>/dev/null ; fi
	cd $(ROOT) && $(PYTHON) $(FLOW_KIT)/inspect_rtl.py --root $(ROOT) --unit $(ROOT)/unit.json \
	    --model-repo $(DPHY_RX_ROOT) --out $(WORK)/inspection.json | tee $(WORK)/inspection.log

##H report             RTM and verification report of Gate 5 from the logs, mutation, coverage, inspection -> schemas/
report:
	cd $(ROOT) && $(PYTHON) $(FLOW_KIT)/build_report.py --unit $(ROOT)/unit.json --root $(ROOT) | tee $(WORK)/report.log

##H dashboard          Gate 5 dashboard from the records -> work/gate5_dashboard.md
dashboard:
	cd $(ROOT) && $(PYTHON) $(FLOW_KIT)/gate5_dashboard.py --unit $(ROOT)/unit.json --root $(ROOT)

##H compare            results of this design root against the record of the import in verification/flow/import.json
compare:
	cd $(ROOT) && $(PYTHON) $(FLOW_KIT)/compare_import.py $(UNIT) --root $(ROOT)
