#!/usr/bin/env bash
#-------------------------------------------------------------------------------
# Copyright (c) 2026 FPT Telecom. All rights reserved.
#
# This source code and the associated design are the proprietary
# and confidential information of FPT Telecom.
# Any unauthorized use, reproduction, or disclosure is strictly prohibited.
#-------------------------------------------------------------------------------
# Author          : Ho Khanh Linh
# Email           : linhhk26@fpt.com
# Created Date    : 2026-12-09
# Description     : Makes local/ftel_pad_cell.vh, the one-line definition of FTEL_PAD_ANA_CELL (the
#                   analog IO pad cell of the AFE pairs, HAS of the macro §4.3) from the local .env.
#
# Evolution History:
# ------------------------------------------------------------------------------
# Date         Version    Author        Description
# 2026-12-09   0.1        Ho Khanh Linh Initial creation.
#
# This section is not intended for routine updates or minor design changes.
# A new version is strictly reserved for major architectural shifts
# that require software modifications across different chip generations.
#-------------------------------------------------------------------------------
# Usage: gen_pad_cell.sh [<env file>]     default: $DPHY_RX_TOP_PATH/.env (or ../.env of this script)
# The output is read first by logical/filelist.f (PD flow) and by the FTEL_SIGNOFF lint. Design
# Compiler does not take +define+NAME=$VAR from a file list, hence this file. It holds a cell name of
# the library: it stays local and is never committed; this script holds no name.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${DPHY_RX_TOP_PATH:-$(cd "$HERE/.." && pwd)}"
ENV_FILE="${1:-$ROOT/.env}"
OUT="$ROOT/local/ftel_pad_cell.vh"

[ -f "$ENV_FILE" ] || { echo "gen_pad_cell.sh: $ENV_FILE not found" >&2; exit 2; }
cell="$(set -a; . "$ENV_FILE"; printf '%s' "${FTEL_PAD_ANA_CELL:-}")"
[ -n "$cell" ] || { echo "gen_pad_cell.sh: FTEL_PAD_ANA_CELL is not set in $ENV_FILE" >&2; exit 2; }
[[ "$cell" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || { echo "gen_pad_cell.sh: FTEL_PAD_ANA_CELL is not a plain identifier" >&2; exit 2; }

printf '`define FTEL_PAD_ANA_CELL %s\n' "$cell" > "$OUT"
echo "gen_pad_cell.sh: wrote $OUT"
