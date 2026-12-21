$ErrorActionPreference = "Stop"
$Interpreter = Join-Path $PSScriptRoot ".venv/Scripts/python.exe"
if (!(Test-Path -LiteralPath $Interpreter)) { throw "Run Setup.ps1 first" }
& $Interpreter -c "import sys; sys.path.insert(0,sys.argv.pop(1)); from studio3d.__main__ import main; sys.exit(main())" $PSScriptRoot @args
exit $LASTEXITCODE
