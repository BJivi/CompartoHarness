param(
    [string[]]$Files,
    [string]$Root = ".func-circuit",
    [string]$Manifest = "circuit.manifest.json",
    [string]$Python = "python"
)
$ErrorActionPreference = "Stop"
$PythonFiles = @($Files | Where-Object { $_ -match '\.py$' })
$JsFiles = @($Files | Where-Object { $_ -match '\.(js|jsx|mjs|cjs|ts|tsx)$' })
$CppFiles = @($Files | Where-Object { $_ -match '\.(cpp|cc|cxx|hpp|hh|hxx|h)$' })
$GoFiles = @($Files | Where-Object { $_ -match '\.go$' })
$RustFiles = @($Files | Where-Object { $_ -match '\.rs$' })
if ($PythonFiles.Count -gt 0) { & $Python "$Root/verifier/cc_python.py" --files $PythonFiles; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }
if ($JsFiles.Count -gt 0) { & node "$Root/verifier/cc_js.mjs" --files $JsFiles; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }
if ($CppFiles.Count -gt 0) { & $Python "$Root/verifier/cc_cpp.py" --files $CppFiles; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }
if ($GoFiles.Count -gt 0) { & $Python "$Root/verifier/cc_go.py" --files $GoFiles; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }
if ($RustFiles.Count -gt 0) { & $Python "$Root/verifier/cc_rust.py" --files $RustFiles; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }
if (Test-Path $Manifest) {
    & $Python "$Root/verifier/check_circuit.py" --manifest $Manifest --repo-root .
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $Python "$Root/visualizer/build_html.py" --manifest $Manifest --out circuit-diagram.html
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
