param([Parameter(Mandatory)][string]$Job,[string]$Python="python",[switch]$BuildRvt,[string]$Revit,[string]$Template)
$ErrorActionPreference="Stop"
$Job=(Resolve-Path -LiteralPath $Job).Path
Push-Location $PSScriptRoot
try {
 $dest=Join-Path $PSScriptRoot ("output/job-"+[guid]::NewGuid())
 & $Python -m studio.feedback $dest --job $Job
 if($LASTEXITCODE){throw "Job failed"}
 Write-Output $dest
 $m=Get-Content "$dest/manifest.json" -Raw | ConvertFrom-Json
 if($m.status -eq "no_solution"){Write-Warning "No feasible candidate; Revit skipped";return}
 if($m.status -ne "feasible"){throw "Unknown job status"}
 if($BuildRvt){
  $run=New-Item -Type Directory "$dest/revit"
  Copy-Item "$dest/selected.tsv" "$run/scene.tsv"
  if((Get-FileHash "$run/scene.tsv").Hash -ne $m.sha256.'selected.tsv'){throw "Scene digest mismatch"}
  Copy-Item revit/dsl/Native.cs,revit/Native.addin,revit/Launch.ps1 $run.FullName
  & "$run/Launch.ps1" -Revit $Revit -Template $Template
  if((Get-Content "$run/Check-*/result.txt" -ErrorAction Stop) -ne "PASS"){throw "Revit validation failed"}
  $check=(Get-Item "$run/Check-*").FullName
  & $Python -m studio.bind $dest $check
  if($LASTEXITCODE){throw "Binding failed"}
  Copy-Item "$check/Preview*.jpg" "$dest/revit.jpg" -ErrorAction SilentlyContinue
 }
} finally {Pop-Location}
