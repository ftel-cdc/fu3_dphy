#-------------------------------------------------------------------------------
# verif.mk of a design root, written by verification/flow/make_root.py: the shared recipes of 22fdx/rx.
#-------------------------------------------------------------------------------
ifneq ($(wildcard $(ROOT)/unit.json),)
ifneq ($(wildcard $(DPHY_RX_ROOT)/verification/flow/verif.mk),)
include $(DPHY_RX_ROOT)/verification/flow/verif.mk
else
$(warning verification targets off: DPHY_RX_ROOT=$(DPHY_RX_ROOT) is not 22fdx/rx; source work/flow_env.sh)
endif
endif

#-------------------------------------------------------------------------------
# Verification branch of cfg_status: the three configurations of schemas/final_config.json
# (verification_configurations), (PARA_NUM_LANES, PARA_CNT_WIDTH) = (4, 8), (2, 3), (1, 1), with
# PARA_LANE_SEL_W derived by the bench. Each runs a shared target with the defines of the bench
# added to VCS and its own WORK = work/cfg_<n>_<w>.
#-------------------------------------------------------------------------------
CFS_CONFIGS := 4_8 2_3 1_1
CFS_DEFS     = +define+CFS_NUM_LANES=$${c%_*} +define+CFS_CNT_WIDTH=$${c/*_/}

.PHONY: tb-compile-configs regression-configs

##H tb-compile-configs  tb-compile at (4, 8), (2, 3), (1, 1) -> work/cfg_<n>_<w>/contract/
tb-compile-configs:
	@for c in $(CFS_CONFIGS) ; do \
	    echo "== tb-compile PARA_NUM_LANES $${c%_*} PARA_CNT_WIDTH $${c/*_/}" ; \
	    $(MAKE) --no-print-directory tb-compile VCS="$(VCS) $(CFS_DEFS)" WORK=$(ROOT)/work/cfg_$$c || exit 1 ; \
	done

##H regression-configs  dut-compile, regression per configuration -> work/regression_configs.txt
regression-configs:
	@mkdir -p $(WORK) ; : > $(WORK)/regression_configs.txt ; fail=0 ; \
	for c in $(CFS_CONFIGS) ; do \
	    echo "== dut-compile regression PARA_NUM_LANES $${c%_*} PARA_CNT_WIDTH $${c/*_/}" ; \
	    mkdir -p $(ROOT)/work/cfg_$$c/sim ; : > $(ROOT)/work/cfg_$$c/sim/regression.txt ; \
	    $(MAKE) --no-print-directory dut-compile regression VCS="$(VCS) $(CFS_DEFS)" \
	        WORK=$(ROOT)/work/cfg_$$c || fail=1 ; \
	    if [ -s $(ROOT)/work/cfg_$$c/sim/regression.txt ] ; then \
	        sed "s/^/cfg_$$c /" $(ROOT)/work/cfg_$$c/sim/regression.txt >> $(WORK)/regression_configs.txt ; \
	    else \
	        echo "cfg_$$c - FAIL (no test ran: work/cfg_$$c/sim/compile.log)" >> $(WORK)/regression_configs.txt ; \
	    fi ; \
	done ; \
	cat $(WORK)/regression_configs.txt ; exit $$fail
