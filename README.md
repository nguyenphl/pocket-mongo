# pocket-mongo

App ôn phỏng vấn Senior/Staff về **MongoDB** trên Pocket CHIP (GTK 480×272). Phạm vi: MongoDB: schema design, ESR/explain, aggregation, atomic update/transaction, replica set/sharding, change stream/Outbox.
Engine dùng chung: `../pocket-techkit` (xem README đó để biết 10 chế độ, SRS, Mock, quy trình học).

## Nội dung hiện có
| Loại | Số lượng |
|---|---|
| Bài học 3 cấp | 9 |
| Bài ngắn 60s | 13 |
| Bài dài (case study) | 10 |
| Sự cố 25s | 14 |
| Quiz | 24 |
| Dạng đề / câu luyện | 7 / 30 |
| Why-Not (tự giải thích) | 35 |
| PV tự luận (rubric) | 10 |
| Lab viết code | 18 |

8 chủ đề: Schema Design & Modeling; Index, ESR & Explain; Aggregation & Search; Atomic Update & Concurrency; Transaction & Consistency; Replication & Sharding; Change Streams, Outbox & CDC; Ops, TTL & Data Lifecycle.

## Cấu trúc
- `mongo_data.py` — `SPEC` chính (+ nối `*_cases.py`, `*_labs.py` ở cuối file).
- `mongo_cases.py` — bài dài bổ sung. `mongo_labs.py` — lab.
- Launcher `pocket-mongo` + `pocket-mongo.desktop`.

## Sửa nội dung
Đọc `../pocket-techkit/CONTENT_SCHEMA.md`, rồi kiểm tra: `python3 -I ../pocket-techkit/lint_content.py mongo_data.py` (phải 0 lỗi).
Số phiên bản/tính năng nêu trong bài phải chắc chắn; chỗ chưa xác minh ghi rõ "chưa xác minh".
Deploy lên CHIP: `../pocket-techkit/deploy_all.sh` (chỉ khi chủ dự án đồng ý).
