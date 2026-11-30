$artifexRoot = Split-Path -Parent $PSScriptRoot
$artifexSessionDir = Join-Path $artifexRoot 'storage/dev'
$artifexSessionFile = Join-Path $artifexSessionDir 'session.json'

function Open-ArtifexDevLock {
    New-Item -ItemType Directory -Path $artifexSessionDir -Force | Out-Null
    $lockFile = Join-Path $artifexSessionDir 'session.lock'
    [IO.File]::Open($lockFile, 'OpenOrCreate', 'ReadWrite', 'None')
}

function Get-ArtifexDevSession {
    if (Test-Path -LiteralPath $artifexSessionFile) {
        (Get-Content -LiteralPath $artifexSessionFile -Raw | ConvertFrom-Json).processes
    }
}

function Get-ArtifexDevProcess($entry) {
    $process = Get-Process -Id ([int]$entry.id) -ErrorAction SilentlyContinue
    if ($process -and $process.StartTime -and $process.StartTime.ToFileTimeUtc().ToString() -eq $entry.startedAt) {
        $process
    }
}
