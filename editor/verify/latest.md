# 검증 리포트 2026-12-30T18:27:36+09:00 (quick)

> 이 리포트는 static/offline-numeric/offline-render 등급만 포함한다. Kotlin/C++ 호스트 컴파일과 디바이스 렌더는 CI·실기기 검증이 따로 필요하며 여기서 통과로 치지 않는다.

- 스위트 32개: 통과 32 / 실패 0 / 미실행 0
- 테스트 합계 529개, 새 실패 0개, 알려진 실패 0개, 고쳐진 것으로 보이는 항목 0개

| 스위트 | 등급 | 상태 | 테스트 | 초 |
|---|---|---|---|---|
| unittest:group-a | offline-numeric | pass | 31 | 0.5 |
| unittest:group-b | offline-numeric | pass | 33 | 0.09 |
| unittest:group-c | offline-numeric | pass | 26 | 0.08 |
| pytests:group-d | offline-numeric | pass | 10 | 0.18 |
| unittest:foundation | offline-numeric | pass | 63 | 1.53 |
| unittest:apps | offline-numeric | pass | 78 | 0.19 |
| script:ae_native_cep_check | offline-numeric | pass | 38 | 29.09 |
| script:aecompat_check | offline-numeric | pass | 4 | 9.69 |
| script:golden_ae_comp_keyflow_check | offline-numeric | pass | 13 | 0.06 |
| script:golden_aurea_check | offline-numeric | pass | 5 | 0.1 |
| script:golden_blender_check | offline-numeric | pass | 6 | 0.05 |
| script:golden_blender_scene_check | offline-numeric | pass | 10 | 0.05 |
| script:golden_check | offline-numeric | pass | 5 | 0.06 |
| script:golden_classical_restore_check | offline-numeric | pass | 8 | 54.92 |
| script:golden_fl_dsp_check | offline-numeric | pass | 5 | 0.05 |
| script:golden_fl_seq_check | offline-numeric | pass | 9 | 0.07 |
| script:golden_groupb_check | offline-numeric | pass | 14 | 0.1 |
| script:golden_groupc_check | offline-numeric | pass | 5 | 0.11 |
| script:golden_maki_nova_check | offline-numeric | pass | 6 | 0.12 |
| script:golden_maki_rig_nova_template_check | offline-numeric | pass | 11 | 0.1 |
| script:golden_node_graph_check | offline-numeric | pass | 11 | 0.08 |
| script:golden_nodevideo_check | offline-numeric | pass | 6 | 0.07 |
| script:golden_template_insert_check | offline-numeric | pass | 13 | 0.11 |
| script:golden_truemotion_check | offline-numeric | pass | 11 | 0.08 |
| script:gpu_cep_desktop_check | offline-numeric | pass | 15 | 3.63 |
| script:ml_ncnn_registry_check | offline-numeric | pass | 2 | 0.31 |
| script:patch_series_check | offline-numeric | pass | 5 | 0.26 |
| script:residual_check | offline-numeric | pass | 7 | 2.42 |
| script:track_bake_check | offline-numeric | pass | 14 | 0.02 |
| static:patches | static | pass | 44 | 0.0 |
| static:catalog | static | pass | 4 | 0.01 |
| static:render-json | static | pass | 17 | 0.03 |
