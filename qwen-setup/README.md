# Qwen quick setup — Xeon E5-2697 v4 + RTX 3050 8 GB

Проверенный рабочий профиль локального Qwen3-Coder-30B-A3B-Instruct Q4_K_M (17.35 GiB, 30.53B параметров). Ubuntu, 64 GB DDR4-2133 (2×32 GB), Broadwell 18C/36T, AVX2/FMA/F16C/BMI2, CUDA SM86. Драйвер 580.159.03. 

## Быстрое восстановление
```bash
cd qwen-setup
bash setup.sh
~/bin/qwen "Проверь состояние системы"
```
Установщик использует уже существующие бинарники и веса, не скачивает их и не меняет /mnt/fast (read-only). Это восстановление настроенного runtime, не установка ОС/CUDA/модели с нуля. Сохраняет старый клиент и AGENTS.md. Снимок агента v0.6 из публичного репозитория, blob 31e3999d2483d9c6eec1604e87e4eb6204287196. Автоматически исполняет сгенерированный Bash с правами пользователя, без подтверждений; sudo -n требует уже предоставленных прав. Не является песочницей. Не использовать для недоверенных задач.

## Полный профиль
- llama.cpp 3118aeab4c604f6a9bb958e0230b377101ae1357, build-hybrid/bin.
- CUDA ON, native ON, CPU repack ON, OpenMP ON, CUDA graphs ON, CUDA FA compiled ON; Broadwell native AVX2, SM86. LTO/BLAS OFF.
- Сервер: -ngl 99 --n-cpu-moe 30 --no-kv-offload -t 12 -tb 12 -c 8192 -b 256 -ub 128 --parallel 1 --jinja --host 127.0.0.1 --port 8095 --alias qwen.
- CUDA_VISIBLE_DEVICES=0. Без принудительного CPU pinning. KV cache на CPU.
- Пути к модели и бинарнику в qwen.py. Логи ~/qwen-runtime/server.log, память ~/qwen-agent/AGENTS.md. Сервер стартует по запросу и остаётся загруженным.
- Если порт уже занят, клиент переиспользует healthy сервер; перед сравнением проверить фактическую командную строку. Не запускать одновременно GPT-OSS на той же GPU.

## Результаты 13.12.2026
llama-bench, pp128/tg128, 3 повтора: 96.17 ± 3.97 / 24.19 ± 0.02 tok/s. CPU-only baseline 13.36 tok/s; наблюдаемое ускорение ~1.81x (условия не полностью идентичны). 29 CPU MoE слоёв вызвали ошибку выделения CUDA/cuBLAS, 28 — OOM. Pinning и перестановка AVX2 GEMV не улучшили generation. Патч GEMV не включён.
Длинный контекст, CPU_MOE=30, pp+tg128, один повтор: 1024 — 60.58; 4096 — 72.57; 8192 — 73.33; 16384 — 72.19 tok/s. Это объединённая скорость, не скорость генерации. 32768 и MOE31 не завершены. Рабочий контекст агента 8192.
```bash
CUDA_VISIBLE_DEVICES=0 /mnt/fast/xeon-ai/src/llama.cpp/build-hybrid/bin/llama-bench -m /mnt/storage/AIMODELS/lmstudio-community/Qwen3-Coder-30B-A3B-Instruct-GGUF/Qwen3-Coder-30B-A3B-Instruct-Q4_K_M.gguf -ngl 99 -ncmoe 30 -nkvo 1 -t 12 -b 256 -ub 128 -p 128 -n 128 -r 3 -o md
```
Перед benchmark освободить GPU, не останавливая чужие задачи. setup.sh создан по существующей конфигурации, отдельно на сервере ещё не испытан.
