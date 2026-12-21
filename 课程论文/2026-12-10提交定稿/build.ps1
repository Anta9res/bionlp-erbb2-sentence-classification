param([string]$LocalProfile)
$ErrorActionPreference = 'Stop'
$texRoot = 'E:\Users\LENOVO\AppData\Local\Programs\MiKTeX'
$env:MIKTEX_USERINSTALL = $texRoot
$env:MIKTEX_USERCONFIG = 'E:\Users\LENOVO\AppData\Roaming\MiKTeX'
$env:MIKTEX_USERDATA = 'E:\Users\LENOVO\AppData\Local\MiKTeX'
if ($LocalProfile) {
    $profileRoot = (Resolve-Path -LiteralPath $LocalProfile).Path
    $env:MIKTEX_USERSTARTUPFILE = Join-Path $profileRoot 'miktexstartup.ini'
    $env:MIKTEX_USERCONFIG = Join-Path $profileRoot 'config'
    $env:MIKTEX_USERDATA = Join-Path $profileRoot 'data'
}
$env:Path = "$texRoot\miktex\bin\x64;" + $env:Path
$sourceDir = Join-Path $PSScriptRoot '源文件'
$buildDir = Join-Path $PSScriptRoot '编译产物'
New-Item -ItemType Directory -Path $buildDir -Force | Out-Null
Push-Location $sourceDir
try {
    foreach ($pass in 1..2) {
        $buildLog = Join-Path $buildDir "build-$pass.log"
        & "$texRoot\miktex\bin\x64\xelatex.exe" --disable-installer -interaction=nonstopmode -halt-on-error "-output-directory=$buildDir" main.tex *> $buildLog
        if ($LASTEXITCODE -ne 0) {
            Get-Content -LiteralPath $buildLog -Tail 35
            throw "XeLaTeX pass $pass failed"
        }
    }
    Copy-Item -LiteralPath (Join-Path $buildDir 'main.pdf') -Destination (Join-Path $PSScriptRoot 'main.pdf')
    Get-Item -LiteralPath (Join-Path $PSScriptRoot 'main.pdf') | Select-Object FullName,Length
} finally {
    Pop-Location
}

