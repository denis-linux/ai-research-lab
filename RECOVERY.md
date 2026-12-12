# Восстановление лаборатории с нуля / после сбоя

12.12.2026. Сначала прочитать README.md и REMOTE_CONTROL.md. Это руководство по восстановлению, а не автоматически проверенный установщик. Не запускать все команды подряд на работающей машине.

## Карта репозиториев
| Репозиторий | Назначение |
|---|---|
| https://github.com/denis-linux/ai-research-lab | private: документация, задания main, ответы results/denis-supercomp, autoresearch, lab |
| https://github.com/denis-linux/ai-for-slow-pc | public: Linux install.sh, run.sh, benchmark.sh, profiles, api, agent, research |
| https://github.com/denis-linux/neural-network-optimization-c | public: отдельные C-исследования, проверить актуальную ветку перед использованием |
| https://github.com/denis-linux/windows-agent | private: отдельный Windows агент, не устанавливать на Xeon |
| https://github.com/denis-linux/learn-with-me | отдельный проект обучения, не зависимость лаборатории |

Default branch private lab на момент записи results/test-1797002500; не менять автоматически. Документация находится там, задания только main. Для исходников autoresearch/lab сверить ветки и наличие файлов.

## 0. Инвентаризация и резервирование
```bash
lscpu
free -h
nvidia-smi
nvcc --version
cat /etc/os-release
uname -r
df -h / /mnt/fast
ss -ltn
pgrep -af 'llama-server|github-agent|gpt2giga'
command -v gpt gpt-agent paper-search agent-research hermes opencode giga
```
Сохранить локально git status, ревизии, профили, worker.py, install-github-agent.sh, state, systemd unit, конфигурации OpenCode/Hermes, результаты ~/autoresearch-runs, ~/lab-runs, ~/neural-runtime, ~/ai-reader. Секреты и SSH-ключи резервировать отдельно защищённо; не отправлять в GitHub. Не форматировать /mnt/fast и не удалять модели/кэш.

## 1. Linux inference
Эталон: Ubuntu x86_64, Xeon E5-2697 v4 AVX2, 64 GB DDR4, RTX 3050 8 GiB. Установить совместимый NVIDIA driver по инструкции дистрибутива только если отсутствует; рабочий драйвер не менять. Проверить nvidia-smi. CUDA toolkit отдельно.
```bash
sudo apt update
sudo apt install -y git nvidia-cuda-toolkit
cd /mnt/fast
# только если каталог отсутствует:
git clone https://github.com/denis-linux/ai-for-slow-pc.git
cd ai-for-slow-pc
git pull --ff-only
export AI_ROOT=/mnt/fast/xeon-ai
export PATH="$HOME/bin:$HOME/.local/bin:$PATH"
bash install.sh
bash api/install.sh
gpt "Привет"
```
Если /mnt/fast отсутствует, выбрать существующий диск и AI_ROOT; не монтировать/форматировать вслепую. CPU-only: BUILD_CUDA=0 bash install.sh; bash run.sh xeon-cpu-gpt-oss20b. Hybrid: bash run.sh xeon-rtx3050-gpt-oss20b. Не запускать второй экземпляр при занятой GPU. Модель ggml-org/gpt-oss-20b-GGUF; установщик может скачать веса. Сохранить точные upstream revisions для воспроизводимости. Исходники https://github.com/ggml-org/llama.cpp; альтернативный ik_llama.cpp уже описан в README.

## 2. API и профили
Обычный localhost:8089, CTX=8192, CPU_MOE=10, EFFORT=low (последний выбранный default), THINK=0. Long localhost:8091, CTX=32768, CPU_MOE=14, medium, TOKENS=8192.
```bash
curl -fsS http://127.0.0.1:8089/health
curl -fsS http://127.0.0.1:8089/v1/models
gpt "Объясни AVX2"
# только после остановки проверенного старого сервера:
bash api/long.sh "Привет"
```
При OOM уменьшить CTX/batch или увеличить CPU_MOE; сверить PID и порт до остановки. 64K/128K не подтверждены. Логи /mnt/fast/xeon-ai/logs/gpt-server.log. THINK=0 скрывает reasoning, не выключает вычисления.

## 3. Научный поиск и агенты
```bash
cd /mnt/fast/ai-for-slow-pc
bash research/install.sh
paper-search --days 30 --limit 3 "CPU LLM inference"
agent-research --local-only "CPU LLM inference"
bash agent/install.sh
mkdir -p ~/agent-test
cd ~/agent-test
gpt-agent "Создай hello.c, скомпилируй и проверь"
```
OpenCode + gpt-oss-opencode (https://github.com/KarazhovAndrii/gpt-oss-opencode), proxy 8787; Node >=22.18, прежний OpenCode 1.19.6. AGENT_AUTONOMOUS=1 только в доверенной изоляции: глобально разрешает инструменты. Проверять фактические файлы и exit codes. AGENT_TIMEOUT=900 по умолчанию, 124 timeout. OpenAlex/arXiv/Crossref работали; Exa и Semantic Scholar 403. Поиск аннотаций не равен чтению PDF.

Hermes: https://github.com/NousResearch/hermes-agent, исторически ~/.hermes/hermes-agent. Роутер ~/bin/agent-router и symlink agent-fast/agent-ultra/agent-local. GigaChat gateway ~/gigachat-gateway, ~/bin/gigachat-start, localhost:8090/v1, proxy.key — секрет. Восстановить из локального защищённого бэкапа; точный upstream config не подтверждён, не выдумывать установщик или ключ. agent-local требует Qwen server :8080. Проверять cloud policy. Не путать с GigaCode CLI на Mac.

## 4. GitHub worker — восстановление связи
Сначала REMOTE_CONTROL.md. Если worker и unit на диске:
```bash
test -f ~/github-agent/worker.py
sudo systemctl cat github-agent
python3 -m py_compile ~/github-agent/worker.py
sudo systemctl daemon-reload
sudo systemctl enable --now github-agent
sudo systemctl status github-agent --no-pager
```
Если отсутствует unit/worker, проверить ~/install-github-agent.sh и резервные копии. Не запускать старый установщик поверх state без изучения. Исторический установщик создавался локально; точная копия исходника в GitHub не подтверждена. Если потеряны и исходник, и установщик, нужен новый совместимый worker по контракту REMOTE_CONTROL.md и отдельный тест, а не обещание полного восстановления. Git credentials должны работать неинтерактивно от denis; не помещать токен в URL или журнал. Проверить git ls-remote из существующего checkout. После восстановления отправить новый диагностический ID и прочитать ответ в results/denis-supercomp. Не считать systemctl active доказательством доставки.

## 5. Эксперименты
```bash
sudo apt install -y bubblewrap gcc util-linux
cd /mnt/fast/ai-research-lab
git status --short
# проверить наличие скриптов и ветку:
python3 -m py_compile autoresearch/run.py lab/run.py
python3 -u autoresearch/run.py --mode local --hours 0.25 --iterations 2
```
Перед запуском проверить профиль GPT и отсутствие конфликтующих задач. Hybrid использует облачный Ultra/Lightning; lab/run.py --agent ultra --execute --steps 12 --timeout 900 "..." также облачный. Bubblewrap обязателен, при отказе не обходить. Результаты ~/autoresearch-runs и ~/lab-runs. Neural Runtime: сверить /mnt/fast/ai-for-slow-pc/neural-runtime/benchmark.py и ~/neural-runtime/<run>/report.json; результаты и ограничения в README. Reader: ~/ai-reader/tests/20261212-100654/result — исторический путь, проверить. Не считать все экспериментальные версии установленными.

## 6. Mac
Intel Mac — SSH клиент. Apple Silicon M5 — отдельная платформа, не запускать Broadwell/CUDA installer. Проверить uname -m, sysctl hw.memsize, command -v gigacode, gigacode --help. GigaCode CLI доступен по сообщению владельца; точный headless синтаксис/MCP неизвестен. Strata/Hermes локальный стек обсуждался, не подтверждён. Не переносить корпоративные данные или credentials в личную лабораторию.

## 7. Приёмка после восстановления
- GPU/RAM/диски и версия ядра соответствуют ожиданиям.
- Один llama-server отвечает health/models и даёт непустой ответ.
- gpt-agent создаёт и компилирует тестовый C-файл, проверен реальный stdout.
- paper-search возвращает реальные записи с DOI/URL либо явную ошибку.
- github-agent выполняет новый read-only запрос, ответ имеет правильный ID и exit codes.
- Зафиксировать дату, ветку, commit, версии, параметры, результаты и нерешённые ошибки в README. Не считать непроверенные шаги успешными.


## GitHub Agent v2 — установлен, сквозные тесты 12.12.2026
Сервис github-agent-v2.service (systemd --user) установлен пользователем denis в 17:17:20 MSK, PID 182429 на момент установки. Исходники и установщик: github-agent-v2/worker.py и install.sh в ветке results/test-1797002500. Установленный worker: ~/.local/lib/github-agent-v2/worker.py; state: ~/.local/state/github-agent-v2; unit: ~/.config/systemd/user/github-agent-v2.service. gh и bwrap доступны, gh аутентифицирован. Старый v1 не заменён.
Очередь: ветка main, jobs-v2/denis-supercomp/ID.json; JSON {"version":2,"script":"echo hello","timeout":60}. Ответ: ветка results/denis-supercomp, results-v2/denis-supercomp/ID.json. Polling 30 s; timeout 1–3600 s; stdout/stderr до 65536 байт каждый; CPUQuota=400%, MemoryMax=8G, TasksMax=128. Локальная резервация ID до запуска и сохранение результата перед отправкой; повторная доставка предусмотрена кодом, но не проверена экспериментально.
- smoke-v2-20261212-01: 17:17:52 MSK, exit 0, stdout V2_SMOKE_OK, 6.17.0-41-generic, SHELL=/work/job.sh, RESULT_COMPLETE; stderr пуст; 16.949 ms.
- smoke-v2-negative-20261212-01: 17:18:24 MSK, exit 23, stdout EXPECT_NONZERO; stderr пуст; 16.895 ms.
Оба ответа реально получены из GitHub. Проверены Bash, доставка задания и результата, ненулевой exit code. Непустой stderr, timeout, восстановление после сбоя, linger после logout, повторная доставка и дедупликация пока не испытаны. Песочница не предоставляет сеть, home, GPU или /mnt/fast; llama-tq ещё не установлен через v2. Следующий шаг: контролируемый рабочий каталог и отдельные разрешённые возможности для сборки и доступа к модели, не останавливая GPT-OSS. Не переустанавливать исправный v2. Диагностика: systemctl --user status github-agent-v2; journalctl --user -u github-agent-v2 -n 100 --no-pager. Откат: systemctl --user disable --now github-agent-v2. Исходник v1 по-прежнему не восстановлен.
