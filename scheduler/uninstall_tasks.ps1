<# Removes the whatif-factory scheduled tasks.  powershell -ExecutionPolicy Bypass -File scheduler\uninstall_tasks.ps1 #>
$ErrorActionPreference = "Continue"
foreach ($n in "WhatIf-Build", "WhatIf-Post", "WhatIf-Analytics") {
    if (Get-ScheduledTask -TaskPath "\WhatIf\" -TaskName $n -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskPath "\WhatIf\" -TaskName $n -Confirm:$false
        Write-Host "removed $n"
    }
}
