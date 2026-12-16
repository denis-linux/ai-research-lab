# AI Research Lab — внутренняя документация

**Qwen — быстрая установка под Xeon E5-2697 v4 + RTX 3050 8 GB:** [qwen-setup](qwen-setup/README.md). `bash qwen-setup/setup.sh` восстанавливает оптимизированный локальный агент на существующем runtime. Qwen3-Coder-30B-A3B Q4_K_M, 12 потоков, CPU_MOE=30, KV на CPU, контекст 8192; измерено 24.19 tok/s generation и 96.17 tok/s prompt. Установщик не скачивает веса и не пересобирает llama.cpp.

**Навигация:** [Удалённое управление Xeon: запросы и ответы](REMOTE_CONTROL.md) · [Установка и восстановление после сбоя](RECOVERY.md). Перед новым заданием прочитать соответствующее руководство.

Снимок состояния: 11–12 декабря 2026 (актуализация в разделе 14). Владелец: denis-linux.
Это приватный эксплуатационный справочник, не публичный релиз. Источник установщиков: https://github.com/denis-linux/ai-for-slow-pc .
Состояние восстановлено из истории разработки и журналов запусков; прямой SSH-инвентаризации машины не было. Не хранить здесь ключи, токены, пароли, закрытые рабочие данные.

## 1. Цель и архитектура

Локальный ИИ как интеллектуальный процессор: поиск внешних знаний, анализ, гипотезы, код, измерения, проверка. Не пытаться превращать модель в энциклопедию. Локальная GPT-OSS-20B — основной анализатор и кодер; GigaChat — облачный критик; Python — детерминированная фильтрация; OpenCode — инструменты разработки; Hermes — маршрутизация агентов.

```text
paper-search -> OpenAlex / arXiv / Crossref -> фильтрация
     -> GPT-OSS-20B -> GigaChat Ultra -> GPT-OSS-20B -> отчет
gpt-agent -> OpenCode -> gpt-oss-opencode -> llama-server -> файлы/команды
agent-fast / agent-ultra -> Hermes -> gpt2giga -> облачный GigaChat
agent-local -> Hermes -> локальный Qwen (если сервер запущен)
```

## 2. Оборудование

Linux Ubuntu, пользователь denis, hostname denis-supercomp, доступ по SSH с Mac.
Xeon E5-2697 v4 Broadwell, 18 физических ядер / 36 потоков, AVX2, FMA, F16C, BMI2; нет AVX-512/AMX. RAM 64 GB номинально, 60 GiB видимых. RTX 3050 8 GiB, CUDA compute capability 8.6. Драйвер 580.159.03, nvidia-smi сообщает CUDA 13.0 (не обязательно версия toolkit). NVMe /mnt/fast, ранее 469G. Проверенный профиль 32K: 6363/8192 MiB VRAM, 57 GiB available RAM, swap 8 GiB почти пуст. PID 92995 был актуален только в момент замера, не использовать его вслепую.

## 3. Карта файлов и портов

| Путь | Назначение |
|---|---|
| /mnt/fast/ai-for-slow-pc | основной публичный репозиторий установщиков |
| /mnt/fast/xeon-ai | сборки, модели, логи |
| /mnt/fast/xeon-ai/src/llama.cpp/build/bin | CPU-only |
| /mnt/fast/xeon-ai/src/llama.cpp/build-hybrid/bin | CUDA hybrid |
| /mnt/fast/xeon-ai/src/ik_llama.cpp | альтернативный CPU backend |
| /mnt/fast/xeon-ai/logs | логи и PID-файлы |
| /mnt/fast/gpt-oss-opencode | адаптер OpenCode |
| ~/.config/opencode/opencode.json | конфигурация OpenCode |
| ~/.hermes/hermes-agent | Hermes |
| ~/gigachat-gateway | шлюз GigaChat, содержит секреты |
| ~/bin | пользовательские команды |
| /mnt/fast/neural-processor/npi | эксперимент NPI |

| Порт localhost | Сервис |
|---|---|
| 8080 | Qwen для agent-local; ранее не запущен |
| 8089 | GPT-OSS стандартный API, 8K |
| 8091 | GPT-OSS long API, 32K |
| 8090 | gpt2giga, облачный прокси |
| 8787 | gpt-oss-opencode proxy |

8089 и 8091 не запускать одновременно на одной RTX 3050. 8090 — не локальный inference. Не открывать API наружу без аутентификации.

## 4. Быстрая установка и обновление

```bash
cd /mnt/fast
git clone https://github.com/denis-linux/ai-for-slow-pc.git # только если каталога нет
cd ai-for-slow-pc
git pull --ff-only
export AI_ROOT=/mnt/fast/xeon-ai
export PATH="$HOME/bin:$HOME/.local/bin:$PATH"
# На чистой системе после установки NVIDIA driver:
sudo apt update
sudo apt install -y git nvidia-cuda-toolkit
bash install.sh
bash api/install.sh
bash research/install.sh
# Только если требуется OpenCode:
AGENT_AUTONOMOUS=1 bash agent/install.sh
```

На уже настроенной машине обычно достаточно git pull. AGENT_AUTONOMOUS=1 разрешает все инструменты OpenCode, включая shell и запись файлов от имени пользователя; применять только на доверенных задачах в изолированном каталоге. Без sudo. Установщик не восстанавливает учетные данные GigaChat.

## 5. Модели и производительность

GPT-OSS-20B, MoE 20.9B всего, около 3.6B активных, MXFP4. Локальный файл:
```text
~/.cache/huggingface/hub/models--ggml-org--gpt-oss-20b-GGUF/blobs/27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901
```
Автопоиск файла в api/start.sh, fallback -hf ggml-org/gpt-oss-20b-GGUF. CPU-only короткий тест: prompt 71 tok/s, generation 11.4 tok/s. Hybrid CPU_MOE=18: 21.1 generation, VRAM 4185 MiB. CPU_MOE=12: VRAM 6595 MiB. CPU_MOE=10: около 30.1–30.3 generation, prompt 44.7–44.8, VRAM 7419 MiB. Это короткие тесты, не строгий benchmark. 32K профиль CPU_MOE=14: 6363 MiB VRAM; анализ 102.41 s, финал 85.02 s, время облачного критика отдельно не измерено.

Qwen3.5-9B Q4_K_M:
```text
/mnt/fast/AIMODELS/HauhauCS/Qwen3.5-9B-Uncensored-HauhauCS-Aggressive/Qwen3.5-9B-Uncensored-HauhauCS-Aggressive-Q4_K_M.gguf
```
5.23 GiB; CPU generation около 5–6 tok/s. llama.cpp и ik_llama.cpp собраны с -march=broadwell -mtune=broadwell, GGML_NATIVE=ON, GGML_OPENMP=ON. CUDA сборка GGML_CUDA=ON, CMAKE_CUDA_ARCHITECTURES=86. Не перепутать порядок логов glob: ik_llama.cpp идет перед llama.cpp. Проверка:
```bash
grep -H -E 'pp512|tg64' /mnt/fast/xeon-ai/logs/bench-*.log
```
GPT-OSS-120B (~63.4 GB) пробовали скачать, отказались из-за сети и памяти; возможен незавершенный файл/фоновый curl, проверить pgrep -af 'curl.*gpt-oss-120b'. Qwen3.6-35B-A3B предлагалась, запуск не подтвержден. Ternix-9B/RegLUT — кандидаты для будущих экспериментов, не установлены по подтвержденным данным.

## 6. GPT: чат, API, контекст

```bash
cd /mnt/fast/ai-for-slow-pc
bash run.sh xeon-rtx3050-gpt-oss20b
# CPU-only:
bash run.sh xeon-cpu-gpt-oss20b
# Одноразовые запросы:
gpt-start
gpt "Привет"
EFFORT=low gpt "Что такое AVX2?"
EFFORT=medium THINK=0 gpt "Объясни алгоритм"
echo "Объясни код" | gpt
gpt "Напиши пример C" > answer.txt
```

Обычный API: 8192 контекст, 4096 генерация, CPU_MOE=10, threads=12, threads_batch=36, batch=512, ubatch=256, порт 8089. EFFORT low/medium/high, обычный gpt по умолчанию high; research по умолчанию medium, THINK=0. TOKENS включает reasoning и ответ. THINK=0 только скрывает reasoning, не отключает вычисления. Клиент теперь отвергает обрезанный или пустой ответ. Модель поддерживает 131072 контекстных токенов, но это не гарантирует, что весь контекст поместится на GPU.

### Проверенный long profile
```bash
# Сначала убедиться, что нет активных задач, и остановить старый сервер 8089.
pgrep -af llama-server
ss -ltnp | grep -E ':8089|:8091'
# kill -TERM <проверенный PID нужного сервера>
bash api/long.sh "Привет"
bash api/long.sh research "ternary LLM inference CPU"
```
32K context, 8192 generation, CPU_MOE=14, batch=256, ubatch=128, port 8091, medium. Работает. Для использования обычных команд с этим сервером:
```bash
GPT_PORT=8091 EFFORT=medium TOKENS=8192 gpt "Привет"
GPT_PORT=8091 EFFORT=medium TOKENS=8192 agent-research "CPU LLM inference"
```
При изменении CTX остановить существующий сервер 8091, иначе start.sh переиспользует его.
```bash
# Эксперимент, не проверено:
CTX=65536 TOKENS=16384 CPU_MOE=16 bash api/long.sh "Привет"
# После остановки предыдущего экземпляра:
CTX=131072 TOKENS=16384 CPU_MOE=20 bash api/long.sh "Привет"
# Опционально KV_CACHE_TYPE=q8_0 (Flash Attention, зависит от backend).
```
Контекст включает вход, историю и генерацию. Не запускать одновременно два GPU-сервера. OpenCode имеет отдельный лимит 8192/4096, пока не перенастроен на long.

### API напрямую
```bash
curl -fsS http://127.0.0.1:8091/health
curl -fsS http://127.0.0.1:8091/v1/models
curl -s http://127.0.0.1:8091/props | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("default_generation_settings",{}).get("n_ctx", "unknown"))'
curl -N http://127.0.0.1:8091/v1/chat/completions \
 -H 'Content-Type: application/json' \
 -d '{"model":"gpt-oss-20b","messages":[{"role":"user","content":"Привет"}],"chat_template_kwargs":{"reasoning_effort":"medium"},"max_tokens":8192,"stream":true}'
```
Сервер сообщает дополнительные уровни none/minimal/xhigh/max в template capabilities, но наш клиент принимает только low/medium/high; фактическое качество других уровней не проверено.

## 7. OpenCode — локальный агент с инструментами

OpenCode 1.19.6, адаптер https://github.com/KarazhovAndrii/gpt-oss-opencode (0.2.3), Node >=22.18. Нейтральный model ID gpt-oss/custom нужен для совместимости инструментов. Прямой provider без адаптера зависал. Установка:
```bash
cd /mnt/fast/ai-for-slow-pc
AGENT_AUTONOMOUS=1 bash agent/install.sh
mkdir -p ~/agent-test
cd ~/agent-test
gpt-agent "Создай hello.c, скомпилируй и проверь результат"
```
Проверенный результат: write, bash, bash, JSON status success exit_code 0, answer иногда пуст. Агент действительно создал и запустил hello.c. Внутренний маркер AGENT_RESULT: SUCCESS/FAILURE; не является независимым доказательством выполнения. Таймаут AGENT_TIMEOUT=900; AGENT_VERBOSE=1 для JSONL. OPENCODE_DISABLE_AUTOCOMPACT=true установлен в runner для устранения бесконечных циклов compaction. При сложных задачах возможен предел контекста. Прямой запуск:
```bash
opencode run -m gpt-oss/custom "Проверь код в текущем каталоге"
opencode mcp list
```
Адаптер автоматически запускает proxy 8787. Настройки ~/.config/opencode/opencode.json; backup .before-autonomous. Для восстановления адаптера: cd /mnt/fast/gpt-oss-opencode; npm run setup (custom server http://127.0.0.1:8089/v1, key local, context 8192, ID из /v1/models); npm run doctor если команда доступна. Не передавать приватные проекты облачным агентам.

## 8. Hermes и GigaChat

Команды ~/bin/agent-fast, agent-ultra, agent-local — symlink на ~/bin/agent-router. Hermes chat --oneshot --quiet --provider custom --toolsets terminal. Роутер принимает строку, -f файл или stdin. Облачные модели используют gpt2giga localhost:8090/v1, ключ из ~/gigachat-gateway/proxy.key (никогда не печатать). Запуск шлюза ~/bin/gigachat-start. Локальный Qwen qwen3.5-9b использует 8080/v1, key local-only; проверяет /health, не запускает сервер самостоятельно.
```bash
agent-fast "Проверь состояние системы"
agent-ultra "Проанализируй публичную гипотезу"
agent-ultra -f public-task.txt
echo "Проверь публичный текст" | agent-ultra
agent-local "Проверь состояние системы"
~/bin/gigachat-start
```
agent-fast = GigaChat-3-Lightning; agent-ultra = GigaChat-3-Ultra. Это облачные вызовы даже при localhost. Hermes имеет terminal, поэтому не считать его безопасной песочницей. Правила роутера запрещают sudo без разрешения, удаление без подтверждения, чтение секретов, передачу закрытых данных; это инструкции модели, не техническая изоляция.
```bash
# Проверка моделей без вывода ключа:
curl -fsS -H "Authorization: Bearer $(cat "$HOME/gigachat-gateway/proxy.key")" http://127.0.0.1:8090/v1/models
```
Не запускать с set -x. agent-searcher — отдельный прямой тест Lightning через Python urllib и /v1/chat/completions, без Hermes; нативный интернет-поиск не подтвержден. Не использовать как источник ссылок. GigaChat gateway не воспроизводится одним публичным установщиком: нужны собственные учетные данные и исходная конфигурация. Точное расположение upstream-конфига не проверено.

## 9. Научный поиск и исследовательский агент

```bash
cd /mnt/fast/ai-for-slow-pc
bash research/install.sh
paper-search --days 30 --limit 3 "CPU LLM inference"
paper-search --json --days 365 --limit 5 "ternary LLM inference CPU"
agent-research "ternary LLM inference CPU"
agent-research --local-only "CPU LLM inference"
bash api/long.sh research "ternary LLM inference CPU"
```
OpenAlex, arXiv, Crossref запрашиваются параллельно, до 30 кандидатов каждый. Строгая фильтрация ключевых понятий с алиасами, приоритет заголовков, дедупликация по нормализованному заголовку. Лучше английские короткие запросы. OPENALEX_API_KEY опционально. Если нет релевантных статей — остановка, не выдумывать. 62 кандидата -> 3 статьи в успешном тесте. Анализ аннотаций, не полных текстов. Crossref может не иметь abstract. Слишком строгий фильтр может исключить полезные статьи.
Первый проход GPT, затем agent-ultra, затем финальная GPT. При недоступности критика возвращается черновик с отметкой. --local-only исключает облачную критику, но научный поиск остается сетевым. По умолчанию запрос, публичные аннотации и черновик передаются GigaChat. Не передавать секретные запросы.
Проверенные темы: RegLUT (arXiv:2612.08817, https://github.com/oadtq/reglut), Verified Arithmetic (https://doi.org/10.5281/zenodo.24688831), Ternix (arXiv:2611.36480). Метрики авторов не воспроизведены. Модели смешивали цифры и архитектуры даже после критики; обязательна проверка по оригиналу. Полнотекстовый retrieval и автоматическое воспроизведение экспериментов пока не реализованы.
Exa MCP и Semantic Scholar API возвращали HTTP403 на этой машине. Exa добавлялся в OpenCode config, вызов не подтвержден. Старый ~/bin/exa-search может оставаться, не считать рабочим. Google/GitHub/API GitHub/OpenAlex/arXiv/Crossref отвечали HTTP200. Прямой api.giga.chat давал HTTP000, но существующий прокси работал. Aider не установлен успешно (Python3.13/setuptools, uv timeout); используем OpenCode.

## 10. Диагностика и управление

```bash
command -v gpt gpt-start gpt-agent agent-fast agent-ultra agent-local agent-searcher paper-search agent-research opencode hermes
ls -l ~/bin
pgrep -af 'llama-server|gpt2giga|opencode'
ss -ltnp | grep -E ':8080|:8089|:8090|:8091|:8787'
nvidia-smi
free -h
df -h /mnt/fast /
tail -n 60 /mnt/fast/xeon-ai/logs/gpt-server.log
watch -n 1 'nvidia-smi; free -h'
```
Лог gpt-server.log общий для профилей; PID-файлы gpt-8089.pid/gpt-8091.pid. Перед kill сверить PID и порт, не убивать чужие задачи. При OOM увеличить CPU_MOE, уменьшить CTX/BATCH/UBATCH; остановить старый сервер. При token limit уменьшить EFFORT, увеличить TOKENS в пределах CTX, разделить запрос. При зависании OpenCode проверить health и proxy, не включать обратно compaction без теста. При ошибках поиска посмотреть provider errors; не обходить 403 автоматически.
Для обновления:
```bash
cd /mnt/fast/ai-for-slow-pc
git pull --ff-only
bash -n api/start.sh api/long.sh
python3 -m py_compile api/gpt.py research/paper_search.py research/agent_research.py agent/run.py
```
Обертки ссылаются на репозиторий, обычно переустановка не нужна.

## 11. История исследований и незавершенные ветки

- NPI: /mnt/fast/neural-processor/npi, TensorFlow 2.20 GPU, веса 4.03 MiB, addition 32/32, graph 63/63; semantic adapter падал invalid action EDGE на step 149. Не готовый универсальный процессор.
- LNNR C11: 1400/1400 совпадений классов, 87.6% ранних остановок, 18.8% экономии MAC последнего слоя; отдельный исследовательский прототип.
- MiniAI 1.x: офлайн команды устройств; MiniAI Search 2.0: FULL/STOP, 280800 -> 800 проверок в конкретном эксперименте; PhraseT9, байтовые N-gram/PPM. Не часть текущего GPT pipeline.
- Qwen3-4B отключение FFN: ускорение с деградацией повторяемости.
- ~/smart-gpt.sh: экспериментальный трехпроходный Self-Refine, интерактивный stdin исправлялся через /dev/fd/3 и /dev/tty. Не основной интерфейс; возможны устаревшие настройки 8089.
- ~/xeon_ai.sh, ~/xeon_hybrid.sh, ~/gpt120.sh, ~/qwen36.sh, /mnt/fast/xeon-ai/chat.sh и hybrid.sh: исторические скрипты, наличие всех на диске не подтверждено; основной источник истины теперь публичный репозиторий.
- Корпоративные M5 Pro — отдельная будущая платформа, не смешивать корпоративные данные с личной лабораторией. Профиль Mac пока не реализован.

## 12. Следующие этапы

1. Проверить 64K, затем 128K, измерить VRAM, RAM, prompt/decode tok/s и фактический n_ctx. Сохранить стабильный 32K.
2. Полнотекстовый поиск PDF/HTML, извлечение текста и привязка утверждений к страницам.
3. Проверка чисел и цитат детерминированным кодом, не только второй LLM.
4. Изолированная песочница экспериментов: гипотеза -> код -> компиляция -> тест -> perf/RAPL -> отчет. OpenCode уже умеет простую компиляцию, но автоматический исследовательский цикл еще не соединен.
5. RegLUT на Broadwell AVX2, Ternix-9B, сравнение prefill/decode, память, качество и энергопотребление. Не заявлять новизну без обзора литературы и измерений.
6. Восстановление с нуля: проверить установщики на чистой Ubuntu; отдельно сохранить конфигурацию GigaChat без секретов, а секреты — в защищенном хранилище.

Главное: не путать работающий pipeline с доказанной научной корректностью. Документ обновлять после каждого подтвержденного эксперимента.


## 13. AutoResearch v0.1 — автономная оптимизация C11

Реализован первый ограниченный эксперимент: точное скалярное произведение троичных весов и int8 активаций. Не полноценный LLM inference. Локальная GPT генерирует только функцию dot; Python компилирует и проверяет ее в bubblewrap без сети и доступа к домашнему каталогу. Если sandbox не запускается, эксперимент останавливается; не отключать изоляцию. Тестовый harness находится вне генерируемого исходника, но выполняется в одном процессе с кандидатом, поэтому это не защита от намеренной подделки benchmark. Не считать результаты доказательством научной новизны.

```bash
sudo apt install -y bubblewrap gcc util-linux
cd /mnt/fast
git clone https://github.com/denis-linux/ai-research-lab.git
cd ai-research-lab
python3 autoresearch/run.py --hours 0.25 --iterations 2
# После успешного smoke test:
nohup python3 -u autoresearch/run.py --hours 8 --iterations 100 > "$HOME/autoresearch.log" 2>&1 < /dev/null &
tail -f "$HOME/autoresearch.log"
```

Использует существующий gpt и порт 8091, medium, 8192 output, CTX=32768, CPU_MOE=14. Перед запуском убедиться, что старый сервер 8089 остановлен и long profile работает. Результаты ~/autoresearch-runs/<timestamp>: baseline.c, best.c, candidate-*.c, metadata.json, history.jsonl, report.json. Сравнение трех размеров 256/4096/65536, случайные тесты, три повторения на итерацию, пять на финал. Принимается улучшение геометрического среднего >5% без ухудшения отдельного размера >10%. Бюджет времени приблизительный (финальная проверка может выйти за него). Не запускает обучение весов, не меняет собственный код, не отправляет результаты в GitHub автоматически, не вызывает облако. На Xeon еще не проверено. Для строгого эксперимента нужны отдельная проверка, чередование порядка замеров, контроль частот и нагрузки, проверка памяти/UB и дополнительные тесты.


### AutoResearch v0.2 — гибридный режим

По умолчанию --mode hybrid: GigaChat-3-Ultra генерирует алгоритм с учетом истории измерений, GigaChat-3-Lightning один раз исправляет ошибку компиляции, локальная GPT (low, 2048 tokens) используется при ошибке Ultra. Прямой HTTP API через существующий gpt2giga :8090, без Hermes и доступа облачной модели к shell. Передаются цель, экспериментальный C-код, измерения и диагностика; не использовать конфиденциальные цели. Ключ читается локально и не выводится. --mode local исключает облачные вызовы. Логи показывают модель и ожидание, history.jsonl сохраняет generator/repair. Проверки Bubblewrap и критерии отбора не изменены. На Xeon v0.2 пока не проверена.

```bash
cd /mnt/fast/ai-research-lab
git pull --ff-only
export PATH="$HOME/bin:$PATH"
python3 -m py_compile autoresearch/run.py
python3 -u autoresearch/run.py --mode hybrid --hours 0.25 --iterations 2
# После проверки, остановив предыдущий эксперимент:
nohup python3 -u autoresearch/run.py --mode hybrid --hours 8 --iterations 100 > ~/autoresearch.log 2>&1 < /dev/null &
tail -f ~/autoresearch.log
```


### Универсальная лаборатория — прямой API без Hermes

```bash
cd /mnt/fast/ai-research-lab
git pull --ff-only
export PATH="$HOME/bin:$PATH"
python3 -m py_compile lab/run.py
python3 -u lab/run.py --agent ultra --execute --steps 12 --timeout 900 "Создай C11 программу, скомпилируй и проверь результат"
```

Ultra выбирает shell/delegate/finish через JSON; delegate обращается к локальной GPT за одной командой. Все команды исполняются через Bubblewrap в отдельной /work без сети, с ограничениями ресурсов. --agent local исключает облачные вызовы. Задача и результаты команд в режиме ultra передаются облачному API, не использовать секреты. Журнал действий history.jsonl, файлы в ~/lab-runs/<run>/work. Повтор команды ограничен двумя попытками, три последовательные ошибки останавливают цикл. Завершение заявляет модель, независимой универсальной проверки успеха нет. GPU, сеть, внешние проекты внутри sandbox недоступны; не полноценная среда обучения. Версия требует проверки на Xeon.


## 14. Снимок продолжения — 12 декабря 2026

Этот раздел уточняет предыдущие сведения. Источники: README двух репозиториев и журналы/сообщения пользователя от 11–12 декабря. Прямой доступ к машине отсутствует. Не считать планы установленным ПО.

### Аппаратная платформа и актуальный выбор модели

Xeon E5-2697 v4 (Broadwell-EP, 18C/36T, 45 MiB L3, AVX2/FMA3/F16C/BMI1/BMI2, без AVX-512/AMX/VNNI), 64 GB DDR4, RTX 3050 8 GiB (CC 8.6), ранее RX 580 8 GB, заменена 11 декабря. Драйвер 580.159.03; CUDA 13.0 в nvidia-smi — совместимость драйвера, не версия nvcc. Отдельный игровой ПК с Core i5 (точная модель требует проверки), 16 GB DDR5, Windows; не переносить на него Linux без запроса. Mac Intel используется для SSH. Apple Silicon M5 — отдельная платформа; точные SKU и RAM проверить, не предполагать 64 GB или M5 Pro.

Публичный README ai-for-slow-pc теперь выбирает GPT-OSS-20B low как повседневный инженерный компромисс. Это обновление относительно high в разделе 6. Low: 30.15 tok/s, 67.35 s на пять запросов; medium: 30.06 tok/s, 291.95 s; high остановлен. Low ошибся в C11 (нет math.h) и диагностике; medium исчерпал 4096 токенов на AVX2. Формат tool call прошел, полноценное выполнение в этом benchmark не проверено. Другие наблюдения generation tok/s: Mini-agent 1.5B 87.57; AH-Mechanic 4B 42.11; Smeagle 4B 42.01; Qwen3-Coder 30B 27.66; Granite 8B 3.47. Нагрузки и offload различались. Новый default API low, THINK=0; повторный запуск после изменения не подтвержден. Research и long отдельно.

### Neural Runtime v0.1

Цель: нейросеть как вычислительный процессор, а не энциклопедия. Детерминированные операции выполнять кодом, модель вызывать только для действительно семантических задач. Учителя/агенты должны автономно формировать задания и проверять результаты; ChatGPT проектирует инфраструктуру, а не вручную обучает каждую задачу.

Рабочий каталог из журнала: /mnt/fast/ai-for-slow-pc/neural-runtime, benchmark.py. Результат пользователя 12 декабря, GPT-OSS:

| Метрика | Direct | Runtime |
|---|---:|---:|
| Правильные задачи | 19/25 | 25/25 |
| Время, с | 101.73 | 30.94 |
| Вызовы модели | 25 | 10 |
| Токены | 6052 | 1335 |

60% задач решены без ИИ; ускорение ~3.29x, снижение токенов ~77.9%. Это один набор из 25 задач, не доказательство универсального улучшения или научной новизны. Проверить на независимом наборе, сохранить исходные логи, конфигурацию и commit. Не смешивать routing с обучением весов.

При автоматическом git commit benchmark.py ранее упал с Author identity unknown (denis@denis-supercomp.(none)). Проверить git status и git config user.name/user.email; установить реальные выбранные пользователем значения локально в репозитории, затем сохранить результаты. Не выдумывать email, не сбрасывать рабочие файлы.

### Reader / рабочая память

Тест Attention Is All You Need: 4 фрагмента, 10815 входных токенов, 17313 API-токенов, 243.84 s, конспект 1468 токенов. Рабочая память фактически сохранила первый фрагмент и допустила ошибку про sqrt(d_model); в scaled dot-product attention знаменатель sqrt(d_k). Не считать Reader готовым. Следующий шаг: проверять покрытие всех фрагментов, привязку к источнику и формулы, сравнивать с полным текстом.

MiniAI Semantic Search: ранее install_semantic_search.sh, UI localhost:8085, 461 фрагмент; актуальность процесса и путь проверить. N-gram против weightless NN на ~1 MB: N-gram training 0.249 s, prediction 3.516 MB/s, accuracy 39.07%; на 64 KiB–8 MiB победители менялись (adaptive/PPM-like). Не обобщать на все данные.

### AI-IDE / GigaChat CLI

Подтвержден прямой CLI GigaChat-2: `giga lite "Сколько будет 2+2?"`. Не путать с GigaCode или Hermes. AI-IDE benchmark RAW/SELF/IDE: 0/4 каждый. План AUTO-IDE: clangd, GCC, тесты, AutoFix с детерминированной проверкой. Установка и успешность AUTO-IDE пока не подтверждены.

Исторические внешние мосты: DeepSeek localhost:8765, тест 12345 успешен, затем Empty API response при поиске/stream; deepseek-test (два теста), ~/bin/deepseek. ChatGPT Gateway localhost:18790, расширение подключалось, ошибки поиска input field/send button. Не считать стабильными и не переустанавливать без диагностики.

### GigaCode на Mac и научные инструменты

Пользователь подтвердил доступ через CLI и безлимитный доступ в интерфейсе. На снимке списка моделей: Qwen4-35B-262k, DeepSeek-V4.1-Flash-1017-262k, GLM-5.3-Flash-262k, Qwen3.8-Flash-Next-262k, GigaChat-4-262k, GigaChat-3-Ultra-262k (последняя с пустым индикатором). Доступность каждой через CLI, лимиты автоматизации, headless/oneshot и MCP не проверены. Не хранить корпоративные учетные данные и не отправлять закрытые рабочие данные в личную лабораторию. Использовать только разрешенные интерфейсы.

Следующая диагностика на Mac: `command -v gigacode; gigacode --help`; уточнить фактическое имя бинарника, параметры выбора модели, stdin, exit codes, JSON output и MCP. Если CLI может запускать shell, научный поиск можно подключить через существующие paper-search и agent-research без MCP. OpenAlex/arXiv/Crossref ранее работали, Exa MCP/Semantic Scholar возвращали 403. Проверить доступность именно на Mac отдельно.

Strata + Hermes + Qwen3.8-Flash-Next обсуждались как локальный альтернативный стек; установка не подтверждена. Uncensored-конвертация, Tor и MCP не настроены по имеющимся данным. Не скачивать большие веса автоматически: GigaCode может сделать локальный большой inference необязательным. Точный объем памяти Mac определить через sysctl hw.memsize, модель через system_profiler SPHardwareDataType.

### Восстановление контекста в новом чате

1. Прочитать этот README целиком, затем README и актуальные скрипты denis-linux/ai-for-slow-pc (main). Этот репозиторий публичный: не помещать туда внутренние сведения или секреты.
2. Проверить ветку, git status, последние commits и реальные логи. Не считать README доказательством текущего состояния процессов.
3. На Linux собрать безопасную инвентаризацию: lscpu; free -h; nvidia-smi; nvcc --version; uname -a; cat /etc/os-release; df -h /mnt/fast; command -v gpt gpt-agent giga opencode hermes paper-search agent-research; ss -ltn; git -C /mnt/fast/ai-for-slow-pc status --short. Не выводить env, ключи, содержимое секретных конфигов.
4. Продолжать с последнего проверенного результата, не устанавливать заново работающий стек. Приоритет: независимый benchmark Neural Runtime, исправление Reader, AUTO-IDE, разрешенная интеграция GigaCode и воспроизводимый научный поиск.
5. После каждого эксперимента дописывать дату, оборудование, модель/квант, параметры, команды, commit, метрики, ошибки, статус и следующий шаг. Различать проверено / сообщено пользователем / план / неудача. Не публиковать секреты даже в private Git.


## 15. Подтверждённый удалённый транспорт GitHub

12 декабря 2026 успешно выполнен probe-20261212-1512: запрос main/jobs/denis-supercomp/probe-20261212-1512.json, ответ results/denis-supercomp (ветка), results/denis-supercomp/probe-20261212-1512.json (путь). 3/3 exit_code=0, 47 ms выполнения, 15:30:53 MSK. Демон systemd github-agent, исходная конфигурация polling 30 s. Подробный контракт, команды и диагностика в [REMOTE_CONTROL.md](REMOTE_CONTROL.md); восстановление всех компонентов в [RECOVERY.md](RECOVERY.md). v2 установлен и прошёл два сквозных теста (см. обновление ниже). Не путать default branch документации с main очереди. При новом чате читать все три файла. Точный исходник worker и локальный установщик пока не архивированы в проверенном виде; сохранить при следующем доступе к Linux.


## GitHub Agent v2 — установлен, сквозные тесты 12.12.2026
Сервис github-agent-v2.service (systemd --user) установлен пользователем denis в 17:17:20 MSK, PID 182429 на момент установки. Исходники и установщик: github-agent-v2/worker.py и install.sh в ветке results/test-1797002500. Установленный worker: ~/.local/lib/github-agent-v2/worker.py; state: ~/.local/state/github-agent-v2; unit: ~/.config/systemd/user/github-agent-v2.service. gh и bwrap доступны, gh аутентифицирован. Старый v1 не заменён.
Очередь: ветка main, jobs-v2/denis-supercomp/ID.json; JSON {"version":2,"script":"echo hello","timeout":60}. Ответ: ветка results/denis-supercomp, results-v2/denis-supercomp/ID.json. Polling 30 s; timeout 1–3600 s; stdout/stderr до 65536 байт каждый; CPUQuota=400%, MemoryMax=8G, TasksMax=128. Локальная резервация ID до запуска и сохранение результата перед отправкой; повторная доставка предусмотрена кодом, но не проверена экспериментально.
- smoke-v2-20261212-01: 17:17:52 MSK, exit 0, stdout V2_SMOKE_OK, 6.17.0-41-generic, SHELL=/work/job.sh, RESULT_COMPLETE; stderr пуст; 16.949 ms.
- smoke-v2-negative-20261212-01: 17:18:24 MSK, exit 23, stdout EXPECT_NONZERO; stderr пуст; 16.895 ms.
Оба ответа реально получены из GitHub. Проверены Bash, доставка задания и результата, ненулевой exit code. Непустой stderr, timeout, восстановление после сбоя, linger после logout, повторная доставка и дедупликация пока не испытаны. Песочница не предоставляет сеть, home, GPU или /mnt/fast; llama-tq ещё не установлен через v2. Следующий шаг: контролируемый рабочий каталог и отдельные разрешённые возможности для сборки и доступа к модели, не останавливая GPT-OSS. Не переустанавливать исправный v2. Диагностика: systemctl --user status github-agent-v2; journalctl --user -u github-agent-v2 -n 100 --no-pager. Откат: systemctl --user disable --now github-agent-v2. Исходник v1 по-прежнему не восстановлен.

## План эксперимента внешнего внимания
[External attention benchmark](experiments/external-attention/README.md) — сравнение памяти при фиксированной LLM, ещё не выполнено.
