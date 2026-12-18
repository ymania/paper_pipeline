param([Parameter(Mandatory)][string]$Config,[string]$Python="python",[switch]$BuildRvt,[string]$Revit,[string]$Template)
$ErrorActionPreference="Stop"
$Config=(Resolve-Path -LiteralPath $Config).Path
Push-Location $PSScriptRoot
try {
 $dest=Join-Path $PSScriptRoot ("output/dsl-"+[guid]::NewGuid())
 & $Python -m studio.dsl $Config $dest
 if($LASTEXITCODE){throw "DSL rejected"}
 Write-Output $dest
 if($BuildRvt){
  Copy-Item revit/dsl/Native.cs,revit/Native.addin,revit/Launch.ps1 $dest
  & "$dest/Launch.ps1" -Revit $Revit -Template $Template
  if((Get-Content "$dest/Check-*/result.txt") -ne "PASS"){throw "Revit validation failed"}
 }
} finally {Pop-Location}
