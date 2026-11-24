param(
    [Parameter(Mandatory = $true)][ValidateSet('voices', 'synthesize')][string]$Action,
    [string]$OutputPath
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::InputEncoding = [Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType=WindowsRuntime]
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesisStream, Windows.Media.SpeechSynthesis, ContentType=WindowsRuntime]

$voices = @([Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object Language -eq 'pt-BR')
if ($Action -eq 'voices') {
    $items = @($voices | ForEach-Object {
        @{ token = $_.Id.Split('\')[-1]; name = $_.DisplayName }
    })
    ConvertTo-Json -InputObject $items -Compress
    return
}

$request = [Console]::In.ReadToEnd() | ConvertFrom-Json
$voice = $voices | Where-Object { $_.Id.Split('\')[-1] -ceq $request.voice } | Select-Object -First 1
if (-not $voice -or -not $OutputPath) { throw 'Speech voice or output unavailable.' }

$synth = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
try {
    $synth.Voice = $voice
    $synth.Options.SpeakingRate = [double]$request.rate
    $operation = $synth.SynthesizeTextToStreamAsync([string]$request.text)
    $asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
    } | Select-Object -First 1
    $task = $asTask.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]).Invoke($null, @($operation))
    $task.Wait()
    $stream = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($task.Result)
    try {
        $file = [IO.File]::Open($OutputPath, [IO.FileMode]::CreateNew)
        try { $stream.CopyTo($file); $file.Flush($true) } finally { $file.Dispose() }
    } finally { $stream.Dispose() }
} finally { $synth.Dispose() }
