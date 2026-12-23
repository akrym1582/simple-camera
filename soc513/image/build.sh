#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
unset LD_LIBRARY_PATH
export PROFILE=${1:-inspection}
case "$PROFILE" in inspection|bench|panel) ;; *) exit 2;; esac
make arm
bash image/kernel.sh
bash image/finish.sh "$(cat build/current)"
