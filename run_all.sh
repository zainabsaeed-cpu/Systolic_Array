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
ctrl_ok=FAIL
digit_py_ok=FAIL
digit_sv_ok=FAIL

echo "=== Python unit tests ==="
if python3 test_systolic_array.py; then
    python_ok=PASS
fi

echo
echo "=== Python tiled tests (10x784 by 784x1, 64x64 by 64x64) ==="
large_output="$(python3 control_unit.py 2>&1)"
large_status=$?
printf "%s\n" "$large_output"
if [ "$large_status" -eq 0 ] && printf "%s" "$large_output" | grep -q "All tiled examples match NumPy: True"; then
    large_ok=PASS
fi

echo
echo "=== SystemVerilog testbench ==="
if command -v iverilog >/dev/null 2>&1 && command -v vvp >/dev/null 2>&1; then
    sv_output=""
    if iverilog -g2012 -s systolic_array_tb -o systolic_array_tb.out pe.sv systolic_array.sv systolic_array_tb.sv &&
       sv_output="$(vvp systolic_array_tb.out 2>&1)"; then
        printf "%s\n" "$sv_output"
        if printf "%s" "$sv_output" | grep -q "SystemVerilog pipelined check: PASS"; then
            sv_ok=PASS
        fi
    fi
else
    echo "FAIL: iverilog or vvp is not installed"
fi

echo
echo "=== SystemVerilog tiling controller (whole matrix multiply in hardware) ==="
if command -v iverilog >/dev/null 2>&1 && command -v vvp >/dev/null 2>&1; then
    ctrl_output=""
    if iverilog -g2012 -s tiled_matmul_tb -o tiled_matmul_tb.out pe.sv systolic_array.sv tiled_matmul.sv tiled_matmul_tb.sv &&
       ctrl_output="$(vvp tiled_matmul_tb.out 2>&1)"; then
        printf "%s\n" "$ctrl_output"
        if printf "%s" "$ctrl_output" | grep -q "SystemVerilog tiled controller check: PASS"; then
            ctrl_ok=PASS
        fi
    fi
fi

echo
echo "=== Digit classifier on the Python array model ==="
digit_output="$(python3 digit_classifier.py 2>&1)"
digit_status=$?
printf "%s\n" "$digit_output"
if [ "$digit_status" -eq 0 ] && printf "%s" "$digit_output" | grep -q "Digit classifier check: PASS"; then
    digit_py_ok=PASS
fi

echo
echo "=== Digit classifier on the SystemVerilog design ==="
if [ "$digit_py_ok" = PASS ] && command -v iverilog >/dev/null 2>&1 && command -v vvp >/dev/null 2>&1; then
    digit_sv_output=""
    if iverilog -g2012 -s digit_classifier_tb -o digit_classifier_tb.out pe.sv systolic_array.sv tiled_matmul.sv digit_classifier_tb.sv &&
       digit_sv_output="$(vvp digit_classifier_tb.out 2>&1)"; then
        printf "%s\n" "$digit_sv_output"
        if printf "%s" "$digit_sv_output" | grep -q "SystemVerilog digit classifier check: PASS"; then
            digit_sv_ok=PASS
        fi
    fi
fi

echo
echo "=== Summary ==="
echo "Python unit tests: $python_ok"
echo "Python tiled NumPy tests: $large_ok"
echo "SystemVerilog pipelined self-check: $sv_ok"
echo "SystemVerilog tiling controller check: $ctrl_ok"
echo "Python digit classifier: $digit_py_ok"
echo "SystemVerilog digit classifier: $digit_sv_ok"
printf "%s\n" "$large_output" | grep "^Summary"
printf "%s\n" "$digit_output" | grep -E "^(Digits total|Accuracy)"

if [ "$python_ok" = PASS ] && [ "$large_ok" = PASS ] && [ "$sv_ok" = PASS ] && [ "$ctrl_ok" = PASS ] &&
   [ "$digit_py_ok" = PASS ] && [ "$digit_sv_ok" = PASS ]; then
    exit 0
fi
exit 1
