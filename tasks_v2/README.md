# Suite v2 (6 tasks) — clearer names, harder + multi-file

Suite v1 stays untouched. v2 fixes the ambiguous t05 test name in `v2_01_word_count`
and adds multi-file / multi-bug tasks (`v2_02_shop_discount`, `v2_03_log_report`,
`v2_04_paginate`, `v2_05_bank_account`, `v2_06_stats`). Each pristine task fails its tests.
Evaluate with the same harness: `python -m workshop eval --tasks tasks_v2 --out runs/suite_v2 --model Qwen/Qwen2.5-Coder-3B-Instruct`.
