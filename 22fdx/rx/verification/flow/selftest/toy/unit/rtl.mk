#-------------------------------------------------------------------------------
# RTL branch of the design root of the toy unit (verification/flow/selftest/toy_e2e.py): the lint of every
# module, read by the check lint_clean of verification/flow/inspect_rtl.py (make inspection).
#-------------------------------------------------------------------------------
RTL_MODULES := m_ftel_dphy_rx_toy_cnt m_ftel_dphy_rx_toy
LINT_OPTS   := -sverilog -q -noIncrComp +lint=all,noVCDE

.PHONY: rtl-lint
##H rtl-lint           VCS lint of every module of src/rtl/, then the shared rule check -> work/rtl/lint_<module>.rc
rtl-lint:
	@mkdir -p $(WORK)/rtl
	@rm -f $(WORK)/rtl/lint_*.rc $(WORK)/rtl/lint_summary.txt
	@fail=0 ; for m in $(RTL_MODULES) ; do \
	    d=$(WORK)/rtl/lint_$$m ; rm -rf $$d ; mkdir -p $$d ; \
	    ( cd $(ROOT) && $(VCS) $(LINT_OPTS) -f src/rtl/filelist.f -top $$m -Mdir=$$d/csrc -o $$d/simv ) > $$d.log 2>&1 ; \
	    rc=$$? ; n=$$(grep -cE '^(Error|Warning|Lint)-\[' $$d.log) ; \
	    if [ $$rc -eq 0 ] && [ $$n -eq 0 ] ; then echo 0 > $(WORK)/rtl/lint_$$m.rc ; \
	    else echo 1 > $(WORK)/rtl/lint_$$m.rc ; fail=1 ; fi ; \
	    echo "$$m: exit $$rc, $$n messages (work/rtl/lint_$$m.log)" | tee -a $(WORK)/rtl/lint_summary.txt ; \
	done ; \
	$(PYTHON) -I $(DPHY_RX_ROOT)/verification/flow/rule_check.py $(ROOT) | tail -n 1 | tee -a $(WORK)/rtl/lint_summary.txt ; \
	exit $$fail
