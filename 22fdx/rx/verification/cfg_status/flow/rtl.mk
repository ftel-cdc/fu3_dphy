#-------------------------------------------------------------------------------
# rtl.mk: recipes of the RTL branch (Phase 3R) of the unit cfg_status (Block No. 8,
# Configuration and Status). Included by the root Makefile, which defines ROOT, WORK, VCS and
# PYTHON. Every EDA call is a recipe line of this file: make -n <target> prints it. Logs, exit
# codes and the VCS work files go under work/rtl. Run from the design root, under a login shell:
#   bash -lc 'cd <design root> && make rtl-lint'
# Synthesis: by the flows of the IP after the import (no synthesis target here).
#-------------------------------------------------------------------------------
RTL_DIR      := src/rtl
RTL_WORK     := $(WORK)/rtl
RTL_REUSE    := src/reuse
RTL_TOP      := m_ftel_dphy_rx_cfg_status
RTL_LEAVES   := m_ftel_dphy_rx_cfg_status_evt m_ftel_dphy_rx_cfg_status_clr
RTL_FILELIST := $(RTL_DIR)/filelist.f
RTL_MODULES  := $(RTL_LEAVES) $(RTL_TOP)

RTL_LINT_OPT := -sverilog +lint=all,noVCDE -timescale=1ns/1ps -noIncrComp
RTL_ELAB_OPT := -sverilog -timescale=1ns/1ps -noIncrComp

# Sources of each lint run, paths from the design root: the read-only cells that the module
# instantiates first, then the module. The top takes the whole filelist.
RTL_SRC_m_ftel_dphy_rx_cfg_status_evt := $(RTL_REUSE)/m_ftel_dphy_rx_sync.sv \
                                         $(RTL_DIR)/m_ftel_dphy_rx_cfg_status_evt.sv
RTL_SRC_m_ftel_dphy_rx_cfg_status_clr := $(RTL_REUSE)/m_ftel_dphy_rx_sync.sv \
                                         $(RTL_REUSE)/m_ftel_dphy_rx_rst_sync.sv \
                                         $(RTL_DIR)/m_ftel_dphy_rx_cfg_status_clr.sv
RTL_SRC_m_ftel_dphy_rx_cfg_status     := -f $(RTL_FILELIST)

# Lint of one module ($(1)): VCS compiles and elaborates it with +lint=all as the top; the log
# goes to work/rtl/lint_$(1).log and the exit code of VCS to work/rtl/lint_$(1).rc (0 when VCS
# reports no error). The target fails when the exit code is not 0.
define RTL_LINT_RUN
@mkdir -p $(RTL_WORK)
$(VCS) $(RTL_LINT_OPT) -top $(1) $(RTL_SRC_$(1)) -Mdir=$(RTL_WORK)/lint_$(1).csrc -o $(RTL_WORK)/lint_$(1).simv -l $(RTL_WORK)/lint_$(1).log > /dev/null 2>&1 ; echo $$? > $(RTL_WORK)/lint_$(1).rc
@echo "rtl-lint-$(1): VCS exit $$(cat $(RTL_WORK)/lint_$(1).rc), Lint-[ lines $$(grep -c '^Lint-\[' $(RTL_WORK)/lint_$(1).log), log $(RTL_WORK)/lint_$(1).log"
@test "$$(cat $(RTL_WORK)/lint_$(1).rc)" = 0
endef

##H rtl-lint-m_ftel_dphy_rx_cfg_status_evt  lint of the event channel with the synchronizer cell
.PHONY: rtl-lint-m_ftel_dphy_rx_cfg_status_evt
rtl-lint-m_ftel_dphy_rx_cfg_status_evt:
	$(call RTL_LINT_RUN,m_ftel_dphy_rx_cfg_status_evt)

##H rtl-lint-m_ftel_dphy_rx_cfg_status_clr  lint of the clears with the synchronizer cells
.PHONY: rtl-lint-m_ftel_dphy_rx_cfg_status_clr
rtl-lint-m_ftel_dphy_rx_cfg_status_clr:
	$(call RTL_LINT_RUN,m_ftel_dphy_rx_cfg_status_clr)

##H rtl-lint-m_ftel_dphy_rx_cfg_status  lint of the top with every file of src/rtl/filelist.f
.PHONY: rtl-lint-m_ftel_dphy_rx_cfg_status
rtl-lint-m_ftel_dphy_rx_cfg_status:
	$(call RTL_LINT_RUN,m_ftel_dphy_rx_cfg_status)

##H rtl-lint  lint of every module (leaves, then the top), then work/rtl/lint_summary.txt
.PHONY: rtl-lint
rtl-lint:
	-$(MAKE) --no-print-directory rtl-lint-m_ftel_dphy_rx_cfg_status_evt
	-$(MAKE) --no-print-directory rtl-lint-m_ftel_dphy_rx_cfg_status_clr
	-$(MAKE) --no-print-directory rtl-lint-m_ftel_dphy_rx_cfg_status
	@{ echo "# VCS lint of src/rtl, $$(date '+%Y-%m-%d %H:%M'); options: $(RTL_LINT_OPT)" ; \
	  printf '%-32s %4s %6s %9s %7s\n' module rc Lint- Warning- Error- ; \
	  for m in $(RTL_MODULES) ; do \
	    l=$(RTL_WORK)/lint_$$m.log ; \
	    rc=$$(cat $(RTL_WORK)/lint_$$m.rc 2>/dev/null || echo none) ; \
	    nl=$$(grep -c '^Lint-\[' $$l 2>/dev/null || true) ; \
	    nw=$$(grep -c '^Warning-\[' $$l 2>/dev/null || true) ; \
	    ne=$$(grep -c '^Error-\[' $$l 2>/dev/null || true) ; \
	    printf '%-32s %4s %6s %9s %7s\n' $$m "$$rc" "$${nl:-none}" "$${nw:-none}" "$${ne:-none}" ; \
	  done ; } > $(RTL_WORK)/lint_summary.txt
	@cat $(RTL_WORK)/lint_summary.txt
	@test -z "$$(grep -v '^#' $(RTL_WORK)/lint_summary.txt | awk 'NR > 1 && ($$2 != "0" || $$5 != "0")')"

# Elaboration: VCS elaborates the top with the default parameters (log work/rtl/elab.log, exit
# code work/rtl/elab.rc). RTL_ELAB_DEBUG adds read access only, so that the elaborated simv can
# list its instances through UCLI; the simv runs no simulation time (the UCLI input ends with
# quit before any run) and its stdin is /dev/null, so it cannot wait for input. Its output goes
# to work/rtl/elab_hier.log; work/rtl/elab_hierarchy.txt gets the top-level modules of the VCS
# log and the instance tree, one instance per line, indented by depth.
RTL_ELAB_DEBUG := -debug_access+r

##H rtl-elab  elaboration of the top (filelist.f), hierarchy into work/rtl/elab_hierarchy.txt
.PHONY: rtl-elab
rtl-elab:
	@mkdir -p $(RTL_WORK)
	$(VCS) $(RTL_ELAB_OPT) $(RTL_ELAB_DEBUG) -top $(RTL_TOP) -f $(RTL_FILELIST) -Mdir=$(RTL_WORK)/elab.csrc -o $(RTL_WORK)/elab.simv -l $(RTL_WORK)/elab.log > /dev/null 2>&1 ; echo $$? > $(RTL_WORK)/elab.rc
	@echo "rtl-elab: VCS exit $$(cat $(RTL_WORK)/elab.rc), log $(RTL_WORK)/elab.log"
	@test "$$(cat $(RTL_WORK)/elab.rc)" = 0
	@printf '%s\n' \
	  'proc walk {s d} {' \
	  '  if {[catch {show -instances $$s} kids]} { puts "HIER_ERROR $$s" ; return }' \
	  '  foreach k $$kids {' \
	  '    puts "HIER [string repeat {  } $$d]$$s.$$k"' \
	  '    walk "$$s.$$k" [expr {$$d + 1}]' \
	  '  }' \
	  '}' \
	  'puts "HIER $(RTL_TOP)"' \
	  'walk $(RTL_TOP) 1' \
	  'quit' > $(RTL_WORK)/elab_hier.tcl
	cd $(RTL_WORK) && timeout 300 ./elab.simv -ucli -i elab_hier.tcl -l elab_hier.log < /dev/null > /dev/null 2>&1 ; echo $$? > $(RTL_WORK)/elab_hier.rc
	@{ echo "# Elaborated hierarchy of $(RTL_TOP), default parameters, $$(date '+%Y-%m-%d %H:%M')" ; \
	  echo "# Top-level modules (VCS log work/rtl/elab.log):" ; \
	  sed -n '/^Top Level Modules:/,/^TimeScale/p' $(RTL_WORK)/elab.log | grep -v -e '^Top Level' -e '^TimeScale' ; \
	  echo "# Instances (UCLI show -instances, work/rtl/elab_hier.log, exit $$(cat $(RTL_WORK)/elab_hier.rc)):" ; \
	  grep -e '^HIER ' -e '^HIER_ERROR ' $(RTL_WORK)/elab_hier.log | sed 's/^HIER //' ; } > $(RTL_WORK)/elab_hierarchy.txt
	@echo "rtl-elab: $$(grep -c '\.u_' $(RTL_WORK)/elab_hierarchy.txt) instances below the top, $(RTL_WORK)/elab_hierarchy.txt"
	@test "$$(cat $(RTL_WORK)/elab_hier.rc)" = 0 && ! grep -q '^HIER_ERROR' $(RTL_WORK)/elab_hier.log

# Parameter sets of the top besides the default (-pvalue overrides). N2_W3 and N1_W1 are the
# other two verification configurations of schemas/final_config.json: they must elaborate with
# lint clean. BAD_N3, BAD_W9 and BAD_SEL break PARA-N, PARA-W and PARA-SEL of final_config.json
# (Part 4, section 2 of the specification): their elaboration must fail.
RTL_PV         := -pvalue+$(RTL_TOP)
RTL_CFG_N2_W3  := $(RTL_PV).PARA_NUM_LANES=2 $(RTL_PV).PARA_CNT_WIDTH=3 $(RTL_PV).PARA_LANE_SEL_W=1
RTL_CFG_N1_W1  := $(RTL_PV).PARA_NUM_LANES=1 $(RTL_PV).PARA_CNT_WIDTH=1 $(RTL_PV).PARA_LANE_SEL_W=1
RTL_CFG_BAD_N3 := $(RTL_PV).PARA_NUM_LANES=3 $(RTL_PV).PARA_CNT_WIDTH=8 $(RTL_PV).PARA_LANE_SEL_W=2
RTL_CFG_BAD_W9 := $(RTL_PV).PARA_NUM_LANES=4 $(RTL_PV).PARA_CNT_WIDTH=9 $(RTL_PV).PARA_LANE_SEL_W=2
RTL_CFG_BAD_SEL := $(RTL_PV).PARA_NUM_LANES=4 $(RTL_PV).PARA_CNT_WIDTH=8 $(RTL_PV).PARA_LANE_SEL_W=1
RTL_CFG_GOOD   := N2_W3 N1_W1
RTL_CFG_BAD    := BAD_N3 BAD_W9 BAD_SEL

# One parameter set ($(1)) of the top: lint and elaboration, log work/rtl/cfg_$(1).log, exit
# code work/rtl/cfg_$(1).rc.
define RTL_CFG_RUN
$(VCS) $(RTL_LINT_OPT) -top $(RTL_TOP) $(RTL_CFG_$(1)) -f $(RTL_FILELIST) -Mdir=$(RTL_WORK)/cfg_$(1).csrc -o $(RTL_WORK)/cfg_$(1).simv -l $(RTL_WORK)/cfg_$(1).log > /dev/null 2>&1 ; echo $$? > $(RTL_WORK)/cfg_$(1).rc

endef

##H rtl-elab-cfg  top lint and elaboration in 5 more parameter sets, work/rtl/cfg_summary.txt
.PHONY: rtl-elab-cfg
rtl-elab-cfg:
	@mkdir -p $(RTL_WORK)
	$(foreach c,$(RTL_CFG_GOOD) $(RTL_CFG_BAD),$(call RTL_CFG_RUN,$(c)))
	@{ echo "# Parameter sets of $(RTL_TOP), $$(date '+%Y-%m-%d %H:%M'); options: $(RTL_LINT_OPT)" ; \
	  printf '%-8s %-6s %4s %6s %7s %7s  %s\n' set expect rc Lint- Error- fatal result ; \
	  for c in $(RTL_CFG_GOOD) $(RTL_CFG_BAD) ; do \
	    l=$(RTL_WORK)/cfg_$$c.log ; rc=$$(cat $(RTL_WORK)/cfg_$$c.rc) ; \
	    nl=$$(grep -c '^Lint-\[' $$l || true) ; ne=$$(grep -c '^Error-\[' $$l || true) ; \
	    nf=$$(grep -c 'PARA_[A-Z_]* must be' $$l || true) ; \
	    case $$c in BAD_*) ex=fail ; ok=$$( [ "$$rc" != 0 ] && [ "$$nf" != 0 ] && echo PASS || echo FAIL ) ;; \
	                *) ex=pass ; ok=$$( [ "$$rc" = 0 ] && [ "$$nl" = 0 ] && [ "$$ne" = 0 ] && echo PASS || echo FAIL ) ;; esac ; \
	    printf '%-8s %-6s %4s %6s %7s %7s  %s\n' $$c $$ex "$$rc" "$$nl" "$$ne" "$$nf" $$ok ; \
	  done ; } > $(RTL_WORK)/cfg_summary.txt
	@cat $(RTL_WORK)/cfg_summary.txt
	@! grep -q ' FAIL$$' $(RTL_WORK)/cfg_summary.txt

##H rtl-version  VCS -ID into work/rtl/vcs_version.txt
.PHONY: rtl-version
rtl-version:
	@mkdir -p $(RTL_WORK)
	$(VCS) -ID > $(RTL_WORK)/vcs_version.txt 2>&1
	@cat $(RTL_WORK)/vcs_version.txt
