#!/usr/bin/env bats

setup() {
    installer="$BATS_TEST_DIRNAME/../install.sh"
}

@test "can read help outside the project directory" {
    cd "$BATS_TEST_TMPDIR"
    run "$installer" --help
    [ "$status" -eq 0 ]
    [[ "$output" == *"SoberPro"* ]]
}

@test "rejects missing interpreter before install" {
    run env PYTHON=/nonexistent/python "$installer"
    [ "$status" -ne 0 ]
    [[ "$output" == *"Python"* ]]
}

@test "rejects unknown arguments" {
    run "$installer" --no-such-option
    [ "$status" -ne 0 ]
}

@test "archive installer runs from a path with spaces and rejects the wrong tar" {
    out="$BATS_TEST_TMPDIR/release files"
    run python3 -B "$BATS_TEST_DIRNAME/../build_release.py" --output "$out"
    [ "$status" -eq 0 ]
    run sh "$out/install-soberpro.sh" --help
    [ "$status" -eq 0 ]
    [[ "$output" == *"SoberPro"* ]]
    for tarball in "$out"/*.tar; do
        printf x >> "$tarball"
    done
    run sh "$out/install-soberpro.sh" --help
    [ "$status" -ne 0 ]
    [[ "$output" == *"SHA-256"* ]]
}
