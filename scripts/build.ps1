param(
    [string]$Moon,
    [string]$Python = 'python',
    [switch]$Offline,
    [switch]$Test,
    [string]$TargetDir
)

$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$originalMoonHome = $env:MOON_HOME
$originalMoonWork = $env:MOON_WORK
$originalRegistryApi = $env:MOON_REGISTRY_API

if (!$Moon) {
    $command = Get-Command moon -ErrorAction SilentlyContinue
    if (!$command) {
        throw 'MoonBit toolchain missing. Put moon on PATH or pass -Moon with its absolute path.'
    }
    $Moon = $command.Source
}
$Moon = (Get-Command $Moon -ErrorAction Stop).Source
$toolRoot = Split-Path -Parent (Split-Path -Parent $Moon)
if (!$TargetDir) { $TargetDir = Join-Path $project '_build' }
$TargetDir = [IO.Path]::GetFullPath($TargetDir)

Push-Location -LiteralPath $project
try {
    if ($Test) {
        & $Python (Join-Path $PSScriptRoot 'license_audit.py')
        if ($LASTEXITCODE -ne 0) { throw 'Release asset license inventory failed.' }
        & $Python (Join-Path $PSScriptRoot 'license_audit_test.py')
        if ($LASTEXITCODE -ne 0) { throw 'License regression tests failed.' }
        & $Python (Join-Path $PSScriptRoot 'font_origin_test.py')
        if ($LASTEXITCODE -ne 0) { throw 'Fixture origin checks failed.' }
    }
    $helper = Join-Path $PSScriptRoot 'pin-mooncakes.py'
    if ($Offline) { & $Python $helper --offline } else { & $Python $helper }
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare pinned Mooncakes dependencies.' }
    if (Test-Path -LiteralPath (Join-Path $toolRoot 'lib/core')) {
        $env:MOON_HOME = $toolRoot
    }
    $env:MOON_WORK = Join-Path $project '.work/moon.work'
    $env:MOON_REGISTRY_API = '1'
    if (!$Offline) {
        # Resolve metadata once. Frozen builds consume the hash-checked ZIP contents.
        & $Moon update
        if ($LASTEXITCODE -ne 0) { throw 'Could not cache Mooncakes metadata. Rerun online before using -Offline.' }
    }
    if ($Test) {
        & $Moon check --target js --frozen --deny-warn --target-dir $TargetDir
        if ($LASTEXITCODE -ne 0) { throw 'Strict check failed. For a new toolchain, prepare dependencies once without -Offline.' }
        & $Moon test --target js --frozen --deny-warn --target-dir $TargetDir -p WeiR-h/pdftextguard
        if ($LASTEXITCODE -ne 0) { throw 'MoonBit tests failed.' }
    }
    & $Moon build --target js --release --frozen --deny-warn --target-dir $TargetDir 'cmd/pdftextguard'
    if ($LASTEXITCODE -ne 0) { throw 'MoonBit build failed.' }

    $artifact = Join-Path $TargetDir 'js/release/build/cmd/pdftextguard/pdftextguard.js'
    $manifest = Get-Content -Raw -LiteralPath (Join-Path $project 'moon.mod')
    if ($manifest -notmatch '(?m)^version = "([0-9.]+)"$') { throw 'Missing module version.' }
    $version = "v$($Matches[1])"
    $actual = & node $artifact --version
    if ($LASTEXITCODE -ne 0 -or $actual -ne "PDFTextGuard $version") {
        throw 'Built CLI version does not match moon.mod.'
    }
    $dist = Join-Path $project 'dist'
    New-Item -ItemType Directory -Path $dist -Force | Out-Null
    $filename = "pdftextguard-$version.cjs"
    $entry = Join-Path $dist $filename
    [IO.File]::WriteAllBytes($entry, [IO.File]::ReadAllBytes($artifact))
    if ($Test) {
        & $Python (Join-Path $PSScriptRoot 'license_audit.py') --metadata $entry
        if ($LASTEXITCODE -ne 0) { throw 'Actual font metadata differs from its reviewed license.' }
    }
    foreach ($document in @('LICENSE', 'THIRD_PARTY.md', 'LICENSE-APACHE-2.0', 'LICENSE-MOONBIT-CORE-NOTICE')) {
        [IO.File]::WriteAllBytes((Join-Path $dist $document), [IO.File]::ReadAllBytes((Join-Path $project $document)))
    }
    $digest = (Get-FileHash -Algorithm SHA256 -LiteralPath $entry).Hash.ToLowerInvariant()
    "$digest  $filename" | Set-Content -LiteralPath (Join-Path $dist 'SHA256SUMS') -Encoding utf8NoBOM
    Write-Output $entry
} finally {
    $env:MOON_HOME = $originalMoonHome
    $env:MOON_WORK = $originalMoonWork
    $env:MOON_REGISTRY_API = $originalRegistryApi
    Pop-Location
}
