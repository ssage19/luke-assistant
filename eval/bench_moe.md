# Qwen3.6-35B-A3B Q4_K_M expert-offload sweep

## -ncmoe 99
| model                          |       size |     params | backend    | ngl |  n_cpu_moe |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --------------: | -------------------: |
| qwen35moe 35B.A3B Q4_K - Medium |  19.91 GiB |    34.66 B | CUDA       |  99 |         99 |           pp512 |       263.93 ± 29.09 |
| qwen35moe 35B.A3B Q4_K - Medium |  19.91 GiB |    34.66 B | CUDA       |  99 |         99 |           tg128 |         32.71 ± 0.02 |
## -ncmoe 30
| model                          |       size |     params | backend    | ngl |  n_cpu_moe |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --------------: | -------------------: |
| qwen35moe 35B.A3B Q4_K - Medium |  19.91 GiB |    34.66 B | CUDA       |  99 |         30 |           pp512 |       334.68 ± 41.00 |
| qwen35moe 35B.A3B Q4_K - Medium |  19.91 GiB |    34.66 B | CUDA       |  99 |         30 |           tg128 |         39.94 ± 1.40 |
## -ncmoe 20
| model                          |       size |     params | backend    | ngl |  n_cpu_moe |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --------------: | -------------------: |
| qwen35moe 35B.A3B Q4_K - Medium |  19.91 GiB |    34.66 B | CUDA       |  99 |         20 |           pp512 |       413.13 ± 56.58 |
| qwen35moe 35B.A3B Q4_K - Medium |  19.91 GiB |    34.66 B | CUDA       |  99 |         20 |           tg128 |         57.15 ± 2.38 |
## -ncmoe 14
| model                          |       size |     params | backend    | ngl |  n_cpu_moe |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --------------: | -------------------: |
| qwen35moe 35B.A3B Q4_K - Medium |  19.91 GiB |    34.66 B | CUDA       |  99 |         14 |           pp512 |       524.84 ± 43.23 |
| qwen35moe 35B.A3B Q4_K - Medium |  19.91 GiB |    34.66 B | CUDA       |  99 |         14 |           tg128 |         70.11 ± 3.13 |
done
