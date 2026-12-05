# Метрикалар: 2026-12-05T15:02:39+00:00 (UTC)

Автоматты түрде `evals/report.py` жасады. Талдау және түсіндірме: [../../results.md](../../results.md).

Eval: 36 мысал (күрделі: 6); TF-IDF оқыту: 60 мысал; few-shot: t02, t13, t21, t32, t44, t59.

## Жиынтық

| Тәсіл | Accuracy | Macro-F1 | Ұсыныс үлесі (coverage) | Ұсыныс дәлдігі | Уақыт: орташа / p95 | Қабылдау критерийі |
| --- | --- | --- | --- | --- | --- | --- |
| A. Кілт сөздер ережелері | 94.4% (34/36) | 0.96 | 97.2% | 97.1% | 0.05 мс / 0.07 мс | — |
| TF-IDF + логистикалық регрессия | 69.4% (25/36) | 0.69 | 100.0% | 69.4% | 0.72 мс / 4.37 мс | — |
| B. Zero-shot — `qwen2.5-3b-instruct-q4km` | 94.4% (34/36) | 0.94 | 100.0% | 94.4% | 1.18 с / 1.47 с | өтпеді: ережелерден төмен: computer, printer |
| C. Few-shot — `qwen2.5-3b-instruct-q4km` | 91.7% (33/36) | 0.92 | 100.0% | 91.7% | 1.24 с / 1.47 с | өтпеді: ережелерден төмен: computer, printer |
| D. Few-shot + бас тарту — `qwen2.5-3b-instruct-q4km` | 94.4% (34/36) | 0.94 | 100.0% | 94.4% | 1.35 с / 1.53 с | өтпеді: ережелерден төмен: computer, printer |
| B. Zero-shot — `qwen2.5-7b-instruct-q4km` | 94.4% (34/36) | 0.96 | 100.0% | 94.4% | 2.45 с / 2.90 с | өтпеді: ережелерден төмен: computer, network |
| C. Few-shot — `qwen2.5-7b-instruct-q4km` | 97.2% (35/36) | 0.98 | 100.0% | 97.2% | 2.45 с / 3.01 с | өтпеді: ережелерден төмен: computer |
| D. Few-shot + бас тарту — `qwen2.5-7b-instruct-q4km` | 97.2% (35/36) | 0.98 | 100.0% | 97.2% | 2.70 с / 2.95 с | өтпеді: ережелерден төмен: computer |

## Санаттар бойынша F1

| Тәсіл | computer | projector | network | audio | printer | other |
| --- | --- | --- | --- | --- | --- | --- |
| A. Кілт сөздер ережелері | 1.00 | 0.93 | 0.92 | 1.00 | 1.00 | 0.89 |
| TF-IDF + логистикалық регрессия | 0.59 | 0.93 | 0.71 | 0.67 | 0.89 | 0.36 |
| B. Zero-shot — `qwen2.5-3b-instruct-q4km` | 0.90 | 1.00 | 1.00 | 1.00 | 0.86 | 0.89 |
| C. Few-shot — `qwen2.5-3b-instruct-q4km` | 0.89 | 1.00 | 0.92 | 1.00 | 0.80 | 0.89 |
| D. Few-shot + бас тарту — `qwen2.5-3b-instruct-q4km` | 0.94 | 1.00 | 1.00 | 1.00 | 0.80 | 0.89 |
| B. Zero-shot — `qwen2.5-7b-instruct-q4km` | 0.89 | 1.00 | 0.86 | 1.00 | 1.00 | 1.00 |
| C. Few-shot — `qwen2.5-7b-instruct-q4km` | 0.94 | 1.00 | 0.93 | 1.00 | 1.00 | 1.00 |
| D. Few-shot + бас тарту — `qwen2.5-7b-instruct-q4km` | 0.94 | 1.00 | 0.93 | 1.00 | 1.00 | 1.00 |

## A. Кілт сөздер ережелері

| Санат | Precision | Recall | F1 | Мысал саны |
| --- | --- | --- | --- | --- |
| computer | 1.00 | 1.00 | 1.00 | 9 |
| projector | 0.88 | 1.00 | 0.93 | 7 |
| network | 1.00 | 0.86 | 0.92 | 7 |
| audio | 1.00 | 1.00 | 1.00 | 4 |
| printer | 1.00 | 1.00 | 1.00 | 4 |
| other | 1.00 | 0.80 | 0.89 | 5 |

Confusion matrix (жол — эталон, баған — болжам):

| эталон \ болжам | computer | projector | network | audio | printer | other | unknown |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **computer** | 9 | 0 | 0 | 0 | 0 | 0 | 0 |
| **projector** | 0 | 7 | 0 | 0 | 0 | 0 | 0 |
| **network** | 0 | 0 | 6 | 0 | 0 | 0 | 1 |
| **audio** | 0 | 0 | 0 | 4 | 0 | 0 | 0 |
| **printer** | 0 | 0 | 0 | 0 | 4 | 0 | 0 |
| **other** | 0 | 1 | 0 | 0 | 0 | 4 | 0 |

Қателер (2):

| id | Мәтін | Эталон | Болжам | Күрделі |
| --- | --- | --- | --- | --- |
| n03 | Moodle да, басқа сайттар да ашылмайды, браузер байланыс жоқ дейді. | network | unknown |  |
| o05 | Розетка жұмыс істемейді, сондықтан ноутбукті зарядтай алмаймыз және проекторды қоса алмаймыз. | other | projector | two_problems |

## TF-IDF + логистикалық регрессия

| Санат | Precision | Recall | F1 | Мысал саны |
| --- | --- | --- | --- | --- |
| computer | 0.62 | 0.56 | 0.59 | 9 |
| projector | 0.88 | 1.00 | 0.93 | 7 |
| network | 0.71 | 0.71 | 0.71 | 7 |
| audio | 1.00 | 0.50 | 0.67 | 4 |
| printer | 0.80 | 1.00 | 0.89 | 4 |
| other | 0.33 | 0.40 | 0.36 | 5 |

Confusion matrix (жол — эталон, баған — болжам):

| эталон \ болжам | computer | projector | network | audio | printer | other | unknown |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **computer** | 5 | 0 | 1 | 0 | 1 | 2 | 0 |
| **projector** | 0 | 7 | 0 | 0 | 0 | 0 | 0 |
| **network** | 1 | 0 | 5 | 0 | 0 | 1 | 0 |
| **audio** | 1 | 0 | 0 | 2 | 0 | 1 | 0 |
| **printer** | 0 | 0 | 0 | 0 | 4 | 0 | 0 |
| **other** | 1 | 1 | 1 | 0 | 0 | 2 | 0 |

Қосымша: train_cv5_macro_f1_mean: `0.5484126984126984`

Қателер (11):

| id | Мәтін | Эталон | Болжам | Күрделі |
| --- | --- | --- | --- | --- |
| e01 | C-204 аудиториясындағы PC-07 компьютері қосылмайды, индикатор жанбайды. | computer | other |  |
| e05 | The PC at workstation 12 shows a blue screen after login. | computer | printer |  |
| e06 | Пернетақтада бірнеше перне басылмайды, әсіресе бос орын пернесі. | computer | network |  |
| e09 | Монитор на рабочем месте PC-15 мигает и гаснет. | computer | other |  |
| n02 | В компьютерном классе C-101 нет интернета ни на одном компьютере. | network | computer |  |
| n03 | Moodle да, басқа сайттар да ашылмайды, браузер байланыс жоқ дейді. | network | other |  |
| a02 | Колонки в аудитории A-205 хрипят на большой громкости. | audio | other |  |
| a03 | No sound from the speakers during the lecture. | audio | computer |  |
| o03 | Екінші қабаттағы дәлізде жарық жанбайды. | other | network |  |
| o04 | У преподавателя сломан стул, нужна замена. | other | computer |  |
| o05 | Розетка жұмыс істемейді, сондықтан ноутбукті зарядтай алмаймыз және проекторды қоса алмаймыз. | other | projector | two_problems |

## B. Zero-shot — `qwen2.5-3b-instruct-q4km`

| Санат | Precision | Recall | F1 | Мысал саны |
| --- | --- | --- | --- | --- |
| computer | 0.82 | 1.00 | 0.90 | 9 |
| projector | 1.00 | 1.00 | 1.00 | 7 |
| network | 1.00 | 1.00 | 1.00 | 7 |
| audio | 1.00 | 1.00 | 1.00 | 4 |
| printer | 1.00 | 0.75 | 0.86 | 4 |
| other | 1.00 | 0.80 | 0.89 | 5 |

Confusion matrix (жол — эталон, баған — болжам):

| эталон \ болжам | computer | projector | network | audio | printer | other | unknown |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **computer** | 9 | 0 | 0 | 0 | 0 | 0 | 0 |
| **projector** | 0 | 7 | 0 | 0 | 0 | 0 | 0 |
| **network** | 0 | 0 | 7 | 0 | 0 | 0 | 0 |
| **audio** | 0 | 0 | 0 | 4 | 0 | 0 | 0 |
| **printer** | 1 | 0 | 0 | 0 | 3 | 0 | 0 |
| **other** | 1 | 0 | 0 | 0 | 0 | 4 | 0 |

Қосымша: parse_status_counts: `{'ok': 36, 'unknown': 0, 'out_of_list': 0}`; out_of_list_ids: `[]`; mean_input_tokens: `312.5833333333333`; mean_output_tokens: `2.1944444444444446`

Қателер (2):

| id | Мәтін | Эталон | Болжам | Күрделі |
| --- | --- | --- | --- | --- |
| r03 | Сканер құжатты сканерлейді, бірақ компьютерге файл келмейді. | printer | computer |  |
| o03 | Екінші қабаттағы дәлізде жарық жанбайды. | other | computer |  |

## C. Few-shot — `qwen2.5-3b-instruct-q4km`

| Санат | Precision | Recall | F1 | Мысал саны |
| --- | --- | --- | --- | --- |
| computer | 0.89 | 0.89 | 0.89 | 9 |
| projector | 1.00 | 1.00 | 1.00 | 7 |
| network | 1.00 | 0.86 | 0.92 | 7 |
| audio | 1.00 | 1.00 | 1.00 | 4 |
| printer | 0.67 | 1.00 | 0.80 | 4 |
| other | 1.00 | 0.80 | 0.89 | 5 |

Confusion matrix (жол — эталон, баған — болжам):

| эталон \ болжам | computer | projector | network | audio | printer | other | unknown |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **computer** | 8 | 0 | 0 | 0 | 1 | 0 | 0 |
| **projector** | 0 | 7 | 0 | 0 | 0 | 0 | 0 |
| **network** | 1 | 0 | 6 | 0 | 0 | 0 | 0 |
| **audio** | 0 | 0 | 0 | 4 | 0 | 0 | 0 |
| **printer** | 0 | 0 | 0 | 0 | 4 | 0 | 0 |
| **other** | 0 | 0 | 0 | 0 | 1 | 4 | 0 |

Қосымша: parse_status_counts: `{'ok': 36, 'unknown': 0, 'out_of_list': 0}`; out_of_list_ids: `[]`; mean_input_tokens: `540.5833333333334`; mean_output_tokens: `2.1944444444444446`

Қателер (3):

| id | Мәтін | Эталон | Болжам | Күрделі |
| --- | --- | --- | --- | --- |
| e06 | Пернетақтада бірнеше перне басылмайды, әсіресе бос орын пернесі. | computer | printer |  |
| n03 | Moodle да, басқа сайттар да ашылмайды, браузер байланыс жоқ дейді. | network | computer |  |
| o03 | Екінші қабаттағы дәлізде жарық жанбайды. | other | printer |  |

## D. Few-shot + бас тарту — `qwen2.5-3b-instruct-q4km`

| Санат | Precision | Recall | F1 | Мысал саны |
| --- | --- | --- | --- | --- |
| computer | 1.00 | 0.89 | 0.94 | 9 |
| projector | 1.00 | 1.00 | 1.00 | 7 |
| network | 1.00 | 1.00 | 1.00 | 7 |
| audio | 1.00 | 1.00 | 1.00 | 4 |
| printer | 0.67 | 1.00 | 0.80 | 4 |
| other | 1.00 | 0.80 | 0.89 | 5 |

Confusion matrix (жол — эталон, баған — болжам):

| эталон \ болжам | computer | projector | network | audio | printer | other | unknown |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **computer** | 8 | 0 | 0 | 0 | 1 | 0 | 0 |
| **projector** | 0 | 7 | 0 | 0 | 0 | 0 | 0 |
| **network** | 0 | 0 | 7 | 0 | 0 | 0 | 0 |
| **audio** | 0 | 0 | 0 | 4 | 0 | 0 | 0 |
| **printer** | 0 | 0 | 0 | 0 | 4 | 0 | 0 |
| **other** | 0 | 0 | 0 | 0 | 1 | 4 | 0 |

Қосымша: parse_status_counts: `{'ok': 36, 'unknown': 0, 'out_of_list': 0}`; out_of_list_ids: `[]`; mean_input_tokens: `578.5833333333334`; mean_output_tokens: `2.1944444444444446`

Қателер (2):

| id | Мәтін | Эталон | Болжам | Күрделі |
| --- | --- | --- | --- | --- |
| e06 | Пернетақтада бірнеше перне басылмайды, әсіресе бос орын пернесі. | computer | printer |  |
| o03 | Екінші қабаттағы дәлізде жарық жанбайды. | other | printer |  |

## B. Zero-shot — `qwen2.5-7b-instruct-q4km`

| Санат | Precision | Recall | F1 | Мысал саны |
| --- | --- | --- | --- | --- |
| computer | 0.89 | 0.89 | 0.89 | 9 |
| projector | 1.00 | 1.00 | 1.00 | 7 |
| network | 0.86 | 0.86 | 0.86 | 7 |
| audio | 1.00 | 1.00 | 1.00 | 4 |
| printer | 1.00 | 1.00 | 1.00 | 4 |
| other | 1.00 | 1.00 | 1.00 | 5 |

Confusion matrix (жол — эталон, баған — болжам):

| эталон \ болжам | computer | projector | network | audio | printer | other | unknown |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **computer** | 8 | 0 | 1 | 0 | 0 | 0 | 0 |
| **projector** | 0 | 7 | 0 | 0 | 0 | 0 | 0 |
| **network** | 1 | 0 | 6 | 0 | 0 | 0 | 0 |
| **audio** | 0 | 0 | 0 | 4 | 0 | 0 | 0 |
| **printer** | 0 | 0 | 0 | 0 | 4 | 0 | 0 |
| **other** | 0 | 0 | 0 | 0 | 0 | 5 | 0 |

Қосымша: parse_status_counts: `{'ok': 36, 'unknown': 0, 'out_of_list': 0}`; out_of_list_ids: `[]`; mean_input_tokens: `312.5833333333333`; mean_output_tokens: `2.1944444444444446`

Қателер (2):

| id | Мәтін | Эталон | Болжам | Күрделі |
| --- | --- | --- | --- | --- |
| e06 | Пернетақтада бірнеше перне басылмайды, әсіресе бос орын пернесі. | computer | network |  |
| n03 | Moodle да, басқа сайттар да ашылмайды, браузер байланыс жоқ дейді. | network | computer |  |

## C. Few-shot — `qwen2.5-7b-instruct-q4km`

| Санат | Precision | Recall | F1 | Мысал саны |
| --- | --- | --- | --- | --- |
| computer | 1.00 | 0.89 | 0.94 | 9 |
| projector | 1.00 | 1.00 | 1.00 | 7 |
| network | 0.88 | 1.00 | 0.93 | 7 |
| audio | 1.00 | 1.00 | 1.00 | 4 |
| printer | 1.00 | 1.00 | 1.00 | 4 |
| other | 1.00 | 1.00 | 1.00 | 5 |

Confusion matrix (жол — эталон, баған — болжам):

| эталон \ болжам | computer | projector | network | audio | printer | other | unknown |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **computer** | 8 | 0 | 1 | 0 | 0 | 0 | 0 |
| **projector** | 0 | 7 | 0 | 0 | 0 | 0 | 0 |
| **network** | 0 | 0 | 7 | 0 | 0 | 0 | 0 |
| **audio** | 0 | 0 | 0 | 4 | 0 | 0 | 0 |
| **printer** | 0 | 0 | 0 | 0 | 4 | 0 | 0 |
| **other** | 0 | 0 | 0 | 0 | 0 | 5 | 0 |

Қосымша: parse_status_counts: `{'ok': 36, 'unknown': 0, 'out_of_list': 0}`; out_of_list_ids: `[]`; mean_input_tokens: `540.5833333333334`; mean_output_tokens: `2.1944444444444446`

Қателер (1):

| id | Мәтін | Эталон | Болжам | Күрделі |
| --- | --- | --- | --- | --- |
| e06 | Пернетақтада бірнеше перне басылмайды, әсіресе бос орын пернесі. | computer | network |  |

## D. Few-shot + бас тарту — `qwen2.5-7b-instruct-q4km`

| Санат | Precision | Recall | F1 | Мысал саны |
| --- | --- | --- | --- | --- |
| computer | 1.00 | 0.89 | 0.94 | 9 |
| projector | 1.00 | 1.00 | 1.00 | 7 |
| network | 0.88 | 1.00 | 0.93 | 7 |
| audio | 1.00 | 1.00 | 1.00 | 4 |
| printer | 1.00 | 1.00 | 1.00 | 4 |
| other | 1.00 | 1.00 | 1.00 | 5 |

Confusion matrix (жол — эталон, баған — болжам):

| эталон \ болжам | computer | projector | network | audio | printer | other | unknown |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **computer** | 8 | 0 | 1 | 0 | 0 | 0 | 0 |
| **projector** | 0 | 7 | 0 | 0 | 0 | 0 | 0 |
| **network** | 0 | 0 | 7 | 0 | 0 | 0 | 0 |
| **audio** | 0 | 0 | 0 | 4 | 0 | 0 | 0 |
| **printer** | 0 | 0 | 0 | 0 | 4 | 0 | 0 |
| **other** | 0 | 0 | 0 | 0 | 0 | 5 | 0 |

Қосымша: parse_status_counts: `{'ok': 36, 'unknown': 0, 'out_of_list': 0}`; out_of_list_ids: `[]`; mean_input_tokens: `578.5833333333334`; mean_output_tokens: `2.1944444444444446`

Қателер (1):

| id | Мәтін | Эталон | Болжам | Күрделі |
| --- | --- | --- | --- | --- |
| e06 | Пернетақтада бірнеше перне басылмайды, әсіресе бос орын пернесі. | computer | network |  |
