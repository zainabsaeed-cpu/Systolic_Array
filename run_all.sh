#!/usr/bin/env bash

set -u

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR" || exit 1

# Add Python's user-site directory explicitly. This is needed in some shells
# where the normal Python 3.13 user-site path is not included automatically.
NUMPY_USER_SITE="$(python3 -c 'import site; print(site.getusersitepackages())' 2>/dev/null)"
if [ -n "$NUMPY_USER_SITE" ] && [ -d "$NUMPY_USER_SITE" ]; then
    export PYTHONPATH="$NUMPY_USER_SITE${PYTHONPATH:+:$PYTHONPATH}"
fi

python_ok=FAIL
large_ok=FAIL
sv_ok=FAIL

echo "=== Python 4x4 test ==="
if python3 test_systolic_array.py; then
    python_ok=PASS
fi

echo
echo "=== Python 10x784 by 784x1 tiled test ==="
large_output="$(python3 control_unit.py 2>&1)"
large_status=$?
printf "%s\n" "$large_output"
if [ "$large_status" -eq 0 ] && printf "%s" "$large_output" | grep -q "Tiled result shape: (10, 1)" && printf "%s" "$large_output" | grep -q "NumPy match: True"; then
    large_ok=PASS
fi

echo
echo "=== SystemVerilog testbench ==="
if command -v iverilog >/dev/null 2>&1 && command -v vvp >/dev/null 2>&1; then
    sv_output=""
    if iverilog -g2012 -s systolic_array_tb -o systolic_array_tb.out pe.sv systolic_array.sv systolic_array_tb.sv &&
       sv_output="$(vvp systolic_array_tb.out 2>&1)"; then
        printf "%s\n" "$sv_output"
        if printf "%s" "$sv_output" | grep -q "SystemVerilog 4x4 check: PASS"; then
            sv_ok=PASS
        fi
    fi
else
    echo "FAIL: iverilog or vvp is not installed"
fi

echo
echo "=== Summary ==="
echo "Python 4x4 NumPy test: $python_ok"
echo "Python 10x784 by 784x1 test: $large_ok"
echo "SystemVerilog 4x4 self-check: $sv_ok"

cycle_count="$(printf "%s" "$large_output" | awk '/^Cycle count:/ {print $3}')"
utilisation="$(printf "%s" "$large_output" | awk '/^PE utilisation:/ {print $3}')"
speed_up="$(printf "%s" "$large_output" | awk '/^Speed-up:/ {print $2}')"
echo "Tiled 10x784 array cycles: ${cycle_count:-unknown}"
echo "PE utilisation: ${utilisation:-unknown}"
echo "Sequential baseline: 7840 cycles"
echo "Speed-up: ${speed_up:-unknown}"

if [ "$python_ok" = PASS ] && [ "$large_ok" = PASS ] && [ "$sv_ok" = PASS ]; then
    exit 0
fi
exit 1
