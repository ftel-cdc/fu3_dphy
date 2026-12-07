#-------------------------------------------------------------------------------
# rtl.mk: recipes of the RTL branch of the unit cl_ctrl (Block No. 2, Clock Lane Control). The RTL is
# verified in place (RULE_DELTA RD-20): src/rtl/ and src/reuse/ are read-only copies of digital/logical/,
# so there is no Phase 3R and these recipes only read the RTL. Included by the root Makefile, which
# defines ROOT, WORK, VCS and PYTHON. Every EDA call is a recipe line of this file: make -n <target>
# prints it. Logs, exit codes and the VCS work files go under work/rtl. Run from the design root, under
# a login shell:
#   bash -lc 'cd <design root> && make rtl-lint'
# Synthesis: by the flows of the IP (no synthesis target here). No parameter: one configuration.
#-------------------------------------------------------------------------------
RTL_DIR      := src/rtl
RTL_WORK     := $(WORK)/rtl
RTL_TOP      := m_ftel_dphy_rx_cl_ctrl
RTL_FILELIST := $(RTL_DIR)/filelist.f
RTL_MODULES  := $(RTL_TOP)

RTL_LINT_OPT := -sverilog +lint=all,noVCDE -timescale=1ns/1ps -noIncrComp
RTL_ELAB_OPT := -sverilog -timescale=1ns/1ps -noIncrComp

# Sources of the lint run, paths from the design root: the whole filelist, the two packages first.
RTL_SRC_m_ftel_dphy_rx_cl_ctrl := -f $(RTL_FILELIST)

# Lint of one module ($(1)): VCS compiles and elaborates it with +lint=all as the top; the log
# goes to work/rtl/lint_$(1).log and the exit code of VCS to work/rtl/lint_$(1).rc (0 when VCS
# reports no error). The target fails when the exit code is not 0.
define RTL_LINT_RUN
@mkdir -p $(RTL_WORK)
$(VCS) $(RTL_LINT_OPT) -top $(1) $(RTL_SRC_$(1)) -Mdir=$(RTL_WORK)/lint_$(1).csrc -o $(RTL_WORK)/lint_$(1).simv -l $(RTL_WORK)/lint_$(1).log > /dev/null 2>&1 ; echo $$? > $(RTL_WORK)/lint_$(1).rc
@echo "rtl-lint-$(1): VCS exit $$(cat $(RTL_WORK)/lint_$(1).rc), Lint-[ lines $$(grep -c '^Lint-\[' $(RTL_WORK)/lint_$(1).log), log $(RTL_WORK)/lint_$(1).log"
@test "$$(cat $(RTL_WORK)/lint_$(1).rc)" = 0
endef

##H rtl-lint-m_ftel_dphy_rx_cl_ctrl  lint of the module with the two packages of src/reuse/
.PHONY: rtl-lint-m_ftel_dphy_rx_cl_ctrl
rtl-lint-m_ftel_dphy_rx_cl_ctrl:
	$(call RTL_LINT_RUN,m_ftel_dphy_rx_cl_ctrl)

##H rtl-lint  lint of the module, then work/rtl/lint_summary.txt
.PHONY: rtl-lint
rtl-lint:
	-$(MAKE) --no-print-directory rtl-lint-m_ftel_dphy_rx_cl_ctrl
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

# Elaboration: VCS elaborates the top (log work/rtl/elab.log, exit code work/rtl/elab.rc).
# RTL_ELAB_DEBUG adds read access only, so that the elaborated simv can list its instances through
# UCLI; the simv runs no simulation time (the UCLI input ends with quit before any run) and its stdin
# is /dev/null, so it cannot wait for input. Its output goes to work/rtl/elab_hier.log;
# work/rtl/elab_hierarchy.txt gets the top-level modules of the VCS log and the instance tree, one
# instance per line, indented by depth.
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

##H rtl-version  VCS -ID into work/rtl/vcs_version.txt
.PHONY: rtl-version
rtl-version:
	@mkdir -p $(RTL_WORK)
	$(VCS) -ID > $(RTL_WORK)/vcs_version.txt 2>&1
	@cat $(RTL_WORK)/vcs_version.txt
