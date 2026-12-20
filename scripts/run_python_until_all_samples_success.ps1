param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("autochecker_metaop", "ours_metaop")]
    [string]$Method,
    [Parameter(Mandatory = $true)]
    [string]$SourceBatch,
    [string[]]$TaskIds,
    [string]$ControllerId = ("until-all-success-" + $Method + "-" + (Get-Date -Format "yyyyMMdd-HHmmss")),
    [ValidateRange(1, 1000000)]
    [int]$RoundsPerPhase = 15,
    [ValidateRange(1, 3600)]
    [int]$RetryDelaySeconds = 30,
    [switch]$Resume
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$python = "C:\Users\Lenovo\AppData\Local\Programs\Python\Python311\python.exe"
$runner = Join-Path $PSScriptRoot "first_success\run.py"
$outputRoot = Join-Path $repo "output\token"
$controllerRoot = Join-Path $outputRoot ($ControllerId + "-controller")
$statePath = Join-Path $controllerRoot "controller_state.json"
$keyName = if ($Method -eq "autochecker_metaop") { "FS_AUTOCHECKER_KEY" } else { "FS_OURS_PYTHON_KEY" }

if (-not (Test-Path -LiteralPath $python)) {
    throw "Python 3.11 not found: $python"
}
if (-not (Get-Item -Path "Env:$keyName" -ErrorAction SilentlyContinue)) {
    throw "Set `$env:$keyName in this terminal before running the script."
}

function Resolve-BatchPath([string]$batch) {
    if ([IO.Path]::IsPathRooted($batch)) {
        return [IO.Path]::GetFullPath($batch)
    }
    return [IO.Path]::GetFullPath((Join-Path $outputRoot $batch))
}

function Get-MethodRoot([string]$batch) {
    $root = Resolve-BatchPath $batch
    # Keep this as an array even when exactly one directory matches. Without
    # the outer @(...), PowerShell unwraps the result to a string and [0]
    # returns the drive letter (for example, "D") instead of the full path.
    $candidates = @(
        @(
            (Join-Path $root "python\$Method"),
            (Join-Path $root "python-$Method"),
            (Join-Path $root $Method)
        ) | Where-Object { Test-Path -LiteralPath $_ -PathType Container }
    )
    if ($candidates.Count -ne 1) {
        throw "Expected exactly one Python/$Method result root below ${root}: $($candidates -join ', ')"
    }
    return $candidates[0]
}

function Get-TaskRows([string]$batch) {
    $methodRoot = Get-MethodRoot $batch
    $rows = @()
    foreach ($taskDir in Get-ChildItem -LiteralPath $methodRoot -Directory |
            Where-Object { -not $_.Name.EndsWith(".preparing") } |
            Sort-Object Name) {
        $resultPath = Join-Path $taskDir.FullName "result.json"
        if (-not (Test-Path -LiteralPath $resultPath)) {
            continue
        }
        $result = Get-Content -LiteralPath $resultPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $rows += [pscustomobject]@{
            task_id = [string]$result.task_id
            status = [string]$result.status
            success = [bool]$result.success
            max_rounds = [int]$result.max_rounds
            candidate_count = [int]$result.candidate_count
            observed_total_tokens = if ($null -eq $result.observed_total_tokens) { $null } else { [long]$result.observed_total_tokens }
            usage_complete = [bool]$result.usage_complete
            result_path = $resultPath
        }
    }
    if ($rows.Count -eq 0) {
        throw "No result.json files found below $methodRoot"
    }
    return $rows
}

function Rows-ToState($rows) {
    return @($rows | ForEach-Object {
        [ordered]@{
            task_id = $_.task_id
            status = $_.status
            success = $_.success
            max_rounds = $_.max_rounds
            candidate_count = $_.candidate_count
            observed_total_tokens = $_.observed_total_tokens
            usage_complete = $_.usage_complete
            result_path = $_.result_path
        }
    })
}

function Save-State([hashtable]$state) {
    New-Item -ItemType Directory -Path $controllerRoot -Force | Out-Null
    $state.updated_at = (Get-Date).ToString("o")
    $temporary = $statePath + ".tmp"
    $state | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $temporary -Encoding UTF8
    Move-Item -LiteralPath $temporary -Destination $statePath -Force
}

if ($Resume) {
    if (-not (Test-Path -LiteralPath $statePath)) {
        throw "Cannot resume because controller state is missing: $statePath"
    }
    $saved = Get-Content -LiteralPath $statePath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ([string]$saved.method -ne $Method) {
        throw "Controller method mismatch: $($saved.method) != $Method"
    }
    $state = @{
        schema_version = 1
        controller_id = [string]$saved.controller_id
        method = [string]$saved.method
        selected_task_ids = if ($null -eq $saved.selected_task_ids) {
            @($saved.tasks | ForEach-Object { [string]$_.task_id })
        } else {
            @($saved.selected_task_ids | ForEach-Object { [string]$_ })
        }
        initial_source_batch = [string]$saved.initial_source_batch
        current_source_batch = [string]$saved.current_source_batch
        rounds_per_phase = [int]$saved.rounds_per_phase
        phases_completed = [int]$saved.phases_completed
        active_batch = if ($null -eq $saved.active_batch) { $null } else { [string]$saved.active_batch }
        active_source_batch = if ($null -eq $saved.active_source_batch) { $null } else { [string]$saved.active_source_batch }
        active_max_rounds = if ($null -eq $saved.active_max_rounds) { $null } else { [int]$saved.active_max_rounds }
        active_task_ids = @($saved.active_task_ids)
        status = [string]$saved.status
        tasks = @($saved.tasks)
        history = @($saved.history)
        created_at = [string]$saved.created_at
        updated_at = [string]$saved.updated_at
    }
    $RoundsPerPhase = $state.rounds_per_phase
} else {
    if (Test-Path -LiteralPath $statePath) {
        throw "Controller already exists. Use -Resume or choose another -ControllerId: $statePath"
    }
    $allInitialRows = @(Get-TaskRows $SourceBatch)
    if ($TaskIds.Count -gt 0) {
        $requested = @($TaskIds | Sort-Object -Unique)
        $available = @($allInitialRows | ForEach-Object { $_.task_id })
        $missing = @($requested | Where-Object { $_ -notin $available })
        if ($missing.Count -gt 0) {
            throw "Requested task IDs are missing from the source batch: $($missing -join ', ')"
        }
        $initialRows = @($allInitialRows | Where-Object { $_.task_id -in $requested })
    } else {
        $initialRows = $allInitialRows
    }
    $state = @{
        schema_version = 1
        controller_id = $ControllerId
        method = $Method
        selected_task_ids = @($initialRows | ForEach-Object { $_.task_id })
        initial_source_batch = $SourceBatch
        current_source_batch = $SourceBatch
        rounds_per_phase = $RoundsPerPhase
        phases_completed = 0
        active_batch = $null
        active_source_batch = $null
        active_max_rounds = $null
        active_task_ids = @()
        status = "running"
        tasks = Rows-ToState $initialRows
        history = @()
        created_at = (Get-Date).ToString("o")
        updated_at = (Get-Date).ToString("o")
    }
    Save-State $state
}

Set-Location -LiteralPath $repo
Write-Host "Controller: $ControllerId"
Write-Host "Method: $Method"
Write-Host "State: $statePath"
Write-Host "No global Token cap and no total round cap. Press Ctrl+C to stop safely."

while ($true) {
    if ($null -eq $state.active_batch) {
        $sourceRows = @(Get-TaskRows $state.current_source_batch |
            Where-Object { $_.task_id -in $state.selected_task_ids })
        if ($sourceRows.Count -eq 0) {
            throw "None of the selected tasks were found in source batch $($state.current_source_batch): $($state.selected_task_ids -join ', ')"
        }
        $unfinished = @($sourceRows | Where-Object { -not $_.success })
        $state.tasks = Rows-ToState $sourceRows
        if ($unfinished.Count -eq 0) {
            $state.status = "all_samples_success"
            Save-State $state
            Write-Host "All selected rules now have a fully correct Checker."
            Write-Host "Final source batch: $($state.current_source_batch)"
            Write-Host "State: $statePath"
            exit 0
        }

        $maximumRounds = ($unfinished | Measure-Object -Property max_rounds -Maximum).Maximum
        $nextRounds = [int]$maximumRounds + $RoundsPerPhase
        $phaseNumber = [int]$state.phases_completed + 1
        $phaseBatch = "{0}-phase{1:D4}-r{2}" -f $ControllerId, $phaseNumber, $nextRounds
        $state.active_batch = $phaseBatch
        $state.active_source_batch = $state.current_source_batch
        $state.active_max_rounds = $nextRounds
        $state.active_task_ids = @($unfinished.task_id)
        $state.status = "running_phase"
        Save-State $state
    }

    $arguments = @(
        "-B", $runner,
        "--suite", "python",
        "--methods", $Method,
        "--task-ids"
    ) + @($state.active_task_ids) + @(
        "--max-rounds", [string]$state.active_max_rounds,
        "--continue-failed-from", [string]$state.active_source_batch,
        "--parallel-groups", "1",
        "--batch", [string]$state.active_batch
    )
    if (Test-Path -LiteralPath (Resolve-BatchPath $state.active_batch)) {
        $arguments += "--resume"
    }

    Write-Host ""
    Write-Host "Running $Method phase $([int]$state.phases_completed + 1):"
    Write-Host "  source: $($state.active_source_batch)"
    Write-Host "  batch:  $($state.active_batch)"
    Write-Host "  cumulative round limit: $($state.active_max_rounds)"
    Write-Host "  tasks: $($state.active_task_ids -join ', ')"

    & $python @arguments
    $exitCode = $LASTEXITCODE
    $activePath = Resolve-BatchPath $state.active_batch
    $terminalRows = @()
    if (Test-Path -LiteralPath $activePath -PathType Container) {
        try {
            $terminalRows = @(Get-TaskRows $state.active_batch)
        } catch {
            Write-Warning $_.Exception.Message
        }
    }
    $terminalIds = @($terminalRows | Where-Object { $_.status -in @("success", "exhausted") } | ForEach-Object { $_.task_id })
    $phaseComplete = @($state.active_task_ids | Where-Object { $_ -notin $terminalIds }).Count -eq 0

    if ($phaseComplete) {
        $state.history += [ordered]@{
            phase = [int]$state.phases_completed + 1
            source_batch = $state.active_source_batch
            batch = $state.active_batch
            max_rounds = $state.active_max_rounds
            exit_code = $exitCode
            tasks = Rows-ToState $terminalRows
            completed_at = (Get-Date).ToString("o")
        }
        $state.current_source_batch = $state.active_batch
        $state.phases_completed = [int]$state.phases_completed + 1
        $state.active_batch = $null
        $state.active_source_batch = $null
        $state.active_max_rounds = $null
        $state.active_task_ids = @()
        $state.tasks = Rows-ToState $terminalRows
        $state.status = "phase_complete"
        Save-State $state
        continue
    }

    if ($exitCode -eq 2) {
        $state.status = "retrying_recoverable_error"
        if ($terminalRows.Count -gt 0) {
            $state.tasks = Rows-ToState $terminalRows
        }
        Save-State $state
        Write-Warning "Recoverable stream/usage interruption. Retrying the same phase in $RetryDelaySeconds seconds."
        Start-Sleep -Seconds $RetryDelaySeconds
        continue
    }

    $state.status = "stopped_on_error"
    $state.last_exit_code = $exitCode
    if ($terminalRows.Count -gt 0) {
        $state.tasks = Rows-ToState $terminalRows
    }
    Save-State $state
    throw "Phase failed with non-recoverable exit code $exitCode. Fix the reported error, then rerun this controller with -Resume."
}
