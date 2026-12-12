# Удалённое управление Xeon через GitHub

Актуализация 12.12.2026. Протокол v1 проверен реальным ответом. Не путать github-agent (транспорт) с gpt-agent (OpenCode), agent-research (научный поиск), lab/run.py (оркестратор) и autoresearch/run.py (эксперименты).

## Контракт v1
- Репозиторий private: https://github.com/denis-linux/ai-research-lab
- Host: denis-supercomp.
- Запросы: ветка **main**, путь jobs/denis-supercomp/<ID>.json.
- Ответы: ветка **results/denis-supercomp**, путь results/denis-supercomp/<ID>.json.
- ID задаётся именем файла без .json. Всегда новый ID, например probe-20261212-1512.
- Формат запроса: {"actions":["kernel","gpu","ram"]}.
- Известный allowlist: kernel, cpu, gpu, ram, disks, disk_usage, services. Не предполагать поддержку произвольного shell, Python, C, self-update или prompt.
- Polling: 30 секунд по исходной конфигурации; фактическая задержка может быть больше.
- Ответ: job_id, host, started, finished (UTC ISO8601), results[] с action, stdout, stderr, exit_code, seconds.
- Не отправлять секреты, не открывать репозиторий публично.

## Как отправить запрос
В ChatGPT с подключённым GitHub создать файл через GitHub contents API в main, не в default branch. Пример через локальный gh CLI с уже настроенной авторизацией:
```bash
id="probe-$(date -u +%Y%m%dT%H%M%SZ)"
gh api --method PUT "repos/denis-linux/ai-research-lab/contents/jobs/denis-supercomp/$id.json" \
 -f branch=main -f message="Queue $id" \
 -f content="$(printf '%s' '{"actions":["kernel","gpu","ram"]}' | base64 | tr -d '\n')"
echo "$id"
```
Получить ответ (подставить сохранённый ID):
```bash
gh api --method GET "repos/denis-linux/ai-research-lab/contents/results/denis-supercomp/$id.json" \
 -f ref=results/denis-supercomp --jq .content | base64 -d
```
На macOS при необходимости base64 -D вместо -d. 404 сразу после отправки означает отсутствие доступного файла, а не доказанный offline. Проверить ветку, ID, права, повторить через 30–60 секунд. Не создавать повторно тот же ID и не удалять state ради повтора. Проверять exit_code каждого действия, а не только наличие JSON.

## Подтверждённый тест
[Запрос](https://github.com/denis-linux/ai-research-lab/blob/main/jobs/denis-supercomp/probe-20261212-1512.json)
[Ответ](https://github.com/denis-linux/ai-research-lab/blob/results/denis-supercomp/results/denis-supercomp/probe-20261212-1512.json)
12.12.2026 12:30:53 UTC (15:30:53 MSK), 3/3 exit_code=0, 47 ms исполнения команд (не задержка доставки). Linux 6.17.0-41-generic, RTX 3050, 47 C, GPU util 36%, VRAM 7445/8192 MiB, llama-server PID 101716 использовал 7430 MiB; RAM 49/60 GiB available, swap 228 KiB/8 GiB. PID и показатели исторические.

## Демон на Linux
По исходной инструкции установки:
- ~/install-github-agent.sh — локальный установщик, наличие проверить.
- ~/github-agent/worker.py — Python worker.
- ~/github-agent/repo — рабочий git checkout.
- ~/github-agent/state — состояние выполненных заданий.
- /etc/systemd/system/github-agent.service — systemd unit.
- User=denis, ExecStart=/usr/bin/python3 -u /home/denis/github-agent/worker.py, Restart=always, PrivateTmp=true, ProtectSystem=strict, ProtectHome=read-only, ReadWritePaths=/home/denis/github-agent. Сверить с реальным unit.
```bash
sudo systemctl status github-agent --no-pager
sudo journalctl -u github-agent -n 100 --no-pager
sudo journalctl -u github-agent -f
sudo systemctl cat github-agent
ls -ld ~/github-agent/{repo,state}
git -C ~/github-agent/repo status --short
git -C ~/github-agent/repo branch -a
```
Не публиковать журналы без проверки на секреты. При исправной работе не перезапускать. Если сервис остановлен, после проверки конфигурации: sudo systemctl enable --now github-agent. При необходимости restart после сохранения состояния и проверки отсутствия активных заданий.

## v2 — первоначальный план (исторический; актуальный статус ниже)
Heartbeat с UTC и версией; ack/running/finished/error; уникальный ID и дедупликация по ID+hash; атомарное сохранение результата до push; повтор доставки без повторного исполнения; timeout; ограниченные stdout/stderr; отдельная песочница без секретов и сети для исследовательского кода; явный allowlist и авторизация; отдельное контролируемое обновление worker с rollback. Не заменять текущий работающий v1 до smoke test. Не добавлять произвольный shell с правами пользователя как универсальный транспорт. Сначала проверить исходник и тесты. 


## GitHub Agent v2 — установлен, сквозные тесты 12.12.2026
Сервис github-agent-v2.service (systemd --user) установлен пользователем denis в 17:17:20 MSK, PID 182429 на момент установки. Исходники и установщик: github-agent-v2/worker.py и install.sh в ветке results/test-1797002500. Установленный worker: ~/.local/lib/github-agent-v2/worker.py; state: ~/.local/state/github-agent-v2; unit: ~/.config/systemd/user/github-agent-v2.service. gh и bwrap доступны, gh аутентифицирован. Старый v1 не заменён.
Очередь: ветка main, jobs-v2/denis-supercomp/ID.json; JSON {"version":2,"script":"echo hello","timeout":60}. Ответ: ветка results/denis-supercomp, results-v2/denis-supercomp/ID.json. Polling 30 s; timeout 1–3600 s; stdout/stderr до 65536 байт каждый; CPUQuota=400%, MemoryMax=8G, TasksMax=128. Локальная резервация ID до запуска и сохранение результата перед отправкой; повторная доставка предусмотрена кодом, но не проверена экспериментально.
- smoke-v2-20261212-01: 17:17:52 MSK, exit 0, stdout V2_SMOKE_OK, 6.17.0-41-generic, SHELL=/work/job.sh, RESULT_COMPLETE; stderr пуст; 16.949 ms.
- smoke-v2-negative-20261212-01: 17:18:24 MSK, exit 23, stdout EXPECT_NONZERO; stderr пуст; 16.895 ms.
Оба ответа реально получены из GitHub. Проверены Bash, доставка задания и результата, ненулевой exit code. Непустой stderr, timeout, восстановление после сбоя, linger после logout, повторная доставка и дедупликация пока не испытаны. Песочница не предоставляет сеть, home, GPU или /mnt/fast; llama-tq ещё не установлен через v2. Следующий шаг: контролируемый рабочий каталог и отдельные разрешённые возможности для сборки и доступа к модели, не останавливая GPT-OSS. Не переустанавливать исправный v2. Диагностика: systemctl --user status github-agent-v2; journalctl --user -u github-agent-v2 -n 100 --no-pager. Откат: systemctl --user disable --now github-agent-v2. Исходник v1 по-прежнему не восстановлен.
