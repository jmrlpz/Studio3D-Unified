[CmdletBinding()]
param([switch]$Offline,[switch]$CoreOnly,[string]$PythonExe=$env:STUDIO3D_PYTHON)
$ErrorActionPreference='Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($Offline) {
        if (!(Test-Path -LiteralPath 'vendor/python' -PathType Container) -or
            !(Get-ChildItem -LiteralPath 'vendor/python' -Filter '*.whl' -File | Select-Object -First 1)) {
            throw 'Offline setup requires the separately provisioned, authorized vendor/python wheel cache.'
        }
        if (!$CoreOnly -and (!(Test-Path -LiteralPath 'vendor/npm' -PathType Container) -or
            !(Get-ChildItem -LiteralPath 'vendor/npm' -Filter '*.tgz' -File | Select-Object -First 1))) {
            throw 'Full offline setup requires the separately provisioned, authorized vendor/npm cache.'
        }
    }
    if (!(Test-Path -LiteralPath '.venv\Scripts\python.exe' -PathType Leaf)) {
        if ($PythonExe) { & $PythonExe -m venv .venv }
        elseif (Get-Command py.exe -ErrorAction SilentlyContinue) { & py.exe -3.13 -m venv .venv }
        else { & python.exe -m venv .venv }
        if ($LASTEXITCODE) { throw 'Install CPython 3.13 x64 first, then retry.' }
    }
    $py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    & $py -I -c "import sys;sys.exit(0 if sys.version_info[:2] == (3,13) else 1)"
    if ($LASTEXITCODE) { throw 'CPython 3.13 is required. Start in a new extracted folder.' }
    $pipArgs=@('--isolated','--disable-pip-version-check','--no-input','install','--require-hashes','--only-binary=:all:')
    if ($Offline) { $pipArgs+=@('--no-index','--find-links','vendor/python') }
    & $py -m pip @pipArgs -r requirements.lock
    if ($LASTEXITCODE) { throw 'Python setup failed. Verify the ZIP and the CPython architecture.' }
    if ($CoreOnly) {
        Write-Output 'Core installed: calculator, schemas, images, stdio and Blender native tools (with Blender). Use without -CoreOnly for browser, physics and full acceptance.'
        return
    }
    & node -e "const [a,b]=process.versions.node.split('.').map(Number); if(a<22||(a===22&&b<18))process.exit(1)"
    if ($LASTEXITCODE) { throw 'Install Node.js 22.18 or newer (with npm).' }
    $env:npm_config_update_notifier='false'
    $npmArgs=@('--cache','.npm-cache','--ignore-scripts','--no-audit','--no-fund')
    if ($Offline) {
        foreach($pkg in Get-ChildItem -LiteralPath 'vendor\npm' -Filter '*.tgz' -File) {
            & npm.cmd cache add @npmArgs --offline ('./vendor/npm/'+$pkg.Name)
            if ($LASTEXITCODE) { throw "Failed to stage verified local package: $($pkg.Name)" }
        }
        $npmArgs+='--offline'
    }
    & npm.cmd ci @npmArgs
    if ($LASTEXITCODE) { throw 'Node provisioning failed. Verify ZIP integrity and use the recommended Node/npm versions.' }
    & npm.cmd run build --ignore-scripts
    if ($LASTEXITCODE) { throw 'Browser compilation failed.' }
    & $py -m studio3d doctor
    if ($LASTEXITCODE) { Write-Warning 'Some host tools are not ready. See START-HERE.md. Core remains available.' }
} finally { Pop-Location }
