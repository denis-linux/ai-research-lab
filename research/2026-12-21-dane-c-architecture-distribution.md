# DANE-C: архитектурное распределение обучения и инференса

Дата: 2026-12-21. Статус: исследовательская концепция, не подтверждённое ускорение.

## Вывод

Крупные языковые модели уже используют tensor, pipeline, data и expert parallelism. Распределение само по себе не ново и не бесполезно: оно увеличивает доступную память и пропускную способность. Однако для одного запроса последовательные зависимости и коммуникации могут ограничить ускорение. Точная схема GPT-6 публично не установлена.

Цель DANE-C — не просто распределить готовую последовательную модель, а проектировать модель под неоднородный CPU-кластер с медленными каналами: ПК, ноутбуки, серверы, Android. Уменьшать необходимость обмена, а не только ускорять сеть.

## Архитектура и обучение

1. Общий токенизатор и входное представление H=E(X).
2. Независимые Transformer-ветви Z_i=F_i(H;theta_i), каждая со своими весами; внутри ветви допускаются последовательные блоки.
3. Проекции выходов к общей размерности и объединение (сначала среднее, затем обучаемое взвешивание).
4. Общий выходной классификатор следующего токена.
5. Эталон: сквозное обучение; независимые ветви выполняют forward/backward параллельно. При среднем объединении dL/dZ_i=(1/N)dL/dZ.
6. Эксперимент: локальные классификаторы и Cross Entropy для каждой ветви; зафиксированный общий embedding, локальные шаги, периодическое согласование Fusion и общего выхода, при необходимости глобальное дообучение. Не усреднять разные ветви.
7. Дополнительные режимы: разделение признаков (без преобразования, Хаар, DCT), DMoE с обучаемым маршрутизатором и устойчивостью к отказам, неодинаковые ширина и глубина ветвей, HW-NAS, реплики идентичных экспертов, Moshpit SGD. Проверять отдельно, не считать комбинацию заведомо лучшей.
8. Авторегрессионная зависимость токенов остаётся. Синхронизация в Fusion остаётся. При динамической активации ветвей обеспечить корректность KV-кеша.

## Реализация

C11, CPU, POSIX/pthread, TCP/IP, Bash; macOS Intel/ARM, Linux x86-64/ARM64, Android NDK/Termux. Изучить llm.c как эталон, соблюдая лицензию. Непрерывные массивы, локальные указатели, заранее выделенные arena и буферы; удалённые ссылки — дескрипторы node_id/buffer_id/version/offset/length/dtype, а не физические адреса.

Coordinator планирует граф, профилирует узлы, назначает ветви, контролирует версии и согласованные checkpoint. Worker хранит только свою ветвь и необходимые общие блоки, выполняет forward/backward/local_train. Постоянные TCP-соединения, отдельные control/data plane, прямой обмен при наличии маршрута. USB через ADB forward/reverse и компьютер-хост. При отказе обязательной ветви восстановить её, не пропускать молча. Не использовать неаутентифицированный протокол вне доверенной сети.

Структура: Data/{downloaded,user}, cache, config/{model,architecture,training,cluster,datasets}.conf, models/{shared,branches,replicas,router,fusion,tokenizer}, checkpoints, logs, results, include, src/{core,architecture,model,training,distributed,data,inference,storage,metrics}, tests, android. Скрипты: prepare.sh, download_data.sh, import_data.sh, build.sh, first_start.sh, start.sh, start_local.sh, start_distributed.sh, start_decoupled.sh, worker.sh, check_cluster.sh, test_cluster.sh, profile_cluster.sh, create_architecture.sh, benchmark.sh, selftest.sh, chat.sh, test.sh, stop.sh, discover_android.sh, deploy_android.sh. Документация README, ARCHITECTURE, MATHEMATICS, PROTOCOL, SOURCES, EXPERIMENTS, LIMITATIONS, LICENSE.

Data: рекурсивно читать текст UTF-8 по содержимому, TXT/TSV/CSV/JSONL, не изменять оригиналы; дедупликация, разделение по документам/диалогам 80/10/10 до окон, контрольные суммы. Байтовый токенизатор, затем BPE; единый словарь. Внешние корпуса опционально; проверять лицензии и происхождение.

V1: локальный последовательный эталон и разветвлённая модель; V2: тот же граф, распределённый сквозной forward/backward; V3: независимые локальные функции ошибки и согласование, дополнительные режимы по мере тестирования. Единая кодовая база.

## Измерения

Сравнивать последовательный Transformer, локальный MBT последовательно и параллельно, распределённый MBT, независимое обучение, признаки с преобразованием/без, DMoE, HW-NAS, Local SGD. Сопоставимые данные, токенизатор, параметры и вычислительный бюджет; 1/2/4/8+ физических узлов. Главная метрика обучения — время достижения одинаковой validation loss/качества, не только tokens/s. Измерять latency, throughput, RAM, трафик, ожидания, энергию по возможности. Проверять градиенты конечными разностями, эквивалентность локального и распределённого сквозного обучения, независимость ветвей, отказоустойчивость, отсутствие утечки данных. Локальные TCP-тесты не доказывают ускорение физического кластера.

## Источники для разработки

- Transformer: https://arxiv.org/abs/1706.03762
- llm.c CPU C: https://github.com/karpathy/llm.c/blob/master/train_gpt2.c
- Multi-Branch Transformer (проверять доступность и детали свежего препринта): https://arxiv.org/abs/2611.19800
- DGL: https://proceedings.mlr.press/v119/belilovsky20a.html
- Рябинин, диссертация: https://www.hse.ru/sci/diss/830321782
- DMoE: https://arxiv.org/abs/2002.04013 ; https://github.com/learning-at-home/hivemind
- Moshpit SGD: https://arxiv.org/abs/2103.03239
- DeDLOC: https://arxiv.org/abs/2106.10207
- SWARM: https://proceedings.mlr.press/v202/ryabinin23a.html
- Ортогональное разделение, ИСП РАН: https://doi.org/10.15514/ISPRAS-2024-36(4)-5
- Хайдарова: https://dissovet.itmo.ru/dissertation/?number=240099
- ProxylessNAS: https://arxiv.org/abs/1812.00332
- FlexOlmo: https://arxiv.org/abs/2507.07024
- ResIST: https://proceedings.mlr.press/v180/dun22a.html
- IST: https://akyrillidis.github.io/ist/IST.html
- Synthetic Gradients: https://proceedings.mlr.press/v70/jaderberg17a.html
- Local SGD: https://arxiv.org/abs/1805.09767
- FedAvg: https://proceedings.mlr.press/v54/mcmahan17a.html
- DiLoCo: https://arxiv.org/abs/2311.08105
- Megatron-LM: https://github.com/NVIDIA/Megatron-LM ; https://arxiv.org/abs/2104.04473
- DeepSeek V3: https://arxiv.org/abs/2412.19437 ; https://github.com/deepseek-ai/DeepEP
- RMSNorm: https://arxiv.org/abs/1910.07467
- AdamW: https://arxiv.org/abs/1711.05101
- BPE: https://arxiv.org/abs/1508.07909
- MASSIVE: https://arxiv.org/abs/2204.08582

Список — рабочая библиография предыдущего исследования; перед воспроизведением проверить оригинальные тексты и версии. DGL исследован на CNN; ортогональное разделение на изображениях; перенос на языковые ветви экспериментальный. Научная новизна не обязательна, приоритет работоспособности и воспроизводимости. Реализация полной архитектуры и её ускорение на физических CPU-кластерах пока не подтверждены.
