param([ValidateSet('open','export','close')][string]$Action='open',[ValidateSet('back','front','lapel')][string]$Image='back')
$ErrorActionPreference = 'Stop'
$scriptName = switch ($Action) { 'open' { 'ps_open_local_probe.jsx' } 'export' { 'ps_export_local_probe.jsx' } 'close' { 'ps_close_local_probes.jsx' } }
$scriptPath = Join-Path $PSScriptRoot $scriptName
$photoshopProbe = New-Object -ComObject Photoshop.Application
$photoshopProbe.DoJavaScriptFile($scriptPath,@($Image))
