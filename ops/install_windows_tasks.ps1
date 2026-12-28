# Start the validator, miner and feed at logon and keep them up. Run this yourself; it changes Windows
# scheduled tasks. Remove them again with:  .\ops\install_windows_tasks.ps1 -Remove
param([int]$Netuid, [string]$Network = "test", [switch]$Remove)
$repo = (Split-Path $PSScriptRoot -Parent) -replace '\\', '/'
$wslRepo = '/mnt/' + $repo.Substring(0, 1).ToLower() + $repo.Substring(2)
$py = '~/bt-venv/bin/python'
$services = @{
  validator = "$py neurons/validator.py --network $Network --netuid $Netuid --wallet sunbar"
  miner     = "$py neurons/miner.py --network $Network --netuid $Netuid --wallet sunbar_miner"
  feed      = "$py -m sunbar.feed --ledger data/ledger-$Network-$Netuid.db --port 8000"
}
foreach ($name in $services.Keys) {
  $task = "Sunbar-$name"
  if ($Remove) { Unregister-ScheduledTask -TaskName $task -Confirm:$false -ErrorAction SilentlyContinue; continue }
  if (-not $Netuid) { throw "give -Netuid" }
  $action = New-ScheduledTaskAction -Execute "wsl.exe" -Argument "-e bash -lc `"cd '$wslRepo' && ops/run_service.sh $name $($services[$name])`""
  $trigger = New-ScheduledTaskTrigger -AtLogOn
  $settings = New-ScheduledTaskSettingsSet -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)
  Register-ScheduledTask -TaskName $task -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
  Write-Output "installed $task"
}
if (-not $Remove) { Write-Output "Also turn off sleep while the run lasts: Settings > System > Power & sleep." }
