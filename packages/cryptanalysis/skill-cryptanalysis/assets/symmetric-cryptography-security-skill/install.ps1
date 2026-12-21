param(
    [string]$Destination = ""
)

$ErrorActionPreference = "Stop"
$Source = (Resolve-Path (Join-Path $PSScriptRoot ".")).Path
if ([string]::IsNullOrWhiteSpace($Destination)) {
    $codexHome = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME ".codex" }
    $Destination = Join-Path $codexHome "skills\symmetric-cryptography-security-skill"
}
$Destination = [System.IO.Path]::GetFullPath($Destination)
if ($Destination.TrimEnd('\') -eq $Source.TrimEnd('\') -or $Destination.StartsWith($Source.TrimEnd('\') + '\', [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Destination must not be the source package or one of its children."
}

$Parent = Split-Path -Parent $Destination
New-Item -ItemType Directory -Force -Path $Parent | Out-Null
if (Test-Path $Destination) {
    Remove-Item -Recurse -Force $Destination
}
Copy-Item -Recurse -Force $Source $Destination
Write-Output "Installed symmetric-cryptography-security-skill to $Destination"
