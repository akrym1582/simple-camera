#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
unset LD_LIBRARY_PATH
export PROFILE=${1:-inspection}
export BOARD=513
case "$PROFILE" in
    panel516) BOARD=516; PROFILE=panel ;;
    panel517) BOARD=517; PROFILE=panel ;;
    inspection|bench|panel) ;;
    *) exit 2 ;;
esac
make arm
bash image/kernel.sh
bash image/finish.sh "$(cat build/current)"
