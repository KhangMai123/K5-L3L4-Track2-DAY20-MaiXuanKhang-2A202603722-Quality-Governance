# Báo cáo công bố orders

Trả lời năm câu R7 bằng kết quả của chính lần chạy đã nộp. Mỗi câu 3–6 câu văn, toàn báo cáo tối đa 2 trang. Nêu số đo hoặc ID, đường dẫn và cơ chế tạo kết quả.

Giữ các tiêu đề và viết câu trả lời ngay dưới dòng nguồn số liệu.

## R1 · Chất lượng và đối soát

Trên dữ liệu tích hợp, từng chiều có bao nhiêu đơn vị lỗi và action nào được áp dụng? Rule nào dùng `WARN` thay cho `HOLD`, và điều gì xảy ra nếu đổi mức? Vì sao Gold so theo nhóm? Dẫn chênh lệch O-1042.

Nguồn số liệu: `results/quality.json` (khóa `integration`), `results/integration.json`, `results/gate.json` (`hold.order_diffs`).

Trong `results/quality.json` và `results/integration.json`, số đơn vị lỗi trên tổng đơn vị theo thứ tự Q01–Q06 là 32/4.054, 8/2.000, 9/4.252, 27/4.252, 162/4.090 và 60/4.252. Q01 và Q02 yêu cầu `HOLD`, Q03 và Q04 cách ly, Q05 cảnh báo, còn Q06 đạt ngưỡng 95% dù vẫn có thông báo nhận muộn. Đổi Q05 thành `HOLD` sẽ chặn một lô chỉ có bản gửi lại mà Silver xử lý được, kể cả khi các quy tắc khác đạt. Ở ca HOLD, `results/gate.json` ghi Silver tính O-1042 một lần là 240.000 VND, ứng viên cộng thành 480.000 VND và Gold giữ `gold-prev` trị giá 220.000 VND. Cơ chế giao ít nhất một lần có thể phát lại CDC nếu chưa xác nhận vị trí đã đọc, còn đối soát số hàng và số tiền theo mốc chốt, ngày, vùng và tiền tệ giúp Gold thấy sai lệch có thể triệt tiêu ở tổng lô.

## R2 · Nguồn đối chứng

Chỉ ra một đơn cụ thể bị Q01 bắt nhưng qua Q04. Vì sao validity chưa đủ để bảo đảm accuracy và hệ thật cần nguồn đối chứng gì?

Nguồn số liệu: `results/quarantine.jsonl` (dòng `rule_id` = `Q01`), `data/integration/order_events.jsonl` (đọc dòng theo `raw_ref`), `data/integration/payments_ledger.csv`.

`results/quarantine.jsonl` ghi Q01 với `raw_ref` là `order_events.jsonl#L370` và run ID `ecdb7c50-584e-5ea2-90b8-f0f0f1323726`. Dòng này trong `data/integration/order_events.jsonl` là đơn O-01136, phiên bản nguồn 2, có số tiền nguyên 256.500 VND và trạng thái `paid`, thỏa Q04. Dòng 2.326 của `data/integration/payments_ledger.csv` ghi 256.000 VND cho cùng khóa nên Q01 phát hiện chênh 500 VND. Khi vận hành thật, cần sổ thanh toán hoặc chứng từ đã xác minh từ hệ thống độc lập, đối chiếu đúng mã đơn và phiên bản nghiệp vụ.

## R3 · Hợp đồng và RACI

Giải thích ba kết quả bằng reason trong JUnit. Đề xuất version, thời gian giữ song song hai cột và người duyệt khi đổi `status` sang `order_status`. Ghi một dòng RACI từ ownership, có đúng một A. Nếu làm S2, đối chiếu với datacontract-cli.

Nguồn số liệu: `results/ci/results.xml`, `results/ci/summary.json`, `contracts/ownership.yaml`.

`results/ci/results.xml` ghi `BREAKING_REQUIRES_MAJOR` cho 1.5.0 vì mất cột `status`, `MISSING_CONSUMER_APPROVAL` cho 2.0.0 thiếu duyệt và `MIGRATION_VERIFIED` cho 2.0.0 có duyệt, alias và fixture đạt. Nên phát hành 2.0.0 sau khi cả `revenue_dashboard`, `cancel_training_set` và `orders_agent` duyệt đúng SHA-256 của bản ứng viên. Giữ alias `status` song song với `order_status` ít nhất một chu kỳ chạy đầy đủ của từng consumer, rồi gỡ khi cả ba xác nhận đã đổi truy vấn. Theo `contracts/ownership.yaml`, `orders_owner` là A, `orders_steward` và `platform_custodian` là R, còn `privacy_officer` và ba consumer là C. Trong `results/stretch/dcc_parity.json`, DCC báo phá tương thích cho cả ba ca và kiểm schema fixture thành công ở cả ba, vì phê duyệt gắn digest là điều kiện riêng của cổng Core.

## R4 · Lineage và độ phủ

Nêu run ID thật của `normalize_orders` và đường tới `serving.orders_agent/order_status`. Coverage 2/3 cho phép kết luận gì về view và cần sự kiện nào để xác nhận?

Nguồn số liệu: `results/lineage/deck/events.jsonl`, `results/lineage/deck/impact.json`, `results/lineage/full/impact.json`.

Trong `results/lineage/deck/events.jsonl`, job `normalize_orders` phát START và COMPLETE cùng run ID `7924f02e-8cad-5692-bb04-7b3993fccb16`. Đường cột đi từ `source.orders/status` qua `bronze.order_events/after.status` và `silver.orders/status` tới `serving.orders_agent/order_status`. Ca deck ghi được 2/3 cạnh, nên `results/lineage/deck/impact.json` ghi `POSSIBLE_IMPACT` từ nguồn đến view. Sự kiện COMPLETE của `ingest_orders` có ánh xạ từ nguồn sang Bronze bổ sung cạnh còn thiếu, đưa `results/lineage/full/impact.json` lên 3/3 và `CONFIRMED_IMPACT`. Ca HOLD ghi FAIL cho `publish_gold` và để danh sách đầu ra rỗng, nên lần chạy đó không tạo cạnh Gold thành công.

## R5 · Quyền đọc và lưu giữ

Đối chiếu một allow và một deny theo request ID. Nêu một ca detector báo nhầm hoặc bỏ sót, hoặc ghi rõ kết quả quan sát nếu không có lỗi. Nhãn hợp đồng bảo vệ gì khi detector bỏ sót? Dựa trên Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP, trường nào cần bảo vệ, view đáp ứng đến đâu và đề xuất giữ quarantine bao lâu? Dẫn điều khoản theo [LEGAL_NOTES](../docs/LEGAL_NOTES.md).

Nguồn số liệu: `results/audit.jsonl`, `results/access.json`, `results/pii.json` (`errors`), `docs/LEGAL_NOTES.md`.

Trong `results/audit.jsonl`, `req-01` được `ALLOW_REGION` và đọc một dòng NORTH, còn `req-03` nhận `REGION_DENIED` vì yêu cầu SOUTH khác vùng trong registry và chạy 0 truy vấn theo `results/access.json`. `results/pii.json` ghi 78 span đúng, 0 báo nhầm và 0 bỏ sót, với precision và recall đều bằng 1,00 trên bộ mẫu công khai. Nhãn hợp đồng vẫn hạn chế các cột định danh như họ tên ngay cả khi bộ dò mẫu bỏ sót giá trị. Điều 2 khoản 1 và 11 của Luật 91/2025/QH15 và Điều 3 khoản 1, 7, 11 của Nghị định 356/2025/NĐ-CP là căn cứ bảo vệ họ tên, điện thoại, số định danh, email và mã khách khi có thể liên kết với một người. View giới hạn cột, lọc vùng, che email và bỏ span trong ghi chú, nhưng phần dữ liệu còn lại vẫn có thể liên kết với nguồn khác. Theo đề xuất của lab và nguyên tắc giới hạn mục đích lưu ở Điều 3 khoản 3 của Luật, giữ quarantine tối đa 30 ngày cho đối soát và phát lại, xóa sớm khi xong và ghi căn cứ cùng người duyệt nếu có ngoại lệ lưu giữ.
