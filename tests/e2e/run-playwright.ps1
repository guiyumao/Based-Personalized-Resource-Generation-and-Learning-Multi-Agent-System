$ErrorActionPreference = 'Stop'
Set-Location (Resolve-Path (Join-Path $PSScriptRoot '../..'))
$runRoot = 'artifacts/playwright-test-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
python scripts/run_no_cost_tests.py --run-root $runRoot --allow-port 18206 --allow-port 15187 --timeout 360 -- tests/e2e/playwright_runtime.py
exit $LASTEXITCODE
