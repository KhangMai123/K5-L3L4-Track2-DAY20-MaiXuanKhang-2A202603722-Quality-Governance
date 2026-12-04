# Phần mở rộng

Điều kiện, cách kiểm và điểm của từng phần nằm trong [STRETCH](../docs/STRETCH.md).

| Mã | Lệnh hoặc điểm vào | Bằng chứng |
|---|---|---|
| S1 | `uv sync --locked --extra gx`, sau đó `python -m pytest tests/stretch/test_s1_gx.py` | GX Checkpoint so với Q03–Q05 |
| S2 | `python stretch/dcc_parity.py` | `results/stretch/dcc_parity.json` và ba tệp JUnit |
| S3 | `opa test policy/`, sau đó `python -m pytest tests/stretch/test_s3_opa_parity.py` | Quyết định Rego khớp PDP Python |
| S4 | `python run.py up`, `python stretch/replay_lineage.py`, `python run.py down` | `results/stretch/marquez_jobs.json` |
| S5 | `python stretch/draft_contract.py` | Báo cáo bốn lỗi và log chi phí chế độ mock |
| S6 | `volume.volume_check`, `freshness_check`, `baseline_band`, `distribution_check`, `slo_check` | Năm tín hiệu quan sát Ch5: volume, freshness, dải nền, phân phối và SLO |
| S7 | `training_gate.check_training` | ID feature đến sau giờ dự báo và đơn trùng split |
| S8 | `python stretch/erasure.py` | Kế hoạch xoá theo tài sản dẫn xuất |
| S9 | `unit_drift.classify_unit_change`, `unit_drift.unit_drift_check` | Đổi đơn vị major và tỷ lệ trung vị |
| S10 | `escalation.validate_raci`, `escalation.escalation_decision` | Một A, người quyết định và hạn phản hồi |
| S11 | `orchestrated_lineage.dag_run_events`, `derive_task_graph` | Sự kiện DAG/task có ParentRunFacet và đồ thị task |
| S12 | `training_lineage.training_run_record`, `training_event`, `log_to_mlflow` | Tag `lineage.*`, dataset input và facet `mlflow` |
| S13 | `quality_metrics.render_metrics`, `push_metrics` | Text exposition Prometheus, tùy chọn Pushgateway |
| S14 | `retention.contract_retention_days`, `retention_plan`, `dsar_deadlines` | Kế hoạch retention và hạn DSAR |

`ol_facets.py` là helper có sẵn để kiểm facet parent và jobType theo schema đã vendor.

## Tái lập bằng chứng

Dùng môi trường khóa gói với extra gx và obs cho S1, S12 và S13. Đặt mô hình ở chế độ mock khi chạy phép kiểm S5 và tắt thống kê sử dụng của GX, MLflow trong shell chạy lab. Cài hoặc chỉ định OPA theo hướng dẫn S3. DCC dùng datacontract-cli 1.2.12 trong môi trường công cụ riêng.

```powershell
$env:LLM_MODE = "mock"
$env:GX_ANALYTICS_ENABLED = "false"
$env:MLFLOW_DISABLE_TELEMETRY = "true"
python run.py all
python stretch/dcc_parity.py
python stretch/draft_contract.py --out .work/s5-review
python stretch/erasure.py
```

Sau khi Marquez sẵn sàng, chạy `python stretch/replay_lineage.py` để kiểm mã HTTP, run ID và hướng cạnh từ facet đã lưu. Lệnh `python -m pytest -m stretch --junitxml results/stretch/checks.xml` chạy cả phép kiểm DCC và Marquez khi công cụ và dịch vụ được cấp. Trong phép thử S13 với Pushgateway, gửi lô WARN rồi HOLD vào cùng job và đọc cả mức HOLD lẫn mốc thành công qua Prometheus. Chỉ WARN cập nhật mốc trong phép thử đó.
