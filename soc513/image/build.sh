#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
unset LD_LIBRARY_PATH
make arm
bash image/kernel.sh
bash image/finish.sh "$(cat build/current)"
