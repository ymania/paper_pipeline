$ErrorActionPreference="Stop"
cd $PSScriptRoot
$bin="$env:REVIT2024_DIR"
$c="$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $c /nologo /target:library /out:Studio.dll "/reference:$bin\RevitAPI.dll" "/reference:$bin\RevitAPIUI.dll" "/reference:$env:windir\Microsoft.NET\Framework64\v4.0.30319\WPF\WindowsBase.dll" Editor.cs Studio.cs
if($LASTEXITCODE){throw 'compile'}
& $c /nologo /target:winexe /out:Preview.exe Editor.cs
if($LASTEXITCODE){throw 'preview'}
Start-Process .\Preview.exe -WindowStyle Hidden -Wait

