# Phản tư kỹ thuật

| Nội dung | Ghi nhận |
|---|---|
| Một quyết định kỹ thuật đã đổi sau phép kiểm. Ghi tên phép kiểm và thay đổi. | Phép thử S13 đẩy một lô `WARN` rồi một lô `HOLD` cho thấy dùng `PUT` cả hai lần làm mất mốc công bố đạt trước đó. Cơ chế gửi chuyển sang `POST` cho lô thiếu mốc thành công. Lượt thử lại trên Pushgateway giữ đúng timestamp sau `HOLD`. |
| Một giới hạn còn lại và tình huống ảnh hưởng đến kết quả. | Bộ mẫu PII công khai dùng dữ liệu tổng hợp và chỉ đo email, số điện thoại di động Việt Nam cùng số định danh theo quy cách bài. Chỉ số 1,00 trên fixture chưa bảo đảm nhận ra tên riêng hoặc cách viết mới trong ghi chú. Luồng điều phối S11 mô phỏng sự kiện Airflow, còn S5 dùng mock của repo để kiểm bốn sai lệch và ghi một lượt 0 USD. Chưa có thực nghiệm với một LLM thật. |
| Mức dùng AI theo RULES, công cụ và phần đã dùng nếu có, cùng cách tự kiểm. | ChatGPT hỗ trợ nghiên cứu tài liệu và chuẩn bị yêu cầu. Codex hỗ trợ triển khai SQL, Python và CI, chạy kiểm thử, phân tích lỗi, rà soát và soạn hai báo cáo. Kết quả được đối chiếu bằng các phép kiểm CP1–CP5, lượt chạy tích hợp, bộ chấm công khai, manifest SHA-256 và bằng chứng sinh trong `results/`. |
