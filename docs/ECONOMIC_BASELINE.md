# Economic baseline — F5B acceptance, 2026-11-27

Measured local integration results, not production forecasts. Python 3.14.4 Windows acceptance. Sources: RAG docs/F5B.1.md; Service Desk docs/F5B.2-final.md; original JSON reports retained separately in _test_data. Do not sum overlapping experiments.

## F5B.1 — RAG API comparison

| Scenario | Query ms | Retrieve ms | Query tokens | Retrieve tokens |
|---|---:|---:|---:|---:|
| VPN semantic | 17118 | 3909 | 3484 | 24 |
| VPN targeted | 7133 | 687 | 3174 | 24 |
| Outlook targeted | 6444 | 857 | 3168 | 20 |

9826 -> 68 tokens (-99.31%); mean latency 10232 -> 1818 ms (-82.2%). Single observations.

## F5B.2 final — Service Desk

Source reports: F5B2_query_results(2).json, F5B2_retrieve_results(2).json, F5B2_local_results(2).json, F5B2_local_offline_results.json (uploaded report names).

| Mode | VPN initial ms | Outlook initial ms | Diagnostic input | Diagnostic output | Diagnostic embedding |
|---|---:|---:|---:|---:|---:|
| query | 21902 | 16373 | 6083 | 166 | 30 |
| retrieve | 6242 | 1067 | 0 | 0 | 30 |
| local | 158 | 164 | 0 | 0 | 0 |
| local offline | 178 | 107 | 0 | 0 | 0 |

Diagnostic totals 6279 / 30 / 0 / 0. Reduction 99.52% / 100%. Initial mean latency 19137.5 / 3654.5 / 161 / 142.5 ms. Local speedup 118.87x; reduction 99.16%. T05–T08 local preflight: no reported token usage, all four modes, 122–201 ms. Two initial diagnostics use two completions and two embeddings in query, two embeddings in retrieve, neither in local. Four complete VPN drafts.

| Online comparable run | Input | Output | Embedding | Total |
|---|---:|---:|---:|---:|
| query | 10514 | 329 | 50 | 10893 |
| retrieve | 4431 | 170 | 50 | 4651 |

Reduction 57.30% by token count, not currency. Local T14 HTTP504 at 28007 ms: unknown failed-call usage; T15 727 reported tokens. Offline T14/T15 neutral fallback, not equivalent successful consultation. 59/60 HTTP200/201, 60/60 trace IDs, no HTTP500. 317 regression tests. No production p95 established.

## F7 calculation inputs (not yet measured)

Monthly volume N, scenario shares summing to 1, model-specific input/output/embedding prices per million tokens, retry and failure costs, hosting/storage/backups, maintenance, currency conversion, reserve. Monthly variable cost = N * sum(scenario_share * (input*input_price + output*output_price + embedding*embedding_price)/1000000), separating models where prices differ. Annual cost = 12 * monthly recurring cost + one-time cost + reserve (define reserve basis explicitly). Local inference token cost zero does not imply zero operating cost. Record tariff date and source. No traffic mix or prices assumed here. Add F5C measured percentiles and concurrency results later.

## F5C.2 — pending measurements

Benchmark reports will supply per-operation latency and reported token totals. Provider call counts require stage logs; failed-call usage remains unknown. No new measured values or tariffs yet.

## F5C.2 — первоначальная нагрузка

Зарегистрировано 218128 токенов: 208901 входных, 7307 выходных, 1920 эмбеддингов. 12 запросов с неизвестным расходом по первоначальной методике; дополнительные пропуски возможны при fallback. Локальные и offline сценарии — нулевой зарегистрированный расход. Не считать это полным биллингом. Исходный архив F5C2_results.zip хранится вне репозитория. Повторные измерения отдельно, без смешивания выборок.

## R3 — реальные запросы (отдельная выборка)

| Операция | N | Input | Output | Embedding | p95 мс |
|---|---:|---:|---:|---:|---:|
| classify | 10 | 6950 | 320 | 0 | 5764.12 |
| consult | 10 | 37220 | 1393 | 0 | 23682.29 |
| query | 10 | 30600 | 912 | 240 | 9600.81 |
| retrieve | 10 | 0 | 0 | 240 | 11442.77 |

Источник: F5C2_R3_results.zip, четыре прогона 10/1. Не суммировать с предыдущими выборками для прогноза. Для F7 использовать средние по типу операции, разделять модели, учитывать неизвестный расход и долю отказов. R5 локальный/offline расход 0; инфраструктурные расходы не нулевые. Тарифы и объёмы пока не установлены.

## F5C.3 initial sequential quality run
Service Desk: 3525 input, 167 output, 0 embedding = 3692 reported tokens. RAG: 48653 input, 1660 output, 0 embedding = 50313. Total reported 54005; 16 exact RAG responses average 3144.56 tokens. This is test consumption, not production traffic. Final rerun to be recorded separately.

## F5C.3 final / CLOSE
Предыдущий прямой генеративный прогон: 50877 input + 1721 output = 52598, 16 ответов. CLOSE: {'input_tokens': 2230, 'output_tokens': 98, 'embedding_tokens': 0}; 43 ответов, 3 классификации LLM, 40 локальных. 32 выдачи процедур — 0 токенов. Не суммировать разные режимы как производственный трафик. F7: тарифы, доли сценариев, неизвестные расходы, инфраструктура и резерв.

## F6A-P2.1 — отдельные измерения (02.12.2026)
Источник: results_E/p21e72a80692/report_R1.json. 1913 input + 136 output + 25 embedding = 2074 зарегистрированных токена. Не включены индексация, неизвестный расход отказов и отсутствующая в JSON вторая попытка E04. Межсервисный retrieve: 7 embedding, 445.72 ms; support cold query: 435/68/8, 9042.83 ms; cache: 0, 11.31 ms; classifier: 739/34/0, 1891.83 и 1651.93 ms; portfolio count: 0, 17.94 и 9.28 ms. После восстановления конфигурации отдельная выборка: 739/34/2 = 775 токенов, generation server time 2609.95 ms. Не смешивать с нагрузочными выборками, не считать p95 или полным биллингом. Тарифы и объём трафика — F7.

## F6A-P3.3 / D59 — 03.12.2026
Baseline retrieval and after_update: each 7 embedding tokens, 0 input/output. Local consult 0. D59 before fix on first GHCR SD: 784 input + 34 output = 818; old SD: 784 + 35 = 819 (console report, old_case JSON contains no usage). Fixed: empty usage and generation_http_status null, rules/preflight, no reported tokens. Reduction 100% for this one tested turn, not all traffic; no price or annual extrapolation without scenario shares. Source F6A_P33_results.zip. No measured latency distribution or full provider billing.
