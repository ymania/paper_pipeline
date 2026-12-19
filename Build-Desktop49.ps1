# Current entry point uses the 0.50 lab assets. For 0.49 check out commit 6797d55.
param([string]$Python="python")
& "$PSScriptRoot/Build-Desktop50.ps1" -Python $Python
