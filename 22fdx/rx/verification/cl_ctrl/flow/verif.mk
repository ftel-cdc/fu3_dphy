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
