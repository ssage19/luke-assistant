# Wait for the eval run to finish, then benchmark Qwen3.6-35B-A3B (MoE proxy for Qwen4-35B-A3B)
# with different numbers of MoE layers kept on the CPU (-ncmoe). Lower = more experts on the GPU.
param([string]$EvalOutput)
while (-not (Select-String -Path $EvalOutput -Pattern 'OverRefuse' -Quiet)) { Start-Sleep 20 }

$bench = 'C:\atlas\sim\tools\llama-cuda\llama-bench.exe'
$model = 'C:\atlas\sim\models\Qwen_Qwen3.6-35B-A3B-Q4_K_M.gguf'
$out   = Join-Path $PSScriptRoot 'bench_moe.md'
"# Qwen3.6-35B-A3B Q4_K_M expert-offload sweep`n" | Set-Content $out -Encoding utf8
foreach ($n in 99, 30, 20, 14) {   # 99 = all expert layers on CPU
    "## -ncmoe $n" | Add-Content $out -Encoding utf8
    & $bench -m $model -ngl 99 -ncmoe $n -p 512 -n 128 -r 2 -o md 2>&1 |
        Where-Object { $_ -match '^\|' -or $_ -match 'error|out of memory' } | Add-Content $out -Encoding utf8
}
"done" | Add-Content $out -Encoding utf8
