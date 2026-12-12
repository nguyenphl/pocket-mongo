"""Curriculum & interview bank for pocket-mongo (Basic -> Mid -> Advanced)."""

SPEC = {
	"app_id": "pocket-mongo",
	"title": "MongoDB Mastery",
	"tagline": "Cơ bản -> WiredTiger/ESR Index -> Sharding/Replica & Phỏng vấn thực chiến",
	"lessons": [
		{
			"id": "mg_bson",
			"level": "basic",
			"title": "BSON vs JSON, ObjectId & Document 16MB",
			"steps": [
				{
					"tag": "Bản chất",
					"heading": "Vì sao MongoDB lưu BSON thay vì JSON thuần?",
					"body": "BSON (Binary JSON) lưu thêm độ dài từng field (giúp nhảy cóc bỏ qua field không cần đọc) và hỗ trợ kiểu dữ liệu gốc như Date, Int64, Decimal128, Binary mà JSON không có. Giới hạn 1 document là 16MB.",
					"code": "ObjectId (12 bytes) = [4B timestamp] + [5B random/process] + [3B counter]",
					"takeaway": "ObjectId tăng dần theo thời gian giúp chèn vào cuối B-Tree (ít phân mảnh), nhưng có thể lộ timestamp tạo.",
				},
				{
					"tag": "Thực tế",
					"heading": "WiredTiger Storage Engine & Document-level Locking",
					"body": "MongoDB dùng WiredTiger: dùng MVCC + Document-level locking (nhiều thread ghi cùng collection nhưng khác document không chặn nhau), nén dữ liệu mặc định bằng Snappy/zstd và ghi Journal (WAL) mỗi 100ms.",
					"takeaway": "Từ MongoDB 3.2+, WiredTiger dùng document-level concurrency (không còn khoá cả collection như MMAPv1 cũ).",
				},
			],
		},
		{
			"id": "mg_schema",
			"level": "basic",
			"title": "Embedding vs Referencing & 4 Schema Patterns",
			"steps": [
				{
					"tag": "Bản chất",
					"heading": "Nguyên tắc vàng: 'Data accessed together is stored together'",
					"body": "Embed (nhúng) khi quan hệ 1-1 hoặc 1-ít, đọc/cập nhật cùng lúc và mảng KHÔNG phình vô hạn. Reference (tham chiếu) khi 1-nhiều/nhiều-nhiều, dữ liệu con vượt 16MB, hoặc cần cập nhật độc lập.",
					"code": "// Order + LineItems (ít, đọc cùng lúc) -> Embed\n// User + 100k AuditLogs -> Reference (tránh mảng phình vô hạn)",
					"takeaway": "Tránh Unbounded Array (mảng tăng mãi) vì gây document relocation & vượt 16MB.",
				},
				{
					"tag": "Thực tế",
					"heading": "Subset Pattern & Bucket Pattern",
					"body": "Subset: chỉ nhúng 10 review mới nhất vào Product, phần còn lại để collection Reviews riêng (giảm RAM working set). Bucket: gom 60 điểm IoT/phút vào 1 document thay vì 60 document rời (giảm mạnh dung lượng index).",
					"takeaway": "Bucket Pattern cực mạnh cho Time-series/IoT; Subset Pattern giữ working set vừa RAM.",
				},
				{
					"tag": "Why-Not",
					"heading": "Hỏi ngược: Sao không Embed toàn bộ dữ liệu liên quan vào 1 Document cho khỏi Join?",
					"body": (
						"1) Giới hạn cứng 16MB BSON: Mảng nhúng tăng vô hạn (vd: comments, log thiết bị, lịch sử giao dịch) sớm muộn sẽ đụng trần 16MB làm crash thao tác ghi.\n"
						"2) Relocation & Fragmentation trên đĩa: Mỗi lần push thêm phần tử làm document phình to vượt chỗ cũ, WiredTiger phải cấp phát lại vùng nhớ mới và cập nhật lại toàn bộ Index trỏ tới nó.\n"
						"3) Lãng phí WiredTiger RAM Cache: Đọc 1 field nhỏ (vd: tên sản phẩm) nhưng Mongo phải nạp nguyên cục document nặng hàng MB vào RAM cache, đẩy các document nóng khác ra ngoài.\n"
						"4) Tranh chấp Write Lock: Mọi cập nhật vào comment/like đều tranh chấp lock trên CÙNG 1 document sản phẩm."
					),
					"fact": "Ngoại lệ: Dữ liệu con có số lượng nhỏ cố định (vd: Order + 1–20 OrderItems, User + 3 Addresses) và luôn đọc chung 100% thì Embed lại nhanh nhất vì chỉ tốn 1 disk seek.",
					"takeaway": "Embed khi 1-ít có giới hạn và đọc chung; tách Reference + Subset/Bucket khi tăng trưởng không giới hạn.",
				},
			],
		},
		{
			"id": "mg_esr",
			"level": "mid",
			"title": "Compound Index & Quy tắc vàng ESR (Equality - Sort - Range)",
			"steps": [
				{
					"tag": "Bản chất",
					"heading": "Tại sao thứ tự cột trong Compound Index (E -> S -> R) quyết định sống còn?",
					"body": (
						"1) Equality (`=`, `$in` đơn) đứng đầu: Cắt thu hẹp ngay phạm vi cây B-Tree xuống 1 nhánh duy nhất.\n"
						"2) Sort (`ORDER BY`) đứng giữa: Bên trong nhánh vừa cắt đó, dữ liệu ĐÃ được sắp xếp sẵn theo đúng chiều Sort -> MongoDB trả về thẳng mà KHÔNG tốn RAM để sort!\n"
						"3) Range (`$gt`, `$lt`, `$gte`) đứng cuối: Nếu đặt Range trước Sort, cây B-Tree sắp theo Range chứ không theo Sort -> MongoDB buộc phải đọc hết vùng Range vào RAM để sort lại, dễ nổ lỗi `Sort exceeded memory limit of 104857600 bytes` (100MB)!"
					),
					"diagram": (
						"Compound Index: { status:1, createdAt:-1, amount:1 }\n"
						"  [E] status = 'PAID'     (thu hẹp tập)\n"
						"   │\n"
						"  [S] createdAt DESC      (sẵn thứ tự -> 0 RAM sort)\n"
						"   │\n"
						"  [R] amount > 100        (quét khoảng cuối)"
					),
					"code": "// Query: find({ status: 'PAID', amount: { $gt: 100 } }).sort({ createdAt: -1 })\n// Index chuẩn ESR: { status: 1, createdAt: -1, amount: 1 }",
					"takeaway": "Luôn nhớ ESR: Equality trước, Sort giữa, Range cuối cùng.",
				},
				{
					"tag": "Nâng cao",
					"heading": "Covered Query, Partial Index vs sparse: true (Bẫy null) & TTL 60s",
					"body": (
						"1) Covered Query: Mọi field trong filter, sort VÀ projection đều nằm trong Index (bắt buộc `{ _id: 0 }` nếu `_id` không có trong index) -> `totalDocsExamined: 0`, đọc thẳng từ RAM index!\n"
						"2) `sparse: true` vs `partialFilterExpression`: `sparse` chỉ bỏ qua document THIẾU field, nhưng vẫn đánh index giá trị `null` (nếu field có `email: null` trên 2 doc -> Unique Sparse vẫn nổ E11000!). Dùng `partialFilterExpression: { email: { $type: 'string' } }` hoặc `{ status: 'PENDING' }` để lọc chính xác và tiết kiệm tới 80% RAM.\n"
						"3) TTL Index: Background thread chạy mỗi **60 giây** quét và xoá doc hết hạn -> luôn có jitter trễ 0–60s (hoặc hơn nếu đĩa bận), KHÔNG dùng cho logic nghiệp vụ đòi hỏi chính xác từng giây (vẫn phải lọc `expiresAt > now` khi query)."
					),
					"code": (
						"// Covered Query (totalDocsExamined === 0)\n"
						"db.orders.createIndex({ userId: 1, status: 1, total: 1 });\n"
						"db.orders.find({ userId: 42, status: 'PAID' }, { _id: 0, total: 1 }).explain('executionStats');\n\n"
						"// Partial Unique Index tránh bẫy null của sparse: true\n"
						"db.users.createIndex(\n"
						"  { email: 1 },\n"
						"  { unique: true, partialFilterExpression: { email: { $type: 'string' } } }\n"
						");\n\n"
						"// TTL Index (xoá sau 3600s, thread chạy mỗi 60s)\n"
						"db.sessions.createIndex({ createdAt: 1 }, { expireAfterSeconds: 3600 });"
					),
					"fact": "Multikey Index (field mảng) không thể dùng làm Covered Query nếu projection trả về chính field mảng đó hoặc khi compound index có 2 field đều là mảng (Mongo chặn Cartesian explosion).",
					"takeaway": "Covered Query cần `{ _id: 0 }`; dùng `partialFilterExpression` thay `sparse: true`; TTL có jitter ~60s.",
				},
			],
		},
		{
			"id": "mg_search",
			"level": "mid",
			"title": "Full-Text Search, Regex Traps & Collation",
			"steps": [
				{
					"tag": "Bẫy Regex",
					"heading": "Anchored Regex `/^prefix/` vs `/sub/` & Collation `strength: 2`",
					"body": (
						"1) Regex không neo đầu (`/abc/`) hoặc có cờ case-insensitive (`/^abc/i`): B-Tree lưu chuỗi theo thứ tự byte phân biệt hoa/thường nên KHÔNG thể nhảy tới điểm bắt đầu -> quét toàn bộ Index (full IXSCAN) hoặc COLLSCAN!\n"
						"2) Chỉ Regex neo đầu phân biệt hoa/thường (`/^abc/`) mới thực hiện được Index Range Scan (`['abc', 'abd')`).\n"
						"3) Cần tìm chính xác không phân biệt hoa/thường (`email` hoặc `username`)? Tạo Index kèm `collation: { locale: 'en', strength: 2 }` và truyền đúng `collation` đó vào query!"
					),
					"code": (
						"// XẤU: /i phá vỡ B-Tree range scan\n"
						"db.users.find({ email: /^alice@/i });\n\n"
						"// TỐT: Case-insensitive dùng Collation Index (strength: 2)\n"
						"db.users.createIndex({ email: 1 }, { collation: { locale: 'en', strength: 2 } });\n"
						"db.users.find({ email: 'Alice@Example.com' }).collation({ locale: 'en', strength: 2 });"
					),
					"fact": "Collation `strength: 1` bỏ qua cả dấu phụ (diacritics) lẫn hoa/thường; `strength: 2` chỉ bỏ qua hoa/thường nhưng vẫn phân biệt dấu.",
					"takeaway": "Chỉ `/^prefix/` dùng được B-Tree range scan; tìm không phân biệt hoa/thường dùng Collation `strength: 2`.",
				},
				{
					"tag": "Full-Text",
					"heading": "`$text` Index (Giới hạn 1/Collection) vs Atlas Search (Lucene)",
					"body": (
						"1) `$text` Index tích hợp sẵn: Tách từ (tokenization), bỏ stop words và **stemming** theo ngôn ngữ (`running` -> `run`), hỗ trợ `$search` và `$meta: 'textScore'`. Tuy nhiên có 3 giới hạn cứng: **chỉ tối đa 1 `$text` index mỗi collection**, không hỗ trợ fuzzy/typo tolerance, và không kết hợp tốt với sort phức tạp như ESR.\n"
						"2) Atlas Search (`$search` stage): Chạy Apache Lucene sidecar (`mongot`), hỗ trợ nhiều index/field, fuzzy matching (`fuzzy: { maxEdits: 2 }`), autocomplete n-gram, highlight và faceted search."
					),
					"code": (
						"// Native $text index (tối đa 1 index/collection)\n"
						"db.articles.createIndex({ title: 'text', body: 'text' }, { default_language: 'english' });\n"
						"db.articles.find(\n"
						"  { $text: { $search: '\"wiredtiger cache\" -mmap' } },\n"
						"  { score: { $meta: 'textScore' } }\n"
						").sort({ score: { $meta: 'textScore' } });"
					),
					"takeaway": "Native `$text` chỉ có 1 index/collection và không có fuzzy; search sản phẩm phức tạp dùng Atlas Search (Lucene) hoặc Elasticsearch.",
				},
			],
		},
		{
			"id": "mg_agg",
			"level": "mid",
			"title": "Aggregation Pipeline & Tối ưu $match / $lookup",
			"steps": [
				{
					"tag": "Thực tế",
					"heading": "Đặt $match và $project càng sớm càng tốt",
					"body": "$match đầu pipeline mới tận dụng được B-Tree Index! Nếu đặt $match sau $group hoặc $unwind, Mongo phải quét toàn bộ collection. Dùng $project sớm để cắt bỏ field thừa trước khi truyền qua các stage sau.",
					"code": "db.orders.aggregate([\n  { $match: { status: 'PAID' } },\n  { $group: { _id: '$userId', total: { $sum: '$amount' } } }\n])",
					"takeaway": "$match + $sort đầu pipeline tận dụng Index; hạn chế $unwind mảng khổng lồ trước khi lọc.",
				},
			],
		},
		{
			"id": "mg_rs",
			"level": "adv",
			"title": "Replica Set, WriteConcern & ReadConcern",
			"steps": [
				{
					"tag": "Bản chất",
					"heading": "Oplog & Bầu chọn Primary (Election)",
					"body": "Replica Set có 1 Primary nhận ghi và các Secondary đọc Oplog (capped collection) từ Primary để đồng bộ bất đồng bộ. Nên dùng số node lẻ (3, 5) để bầu Primary không bị hoà (split-brain).",
					"takeaway": "Luôn dùng số node voting lẻ (3 hoặc 5) để đạt quorum đa số khi mất 1 node.",
				},
				{
					"tag": "Nâng cao",
					"heading": "Chống mất dữ liệu khi Failover: w:'majority' & readConcern:'majority'",
					"body": "Nếu ghi với w:1, Primary nhận xong báo OK nhưng chưa kịp chép sang Secondary thì Primary sập -> dữ liệu bị Rollback khi Primary cũ sống lại! Kết hợp w:'majority' + readConcern:'majority' đảm bảo dữ liệu đã an toàn ở đa số node và không đọc phải dữ liệu sắp bị rollback.",
					"diagram": (
						"  [Client] ──▶ [Primary] (w:'majority')\n"
						"                  │ Oplog sync\n"
						"         ┌────────┴────────┐\n"
						"         ▼                 ▼\n"
						"   [Secondary 1]     [Secondary 2]\n"
						"   (ACK >= 2/3 nodes => No Rollback!)"
					),
					"code": "db.orders.insertOne({ total: 500 }, { writeConcern: { w: 'majority', j: true } })",
				},
				{
					"tag": "Why-Not",
					"heading": "Hỏi ngược: Sao không giữ `w: 1` mãi cho nhanh mà phải chịu chậm `w: 'majority'`?",
					"body": (
						"1) Cơ chế bất đồng bộ của Oplog: Với `w: 1`, Primary ghi xong vào WiredTiger RAM/Journal là báo OK ngay cho client, TRƯỚC KHI các node Secondary kịp kéo bản ghi Oplog về.\n"
						"2) Nguy cơ Rollback mất dữ liệu thật: Nếu Primary sập nguồn ngay lúc đó, một Secondary chưa có dữ liệu kia sẽ được bầu làm Primary mới (vì nó có đa số phiếu). Khi node cũ sống lại, nó phải tự ROLLBACK bỏ đi các bản ghi chưa từng được nhân bản sang đa số!\n"
						"3) Dirty Read nếu thiếu `readConcern: 'majority'`: Client đọc ở Primary hoặc Secondary với `local` có thể đọc phải dữ liệu sắp bị rollback."
					),
					"fact": "Ngoại lệ: Telemetry, clickstream, view counter chấp nhận mất vài giây cuối khi failover có thể dùng `w: 1` (hoặc `w: 0` cho fire-and-forget) để tối đa throughput.",
					"takeaway": "Dữ liệu tài chính/đơn hàng luôn dùng `w: 'majority'` + `readConcern: 'majority'`.",
				},
			],
		},
		{
			"id": "mg_shard",
			"level": "adv",
			"title": "Sharding, Chọn Shard Key & Tránh Jumbo Chunks",
			"steps": [
				{
					"tag": "Nâng cao",
					"heading": "3 Tiêu chí vàng chọn Shard Key",
					"body": "1) Cardinality cao (nhiều giá trị khác nhau -> không chọn 'status' chỉ có 3 giá trị gây Jumbo Chunk không tách được). 2) Frequency phân bố đều (tránh hotspot). 3) Không tăng đơn điệu nếu ghi tuần tự (ObjectId/timestamp dồn hết vào 1 shard cuối -> dùng Hashed Shard Key hoặc Compound Key).",
					"diagram": (
						"Ranged (_id/createdAt) -> HOTSPOT:\n"
						"  Shard1 [   ]  Shard2 [   ]  Shard3 [████ 100%]\n\n"
						"Hashed ({ tenantId:1, _id:'hashed' }) -> ĐỀU:\n"
						"  Shard1 [██ ]  Shard2 [██ ]  Shard3 [██ ]"
					),
					"code": "sh.shardCollection('app.events', { tenantId: 1, _id: 'hashed' })",
					"takeaway": "Shard Key xấu (vd: createdAt) dồn 100% write vào 1 shard; query thiếu shard key gây Scatter-Gather toàn cụm.",
				},
				{
					"tag": "Why-Not",
					"heading": "Hỏi ngược: Sao không dùng `_id` hoặc `createdAt` làm Ranged Shard Key cho đơn giản?",
					"body": (
						"1) Monotonic Hotspot (Nút cổ chai 1 shard): ObjectId và timestamp luôn tăng dần theo thời gian. Trong Ranged Sharding, mọi giá trị lớn nhất luôn rơi vào cùng 1 Chunk cuối cùng nằm trên 1 Shard duy nhất -> 100% traffic ghi đổ dồn vào 1 máy, 7 shard còn lại ngồi chơi!\n"
						"2) Chậm Splitter/Balancer: Balancer phải liên tục chia nhỏ và di chuyển chunk từ shard nóng sang shard khác, gây tốn thêm I/O mạng và đĩa.\n"
						"3) Scatter-Gather nếu thiếu prefix: Nếu sau này query theo `userId` hoặc `tenantId` mà Shard Key chỉ là `_id`, `mongos` buộc phải hỏi TẤT CẢ shard."
					),
					"fact": "Ngoại lệ: Nếu dữ liệu cũ ít đọc và bạn kết hợp Zone Sharding theo tháng (archived shards) với lượng ghi vừa phải, Ranged time-based mới có ích cho việc drop/archive theo tháng.",
					"takeaway": "Dùng Hashed Shard Key hoặc Compound Key `{ tenantId: 1, _id: 'hashed' }` để phân tán write đều.",
				},
			],
		},
		{
			"id": "mg_ops",
			"level": "adv",
			"title": "Atomic Updates, Oversell, Optimistic Lock & Multi-Doc Tx",
			"steps": [
				{
					"tag": "Chống Oversell",
					"heading": "Tại sao `findOne` + `replaceOne` thất bại & Cách sửa bằng Atomic / Optimistic Lock",
					"body": (
						"1) Read-Modify-Write (`findOne` -> tính ở app -> `replaceOne`): 2 request Flash Sale cùng đọc `qty: 1`, cùng trừ thành `0` và ghi đè -> **Oversell / Lost Update**!\n"
						"2) Atomic Conditional Update: Đẩy điều kiện `qty: { $gte: n }` và `$inc: { qty: -n }` vào `findOneAndUpdate`. Thao tác trên 1 document đơn lẻ ở WiredTiger luôn **atomic**.\n"
						"3) Optimistic Concurrency Control (OCC): Khi logic phức tạp cần đọc về app tính toán, gắn field `version` và lọc `{ _id, version }` kèm `$inc: { version: 1 }`; nếu `matchedCount === 0` thì retry hoặc báo xung đột."
					),
					"code": (
						"// 1) Atomic chống oversell (không cần Transaction!)\n"
						"const doc = await db.inventory.findOneAndUpdate(\n"
						"  { _id: sku, qty: { $gte: buyQty } },\n"
						"  { $inc: { qty: -buyQty } },\n"
						"  { returnDocument: 'after' }\n"
						");\n\n"
						"// 2) Optimistic Locking với version\n"
						"const res = await db.orders.updateOne(\n"
						"  { _id: orderId, version: currentVer },\n"
						"  { $set: { status: 'CONFIRMED' }, $inc: { version: 1 } }\n"
						");"
					),
					"fact": "1 document đơn lẻ ở MongoDB luôn atomic ở mức storage engine; chỉ dùng Multi-Document Transaction khi phải sửa đồng thời nhiều document khác nhau.",
					"takeaway": "Chống oversell bằng `findOneAndUpdate({ qty: { $gte: n } }, { $inc: { qty: -n } })` hoặc OCC `version`.",
				},
				{
					"tag": "Transaction",
					"heading": "Multi-Doc Transaction, `WriteConflict` & Deterministic Document Ordering",
					"body": (
						"1) WiredTiger dùng **Snapshot Isolation** cho Multi-Doc Transaction: không đợi lock lâu như SQL bi quan, mà nếu 2 transaction cùng sửa 1 document, transaction thứ 2 nhận ngay **`WriteConflict` (`TransientTransactionError`)** và bị abort!\n"
						"2) Luôn dùng `session.withTransaction(...)` để driver tự retry khi gặp `TransientTransactionError` hoặc `UnknownTransactionCommitResult`.\n"
						"3) Giảm `WriteConflict` / deadlock logic khi chuyển kho nhiều SKU hoặc chuyển tiền nhiều ví: **sắp xếp danh sách `_id` theo thứ tự tăng dần (deterministic ordering)** trước khi cập nhật trong transaction!"
					),
					"code": (
						"// Tránh deadlock / giảm WriteConflict bằng sort ID tăng dần\n"
						"const ids = [fromId, toId].sort();\n"
						"await session.withTransaction(async () => {\n"
						"  // Luôn thao tác theo thứ tự cố định ids[0] -> ids[1]\n"
						"  await db.wallets.updateOne({ _id: fromId, bal: { $gte: amt } }, { $inc: { bal: -amt } }, { session });\n"
						"  await db.wallets.updateOne({ _id: toId }, { $inc: { bal: amt } }, { session });\n"
						"});"
					),
					"fact": "Transaction mặc định có `transactionLifetimeLimitSeconds = 60s` và yêu cầu Replica Set / Sharded Cluster (oplog).",
					"takeaway": "Dùng `withTransaction()` để auto-retry `WriteConflict`, giữ tx ngắn < 60s và sort ID trước khi lock nhiều doc.",
				},
				{
					"tag": "CDC & Batch",
					"heading": "Change Streams (CDC Real-time), bulkWrite & Time-Series Collection",
					"body": "Change Streams theo dõi Oplog theo thời gian thực để bắn thông báo hoặc đồng bộ sang Elastic/Kafka (lưu `resumeToken` để nối tiếp sau restart, hoặc kết hợp Outbox Pattern khi cần gắn chặt với Transaction). Với batch hàng nghìn ghi, dùng `bulkWrite(..., { ordered: false })` để các lệnh chạy song song không dừng nếu 1 dòng lỗi. Time-Series Collection tự gom bucket và nén cực mạnh cho IoT/Metrics.",
					"fact": "Change Streams yêu cầu Replica Set (hoặc Sharded Cluster) và `fullDocument: 'updateLookup'` nếu cần đọc toàn bộ doc mới khi update.",
					"takeaway": "Change Streams + `resumeToken` cho CDC real-time; `bulkWrite(ordered: false)` tăng tốc batch ingest.",
				},
			],
		},
		{
			"id": "mg_senior_diag",
			"level": "adv",
			"title": "[Senior] Soi explain('executionStats'), Idempotency & Schema Versioning",
			"steps": [
				{
					"tag": "Debug Prod",
					"heading": "Đọc tỷ lệ vàng trên explain('executionStats')",
					"body": "Đừng chỉ nhìn query chạy nhanh lúc dev. Chạy `.explain('executionStats')` và soi 3 con số: `executionTimeMillis`, `totalKeysExamined`, và `totalDocsExamined` vs `nReturned`. Nếu `nReturned = 10` mà `totalDocsExamined = 500.000` -> Index đang không lọc được hoặc thiếu ESR!",
					"diagram": (
						"executionStats checklist:\n"
						"  stage: COLLSCAN (Xấu!) vs IXSCAN (Tốt!)\n"
						"  totalDocsExamined / nReturned ≈ 1:1 (Lý tưởng)\n"
						"  totalDocsExamined == 0 -> Covered Query!"
					),
					"code": "db.orders.find({ userId: 42, status: 'PAID' }).explain('executionStats')",
					"fact": "Nếu thấy `stage: SORT` (không phải `SORT_KEY_GENERATOR`) trên explain -> Mongo đang phải sort trên RAM (nguy cơ đụng trần 100MB!).",
					"takeaway": "Luôn tối ưu để đạt IXSCAN + tỷ lệ totalDocsExamined/nReturned gần 1:1 (hoặc 0 với Covered Query).",
				},
				{
					"tag": "Kiến trúc",
					"heading": "Idempotency với Unique Index + $setOnInsert & Schema Versioning",
					"body": "Khi consume Kafka/SQS bị giao trùng (at-least-once), dùng Unique Index trên `eventId` kết hợp `updateOne({ eventId }, { $setOnInsert: payload }, { upsert: true })` để xử lý idempotent 100% ở mức DB. Khi đổi cấu trúc document lớn, thêm `schemaVersion: 2` và dùng Lazy Migration khi app đọc bản ghi cũ.",
					"code": "db.processed_events.updateOne(\n  { eventId: msg.id }, { $setOnInsert: { at: new Date() } }, { upsert: true }\n);",
					"fact": "Trong MongoDB Multi-document Transaction, nếu 2 transaction chạm cùng 1 document sẽ ném `TransientTransactionError` -> luôn bọc retry loop hoặc dùng `withTransaction()` driver helper!",
					"takeaway": "Dùng Unique Index + $setOnInsert cho Idempotency; schemaVersion + Lazy Migration cho 0-downtime schema evolution.",
				},
			],
		},
	],
	"shorts": [
		{"id": "mgs1", "title": "Quy tắc ESR", "core": "Thứ tự Compound Index: Equality → Sort → Range.", "analogy": "Tìm đúng kệ sách (Equality), xếp theo thứ tự năm (Sort), rồi lấy từ năm 2020–2024 (Range).", "one_liner": "Đặt Sort trước Range trong Compound Index để tránh sort in-memory tràn 100MB."},
		{"id": "mgs2", "title": "w:1 vs w:'majority'", "core": "w:1 chỉ đợi Primary ghi RAM/oplog; w:'majority' đợi đa số node xác nhận.", "analogy": "Gửi thư cho 1 người giữ vs sao lưu cho cả nhóm 3 người cùng ký nhận trước khi báo xong.", "one_liner": "w:1 nhanh nhưng có thể bị rollback khi Primary sập; dữ liệu quan trọng phải dùng w:'majority'."},
		{"id": "mgs3", "title": "Unbounded Array", "core": "Mảng nhúng tăng vô hạn làm document bị cấp phát lại chỗ và vượt 16MB.", "analogy": "Nhét mãi quần áo vào 1 vali nhỏ: mỗi lần đầy lại phải mua vali to hơn chuyển sang.", "one_liner": "Nếu mảng con vượt vài trăm phần tử hoặc tăng mãi, chuyển sang Referencing hoặc Bucket Pattern."},
		{"id": "mgs4", "title": "Shard Key Hotspot", "core": "Dùng timestamp/_id làm Ranged Shard Key dồn toàn bộ write vào 1 shard cuối.", "analogy": "Mở 10 quầy thu ngân nhưng bắt mọi khách tới sau xếp chung vào quầy số 10.", "one_liner": "Tránh shard key tăng đơn điệu cho workload ghi nhiều; dùng Hashed Key hoặc Compound Key."},
		{"id": "mgs5", "title": "Scatter-Gather Query", "core": "Query trên Sharded Cluster không chứa Shard Key buộc mongos hỏi TẤT CẢ shard.", "analogy": "Không nhớ tên tỉnh nên phải gọi hỏi hết 63 bưu điện thay vì gọi đúng 1 nơi.", "one_liner": "Luôn thiết kế Shard Key gắn với field thường có trong filter (như tenantId / userId)."},
		{"id": "mgs6", "title": "Tỷ lệ 1:1 trong explain()", "core": "totalDocsExamined nên xấp xỉ nReturned (hoặc = 0 nếu Covered Query).", "analogy": "Mở đúng 10 hồ sơ để lấy 10 người, thay vì lật 500.000 hồ sơ mới chọn ra 10.", "one_liner": "Soi executionStats kiểm tra COLLSCAN, SORT stage trên RAM và tỷ lệ DocsExamined/nReturned."},
		{"id": "mgs7", "title": "Covered Query & { _id: 0 }", "core": "Mọi field trong filter, sort và projection đều nằm trong Index -> totalDocsExamined = 0.", "analogy": "Đọc mục lục bìa sau sách đã có đủ tên và số trang nên khỏi cần lật ruột sách.", "one_liner": "Luôn thêm { _id: 0 } nếu _id không nằm trong Compound Index để đạt Covered Query."},
		{"id": "mgs8", "title": "Bẫy null của sparse: true", "core": "sparse: true chỉ bỏ qua doc thiếu field, vẫn index giá trị null; partialFilterExpression lọc chuẩn hơn.", "analogy": "Thùng thư bỏ qua nhà không có hộp thư, nhưng vẫn ghi số nhà cho hộp thư trống (null) rồi báo trùng.", "one_liner": "Dùng partialFilterExpression: { email: { $type: 'string' } } thay sparse: true cho Unique Index optional."},
		{"id": "mgs9", "title": "TTL Index 60s & Jitter", "core": "Background thread TTL chạy mỗi 60 giây nên document hết hạn có thể sống thêm 0–60s.", "analogy": "Xe rác đi gom theo khung giờ mỗi phút một lần, không đứng canh từng giây bên thùng rác.", "one_liner": "Không dựa vào TTL để chặn logic hết hạn chính xác từng giây; luôn lọc expiresAt > now khi đọc."},
		{"id": "mgs10", "title": "Regex /^prefix/ vs /i & Collation", "core": "Chỉ /^prefix/ phân biệt hoa/thường mới dùng B-Tree range scan; /i hoặc /sub/ quét toàn bộ index.", "analogy": "Từ điển xếp theo A-Z hoa/thường: tìm 'Ng...' mở đúng trang N, còn tìm '*ng*' hoặc không phân biệt hoa/thường phải lật từ đầu.", "one_liner": "Tìm email/tên không phân biệt hoa/thường hãy tạo Index với collation: { locale: 'en', strength: 2 }."},
		{"id": "mgs11", "title": "$text Index vs Atlas Search", "core": "$text index giới hạn 1 index/collection, có stemming nhưng không có fuzzy; Atlas Search dùng Lucene.", "analogy": "$text giống công cụ Ctrl+F có từ điển gốc từ; Atlas Search là cả bộ máy Google/Lucene thu nhỏ.", "one_liner": "Cần fuzzy typo, autocomplete, nhiều field search phức tạp thì dùng Atlas Search thay $text."},
		{"id": "mgs12", "title": "Atomic Update vs Optimistic Lock", "core": "findOneAndUpdate({ qty: { $gte: n } }, { $inc: { qty: -n } }) chống oversell; OCC dùng version.", "analogy": "Đặt cọc trừ thẳng tại quầy (atomic) thay vì hỏi còn hàng không rồi mới điền phiếu nộp lại (race condition).", "one_liner": "1 document đơn lẻ đã atomic sẵn ở WiredTiger; chỉ dùng Multi-Doc Tx khi sửa nhiều document."},
		{"id": "mgs13", "title": "WriteConflict & Deterministic Order", "core": "Multi-doc Tx dùng Snapshot Isolation: đụng cùng doc ném WriteConflict; sort ID tăng dần để giảm xung đột.", "analogy": "Hai người cùng vào kho lấy hàng: quy ước luôn đi từ kệ A -> kệ B thì không bao giờ đứng chặn nhau giữa lối.", "one_liner": "Luôn bọc tx trong withTransaction() để auto-retry TransientTransactionError và sort ID trước khi lock."},
	],
	"twists": [
		{
			"scenario": "Sharded Cluster có 8 shard nhưng shard-8 CPU 100% và đầy đĩa, trong khi 7 shard còn lại nhàn rỗi dù lưu lượng ghi rất đều!",
			"options": [
				"Shard Key dùng ObjectId hoặc createdAt dạng Ranged nên mọi bản ghi mới dồn vào chunk lớn nhất ở shard-8; đổi sang Hashed/Compound Shard Key",
				"Thiếu TTL Index trên collection",
				"Do Read Preference đang đặt là primaryPreferred",
				"WiredTiger nén dữ liệu chưa đủ mạnh",
			],
			"answer": 0,
			"why": "Giá trị tăng đơn điệu luôn rơi vào range cuối cùng của Ranged Sharding, biến cluster 8 shard thành 1 node ghi đơn.",
			"interview_say": "Đây là monotonic shard key hotspot; khắc phục bằng hashed shard key hoặc prefix có cardinality cao như tenantId.",
		},
		{
			"scenario": "Query tìm đơn hàng lọc theo status='PAID', amount > 100 và sort theo createdAt báo lỗi 'Sort exceeded memory limit of 104857600 bytes'.",
			"options": [
				"Index đang để (status, amount, createdAt) sai quy tắc ESR; đổi thành (status, createdAt, amount)",
				"Document vượt quá giới hạn 16MB",
				"Replica Set bị mất quorum bầu Primary",
				"MongoDB không hỗ trợ sort trên trường Date",
			],
			"answer": 0,
			"why": "Range (amount > 100) đứng trước Sort (createdAt) nên index không giữ thứ tự sort được, buộc Mongo sort trên RAM (giới hạn 100MB).",
			"interview_say": "Sắp lại Compound Index theo đúng thứ tự ESR: Equality (status) -> Sort (createdAt) -> Range (amount).",
		},
		{
			"scenario": "Collection lưu log thiết bị có trường comments là mảng nhúng, sau 6 tháng tốc độ insert giảm thê thảm và nhiều document báo vượt 16MB.",
			"options": [
				"Dính anti-pattern Unbounded Array; tách ra collection riêng hoặc áp dụng Bucket / Subset Pattern",
				"Cần chuyển từ BSON sang JSON text",
				"Tăng writeConcern lên w:3",
				"Chuyển hết toàn bộ sang Transaction ACID",
			],
			"answer": 0,
			"why": "Document lớn dần phải cấp phát lại vùng nhớ trên đĩa, làm tăng fragmentation và chạm trần 16MB BSON.",
			"interview_say": "Không embed mảng tăng vô hạn; tách sang collection con có reference hoặc dùng Bucket Pattern.",
		},
		{
			"scenario": "Consumer xử lý thanh toán nhận trùng 1 message từ Kafka khiến đơn hàng có nguy cơ bị trừ tiền 2 lần khi dùng MongoDB!",
			"options": [
				"Tạo Unique Index trên idempotencyKey/eventId + updateOne(..., {$setOnInsert}, {upsert:true}) để chặn trùng nguyên tử",
				"Đọc findOne() trước rồi mới insertOne() ở code app",
				"Đổi readPreference sang secondary",
				"Tăng WiredTiger cache lên 80% RAM",
			],
			"answer": 0,
			"why": "findOne() rồi insertOne() có cửa sổ Race Condition khi 2 worker chạy song song; Unique Index + $setOnInsert khoá trùng ở mức storage engine.",
			"interview_say": "Luôn đảm bảo idempotency ở tầng DB bằng Unique Index + upsert/$setOnInsert thay vì check-then-insert ở app.",
		},
	],
	"deeps": [
		{
			"id": "mgd1",
			"title": "Case Study: Thiết kế Schema MongoDB cho Hệ thống Đơn hàng & Lịch sử Sản phẩm",
			"sections": [
				("1. Bài toán", "Mỗi Product có hàng nghìn Review; mỗi Order có 1–20 món và giá sản phẩm có thể đổi sau khi đặt hàng."),
				("2. Extended Reference cho Order", "Trong Order, nhúng sẵn danh sách items kèm snapshot (productId, name, unitPrice lúc mua) — vừa tránh $lookup khi xem đơn, vừa giữ đúng giá lịch sử khi giá gốc thay đổi!"),
				("3. Subset Pattern cho Product", "Trên Product chỉ nhúng 5 review mới nhất + avgRating; toàn bộ review lưu ở collection reviews có index (productId, createdAt DESC)."),
			],
			"code": "// Order document\n{ _id, userId, status: 'PAID', items: [{ productId, title, priceAtPurchase, qty }], total }",
			"qa_q": "Khi nào nên dùng Multi-Document ACID Transaction trong MongoDB?",
			"qa_a": "Chỉ dùng khi bắt buộc cập nhật đồng bộ nhiều document khác collection (như chuyển tiền giữa 2 ví). Còn 1 document đơn lẻ đã atomic sẵn ở MongoDB nên ưu tiên gom dữ liệu liên quan vào 1 document.",
		},
	],
	"topic_drills": [
		{
			"id": "drill_esr_covered",
			"title": "ESR Compound Index & Covered Query",
			"summary": "Thứ tự Equality-Sort-Range, in-memory SORT 100MB, Covered Query (_id: 0) và explain('executionStats').",
			"questions": [
				{
					"id": "mgd_esr_1",
					"q": "Query dưới đây chạy chậm và thỉnh thoảng nổ lỗi 'Sort exceeded memory limit of 104857600 bytes'. Compound Index nào chuẩn ESR nhất?",
					"code": "db.orders.find({ tenantId: 't1', total: { $gte: 500 } }).sort({ createdAt: -1 }).limit(20)",
					"options": [
						"{ tenantId: 1, createdAt: -1, total: 1 }",
						"{ tenantId: 1, total: 1, createdAt: -1 }",
						"{ createdAt: -1, tenantId: 1, total: 1 }",
						"{ total: 1, createdAt: -1, tenantId: 1 }",
					],
					"answer": 0,
					"explain": "Theo quy tắc ESR: Equality (tenantId) đứng đầu để thu hẹp nhánh B-Tree, Sort (createdAt: -1) đứng giữa để trả về sẵn thứ tự không tốn RAM sort, Range (total: $gte) đứng cuối.",
				},
				{
					"id": "mgd_esr_2",
					"q": "Đã tạo index { status: 1, createdAt: -1, amount: 1 }. Vì sao query sau vẫn báo totalDocsExamined > 0 thay vì Covered Query (0)?",
					"code": "db.orders.find({ status: 'PAID', amount: { $gt: 100 } }, { createdAt: 1, amount: 1 }).sort({ createdAt: -1 })",
					"options": [
						"Projection mặc định vẫn trả về `_id`, mà `_id` không nằm trong Compound Index nên phải thêm `_id: 0`",
						"Covered Query không hỗ trợ điều kiện Range `$gt`",
						"Covered Query không hỗ trợ `.sort()`",
						"MongoDB không hỗ trợ Covered Query trên collection có quá 1 triệu document",
					],
					"answer": 0,
					"explain": "Mặc định MongoDB luôn trả về `_id`. Nếu `_id` không nằm trong index, engine bắt buộc phải fetch document gốc để lấy `_id` -> muốn `totalDocsExamined: 0` phải chỉ định `{ _id: 0, createdAt: 1, amount: 1 }`.",
				},
				{
					"id": "mgd_esr_3",
					"q": "Khi dùng `$in` với một danh sách nhỏ giá trị như `{ status: { $in: ['PAID', 'SHIPPED'] }, createdAt: { $gt: d } }` và `.sort({ createdAt: -1 })`, điều gì xảy ra với index `{ status: 1, createdAt: -1 }`?",
					"options": [
						"`$in` tạo nhiều nhánh Equality nên Mongo phải merge-sort các nhánh hoặc dùng `SORT` trên RAM nếu không tối ưu",
						"`$in` luôn ép MongoDB chạy COLLSCAN 100% collection",
						"Index `{ status: 1, createdAt: -1 }` không thể dùng cho `$in`",
						"MongoDB tự động chuyển `$in` thành `$text` search",
					],
					"answer": 0,
					"explain": "`$in` với nhiều giá trị tương đương nhiều Equality lookup riêng lẻ trên B-Tree; MongoDB có thể phải thực hiện in-memory SORT (hoặc IXSCAN nhiều nhánh) tuỳ selectivity và cardinality.",
				},
				{
					"id": "mgd_esr_4",
					"q": "Trong `explain('executionStats')`, cặp chỉ số nào chứng tỏ Index đang lọc cực kém dù vẫn thấy `stage: 'IXSCAN'`?",
					"options": [
						"`totalKeysExamined: 450000`, `totalDocsExamined: 450000`, `nReturned: 12`",
						"`totalKeysExamined: 12`, `totalDocsExamined: 0`, `nReturned: 12`",
						"`totalKeysExamined: 15`, `totalDocsExamined: 12`, `nReturned: 12`",
						"`executionTimeMillis: 1`, `totalDocsExamined: 1`, `nReturned: 1`",
					],
					"answer": 0,
					"explain": "IXSCAN không đồng nghĩa với nhanh! Nếu phải duyệt 450.000 keys/docs chỉ để trả về 12 docs, index đang đặt sai thứ tự cột hoặc thiếu điều kiện lọc có selectivity cao.",
				},
				{
					"id": "mgd_esr_5",
					"q": "Tại sao MongoDB từ chối tạo Compound Index `{ tags: 1, categories: 1 }` nếu cả `tags` và `categories` đều là Array trong cùng 1 document?",
					"options": [
						"Để tránh Cartesian explosion (tích Đề-các m*n index entries cho 1 document)",
						"Vì BSON không cho phép 2 mảng trong cùng 1 document",
						"Vì Multikey Index chỉ hỗ trợ kiểu số nguyên",
						"Vì WiredTiger không nén được index chứa mảng",
					],
					"answer": 0,
					"explain": "Nếu 1 doc có 100 tags và 100 categories, compound multikey sẽ tạo 10.000 entries chỉ cho 1 doc. MongoDB giới hạn tối đa 1 array field trong 1 Compound Index.",
				},
			],
		},
		{
			"id": "drill_search_collation",
			"title": "Full-Text Search, Regex & Collation",
			"summary": "Bẫy regex /sub/ và /i, anchored prefix /^abc/, Collation strength: 2, $text vs Atlas Search.",
			"questions": [
				{
					"id": "mgd_search_1",
					"q": "Collection `users` có 10 triệu doc và đã đánh index `{ email: 1 }`. Query nào sau đây dùng được B-Tree Index Range Scan hiệu quả nhất?",
					"code": "// A: /^alice@/\n// B: /^alice@/i\n// C: /alice/\n// D: /.*alice$/",
					"options": [
						"Query A: `db.users.find({ email: /^alice@/ })`",
						"Query B: `db.users.find({ email: /^alice@/i })`",
						"Query C: `db.users.find({ email: /alice/ })`",
						"Query D: `db.users.find({ email: /.*alice$/ })`",
					],
					"answer": 0,
					"explain": "Chỉ regex neo đầu (`^`) VÀ phân biệt hoa/thường (không có cờ `i`) mới khoanh vùng được range liên tục trên B-Tree. Cờ `/i` hoặc không neo đầu đều buộc quét toàn bộ index.",
				},
				{
					"id": "mgd_search_2",
					"q": "Bạn cần tìm `email` chính xác không phân biệt hoa/thường (`'Alice@Co.com' == 'alice@co.com'`) ở tốc độ O(log N) mà KHÔNG lưu thêm field `email_lower`. Cách chuẩn nhất?",
					"options": [
						"Tạo index với `collation: { locale: 'en', strength: 2 }` và truyền đúng collation đó vào `.find()`",
						"Dùng regex `/^alice@co\\.com$/i` trên index `{ email: 1 }` thường",
						"Tạo `$text` index trên `email`",
						"Dùng `$where` với `toLowerCase()`",
					],
					"answer": 0,
					"explain": "Collation `strength: 2` bỏ qua hoa/thường ở tầng B-Tree index. Lưu ý query bắt buộc phải truyền đúng `collation` khớp với định nghĩa index mới dùng được index đó.",
				},
				{
					"id": "mgd_search_3",
					"q": "Giới hạn kiến trúc nào của MongoDB native `$text` index thường khiến team phải chuyển sang Atlas Search (Lucene) hoặc Elasticsearch?",
					"options": [
						"Mỗi collection chỉ được tối đa 1 `$text` index và không hỗ trợ fuzzy/typo matching",
						"`$text` index không hỗ trợ tiếng Anh stemming",
						"`$text` index bắt buộc phải dùng Multi-document Transaction",
						"`$text` index không thể dùng với `.limit()`",
					],
					"answer": 0,
					"explain": "MongoDB chỉ cho phép 1 `$text` index duy nhất trên mỗi collection, không có fuzzy typo tolerance (`maxEdits`), không có n-gram autocomplete tốt như Lucene.",
				},
				{
					"id": "mgd_search_4",
					"q": "Trong `$text: { $search: '\"wiredtiger cache\" -mmap' }`, cú pháp dấu ngoặc kép và dấu `-` có ý nghĩa gì?",
					"options": [
						"Tìm chính xác cụm từ `'wiredtiger cache'` và loại trừ các document có chứa `'mmap'`",
						"Tìm OR giữa `wiredtiger`, `cache`, `mmap`",
						"Chạy regex case-insensitive cho cả cụm",
						"Ép Atlas Search bỏ qua stop words",
					],
					"answer": 0,
					"explain": "Trong `$text.$search`, ngoặc kép `\"...\"` biểu thị exact phrase match (AND theo đúng thứ tự từ), còn tiền tố `-word` là negation (loại trừ document chứa từ đó).",
				},
			],
		},
		{
			"id": "drill_atomic_occ",
			"title": "Oversell, Atomic Update & Optimistic Lock",
			"summary": "Chống race condition Flash Sale, findOneAndUpdate, version-based OCC, vì sao 1 doc không cần Tx.",
			"questions": [
				{
					"id": "mgd_atom_1",
					"q": "Flash Sale còn `qty: 1`. Hai request đồng thời chạy `doc = findOne({ _id: sku })`, thấy `qty >= 1` rồi gọi `replaceOne({ _id: sku }, { ...doc, qty: doc.qty - 1 })`. Kết quả là gì?",
					"options": [
						"Cả 2 cùng thành công và ghi đè `qty: 0` -> Oversell bán 2 cái khi kho chỉ có 1 (Lost Update)",
						"MongoDB tự động khoá doc khi `findOne()` nên request thứ 2 bị chặn",
						"Request thứ 2 tự động nhận lỗi `DuplicateKey`",
						"WiredTiger tự động trừ thành `qty: -1`",
					],
					"answer": 0,
					"explain": "`findOne()` không giữ write lock cho tới `replaceOne()`. Hai thread cùng đọc `qty: 1` rồi cùng ghi `qty: 0` gây Lost Update / Oversell.",
				},
				{
					"id": "mgd_atom_2",
					"q": "Đoạn code nào giải quyết triệt để bài toán trừ kho Flash Sale trên 1 document SKU với hiệu năng cao nhất?",
					"options": [
						"`db.inv.findOneAndUpdate({ _id: sku, qty: { $gte: n } }, { $inc: { qty: -n } }, { returnDocument: 'after' })`",
						"Bọc `findOne()` và `updateOne()` vào Multi-Document Transaction với `w: 1`",
						"Dùng `updateOne({ _id: sku }, { $inc: { qty: -n } })` rồi kiểm tra nếu âm thì cộng trả lại",
						"Thêm `sleep(10ms)` giữa `findOne` và `updateOne`",
					],
					"answer": 0,
					"explain": "Thao tác trên 1 document đơn lẻ ở MongoDB luôn atomic. Đưa điều kiện `qty: { $gte: n }` vào filter của `findOneAndUpdate` sẽ khoá và trừ nguyên tử; nếu hết hàng trả về `null`.",
				},
				{
					"id": "mgd_atom_3",
					"q": "Khi nghiệp vụ phức tạp buộc phải đọc document về App Server để tính toán rồi mới ghi đè lại, cách triển khai Optimistic Concurrency Control (OCC) chuẩn là gì?",
					"code": "// doc đọc về có version: 5",
					"options": [
						"Gửi `updateOne({ _id, version: 5 }, { $set: {...}, $inc: { version: 1 } })`; nếu `matchedCount === 0` thì retry",
						"Dùng `updateOne({ _id }, { $set: {...}, $inc: { version: 1 } })` không cần lọc `version`",
						"Đặt `readConcern: 'local'` trước khi đọc",
						"Dùng `upsert: true` cho mọi lệnh update",
					],
					"answer": 0,
					"explain": "Lọc theo `version: 5` trong filter và tăng `$inc: { version: 1 }` cùng lúc: nếu có thread khác đã sửa trước (version thành 6), `matchedCount` sẽ là 0 giúp app phát hiện xung đột và retry.",
				},
				{
					"id": "mgd_atom_4",
					"q": "Để xử lý idempotency khi Kafka giao trùng event `evt_99`, lệnh nào đảm bảo chỉ insert đúng 1 lần mà không dính race condition?",
					"options": [
						"Unique Index trên `eventId` + `updateOne({ eventId: 'evt_99' }, { $setOnInsert: { at: now } }, { upsert: true })`",
						"`if (!(await findOne({ eventId: 'evt_99' }))) await insertOne(...)`",
						"Dùng `findOneAndReplace` không có Unique Index",
						"Kiểm tra trùng trong Redis TTL 5 giây trước khi gọi `insertOne`",
					],
					"answer": 0,
					"explain": "Check-then-insert ở app luôn có cửa sổ race condition. Unique Index + `$setOnInsert` với `upsert: true` thực thi kiểm tra và chèn nguyên tử ngay tại storage engine.",
				},
			],
		},
		{
			"id": "drill_tx_isolation",
			"title": "Multi-Doc Tx, WriteConflict & Isolation",
			"summary": "Snapshot Isolation, TransientTransactionError, withTransaction() retry và deterministic ordering.",
			"questions": [
				{
					"id": "mgd_tx_1",
					"q": "Trong MongoDB Multi-Document Transaction, khi Transaction A và Transaction B cùng cập nhật một document `wallets._id = 'W1'`, điều gì xảy ra?",
					"options": [
						"WiredTiger dùng Snapshot Isolation nên transaction đụng sau ném `WriteConflict` (`TransientTransactionError`) và abort",
						"Transaction B tự động chờ Transaction A commit xong rồi chạy tiếp giống `SELECT FOR UPDATE`",
						"Cả 2 cùng commit và ghi đè lên nhau (Last Write Wins)",
						"MongoDB tự động chuyển sang `w: 0`",
					],
					"answer": 0,
					"explain": "MongoDB không dùng pessimistic lock đợi lâu như SQL; dưới Snapshot Isolation, xung đột ghi trên cùng document sẽ abort 1 transaction với nhãn `TransientTransactionError`.",
				},
				{
					"id": "mgd_tx_2",
					"q": "Tại sao tài liệu MongoDB luôn khuyên dùng `session.withTransaction(async () => ...)` thay vì tự gọi `startTransaction()` / `commitTransaction()` thủ công?",
					"options": [
						"`withTransaction()` tự động retry khi gặp `TransientTransactionError` và `UnknownTransactionCommitResult`",
						"`withTransaction()` bỏ qua giới hạn 60 giây của transaction",
						"`withTransaction()` cho phép chạy transaction trên Standalone node không cần Replica Set",
						"`withTransaction()` tự động tắt Oplog để tăng tốc",
					],
					"answer": 0,
					"explain": "Driver helper `withTransaction()` tích hợp sẵn vòng lặp retry với backoff cho cả lỗi `TransientTransactionError` (WriteConflict) lẫn `UnknownTransactionCommitResult` (mạng chập chờn lúc commit).",
				},
				{
					"id": "mgd_tx_3",
					"q": "Khi một transaction cần trừ kho nhiều SKU cùng lúc (ví dụ `[skuB, skuA]`), làm sao giảm thiểu tỷ lệ `WriteConflict` / xung đột chéo giữa các request song song?",
					"options": [
						"Sắp xếp danh sách SKU theo thứ tự tăng dần (`[skuA, skuB]`) trước khi update trong transaction",
						"Dùng `ordered: false` bên trong `bulkWrite`",
						"Đổi `readConcern` sang `'available'`",
						"Tăng `transactionLifetimeLimitSeconds` lên 3600s",
					],
					"answer": 0,
					"explain": "Deterministic document ordering (sort IDs tăng dần) đảm bảo mọi transaction chạm cùng tập tài nguyên theo một chiều cố định, tránh xung đột vòng tròn và giảm hẳn retry.",
				},
				{
					"id": "mgd_tx_4",
					"q": "Độ trễ và chi phí lớn nhất khi lạm dụng Multi-Document Transaction quá 60 giây hoặc sửa hàng chục nghìn document trong 1 Tx là gì?",
					"options": [
						"Giữ WiredTiger cache snapshot cũ gây phình RAM/cache pressure và quá 60s sẽ bị server tự động abort",
						"Collection tự động chuyển thành Capped Collection",
						"TTL Index ngừng hoạt động vĩnh viễn",
						"ObjectId bị reset counter về 0",
					],
					"answer": 0,
					"explain": "Transaction mở lâu buộc WiredTiger phải giữ lại các bản ghi lịch sử (history store) phục vụ Snapshot Isolation, làm phình cache và dễ chạm trần `transactionLifetimeLimitSeconds` (60s).",
				},
			],
		},
		{
			"id": "drill_partial_ttl_schema",
			"title": "Partial, Sparse, TTL & Schema Validation",
			"summary": "Bẫy null của sparse: true, tiết kiệm RAM với Partial Index, TTL 60s jitter và $jsonSchema.",
			"questions": [
				{
					"id": "mgd_idx_1",
					"q": "Tạo `db.users.createIndex({ phone: 1 }, { unique: true, sparse: true })`. Khi insert 2 user đều có `{ phone: null }`, chuyện gì xảy ra?",
					"options": [
						"User thứ 2 bị lỗi `E11000 duplicate key error` vì `sparse: true` VẪN đánh index giá trị `null`",
						"Cả 2 đều insert thành công vì `sparse` bỏ qua `null`",
						"MongoDB tự động xoá field `phone` của user thứ 2",
						"Index tự động chuyển thành Partial Index",
					],
					"answer": 0,
					"explain": "Đây là bẫy kinh điển: `sparse: true` chỉ bỏ qua document KHÔNG CÓ field `phone`, còn nếu có `phone: null` thì vẫn đưa vào index và đụng Unique!",
				},
				{
					"id": "mgd_idx_2",
					"q": "Cách khắc phục chuẩn cho bài toán Unique trên field optional (cho phép thiếu field HOẶC `null`, chỉ duy nhất khi là string khác rỗng)?",
					"options": [
						"`createIndex({ phone: 1 }, { unique: true, partialFilterExpression: { phone: { $type: 'string' } } })`",
						"`createIndex({ phone: 1 }, { unique: true, background: true })`",
						"`createIndex({ phone: 'hashed' }, { unique: true })`",
						"`createIndex({ phone: 1 }, { sparse: true })`",
					],
					"answer": 0,
					"explain": "`partialFilterExpression: { phone: { $type: 'string' } }` chỉ index những document có `phone` thực sự là string, bỏ qua cả trường hợp thiếu field lẫn `null`.",
				},
				{
					"id": "mgd_idx_3",
					"q": "TTL Index `expireAfterSeconds: 60` trên `otp_codes` vừa tạo xong. Vì sao ở giây thứ 75 sau khi tạo, query `findOne()` vẫn đôi khi thấy OTP chưa bị xoá?",
					"options": [
						"TTL background thread chỉ chạy định kỳ mỗi 60 giây (có jitter 0–60s), nên luôn phải lọc thêm `expiresAt > new Date()` khi đọc",
						"TTL Index chỉ chạy trên Secondary node",
						"TTL Index chỉ hoạt động khi document có kích thước > 1MB",
						"TTL Index yêu cầu `expireAfterSeconds` tối thiểu là 3600",
					],
					"answer": 0,
					"explain": "TTL monitor thread thức dậy mỗi 60 giây một lần để quét và xoá. Nếu vừa lỡ nhịp hoặc disk đang bận, document hết hạn có thể tồn tại thêm 60s+.",
				},
				{
					"id": "mgd_idx_4",
					"q": "Collection `orders` không bật `$jsonSchema`. Một bug đẩy `'amount': '25000'` (string) thay vì `25000` (int). Khi chạy `$group: { _id: null, total: { $sum: '$amount' } }`, MongoDB xử lý thế nào?",
					"options": [
						"Âm thầm bỏ qua các giá trị string (coi như 0) khiến báo cáo doanh thu bị thiếu tiền mà không báo lỗi",
						"Tự động ép kiểu string `'25000'` sang số `25000`",
						"Ném lỗi `TypeError` ngay lập tức và dừng pipeline",
						"Xoá document bị sai kiểu dữ liệu",
					],
					"answer": 0,
					"explain": "`$sum` trong Aggregation âm thầm bỏ qua mọi giá trị không phải số (string, null, object). Bật `$jsonSchema` validator ở tầng DB giúp chặn dữ liệu bẩn ngay lúc ghi.",
				},
			],
		},
		{
			"id": "drill_agg_lookup",
			"title": "Aggregation Pipeline & $lookup",
			"summary": "Thứ tự stage tối ưu ($match/$sort đầu), bẫy $unwind mảng lớn, $lookup index và 100MB stage limit.",
			"questions": [
				{
					"id": "mgd_agg_1",
					"q": "Pipeline nào tận dụng được B-Tree Index và giảm tối đa lượng RAM tiêu thụ giữa các stage?",
					"options": [
						"`$match -> $sort -> $limit -> $lookup -> $project`",
						"`$lookup -> $unwind -> $match -> $sort -> $limit`",
						"`$unwind -> $group -> $match -> $sort`",
						"`$project -> $lookup -> $match -> $limit`",
					],
					"answer": 0,
					"explain": "Đặt `$match` + `$sort` + `$limit` lên đầu để dùng Index lọc và cắt tập kết quả xuống chỉ còn N document trước khi thực hiện `$lookup` (join) đắt đỏ.",
				},
				{
					"id": "mgd_agg_2",
					"q": "Khi dùng `{ $lookup: { from: 'reviews', localField: '_id', foreignField: 'productId', as: 'reviews' } }` trên collection `reviews` 20 triệu doc, điều gì bắt buộc phải có để tránh sập DB?",
					"options": [
						"Phải có Index trên `reviews.productId` (`foreignField`), nếu không mỗi doc cha sẽ kích hoạt 1 lần COLLSCAN trên `reviews`",
						"Phải tạo `$text` index trên `reviews._id`",
						"Phải đặt `allowDiskUse: false`",
						"Phải bật Sharding trên cả 2 collection",
					],
					"answer": 0,
					"explain": "`$lookup` thực chất chạy truy vấn sang collection đích cho từng document đầu vào; thiếu index ở `foreignField` biến phép join thành O(N * M) COLLSCAN.",
				},
				{
					"id": "mgd_agg_3",
					"q": "Một `$lookup` gom toàn bộ `reviews` của 1 sản phẩm hot (50.000 reviews) vào mảng `as: 'reviews'` bị crash. Nguyên nhân là gì?",
					"options": [
						"Document kết quả trung gian của `$lookup` vượt quá giới hạn cứng 16MB BSON",
						"`$lookup` chỉ trả về tối đa 100 phần tử",
						"MongoDB cấm `$lookup` với collection có nhiều hơn 1 triệu doc",
						"WiredTiger không hỗ trợ mảng trong Aggregation",
					],
					"answer": 0,
					"explain": "Mọi document đi qua các stage Aggregation (trước khi `$unwind`) vẫn bị giới hạn 16MB BSON. Hãy dùng `$lookup` dạng `pipeline` có `$sort` + `$limit` bên trong để chỉ lấy top N.",
				},
				{
					"id": "mgd_agg_4",
					"q": "Sự khác biệt giữa `allowDiskUse: true` và tối ưu Index ESR khi gặp lỗi `Sort exceeded memory limit of 104857600 bytes`?",
					"options": [
						"`allowDiskUse: true` đổ dữ liệu sort ra đĩa (chậm và tốn IOPS, chỉ hợp report nền); sửa ESR Index giúp loại bỏ bước sort khỏi RAM hoàn toàn",
						"`allowDiskUse: true` tăng RAM của WiredTiger lên gấp đôi",
						"Hai cách cho tốc độ p99 tương đương nhau trên API realtime",
						"Index ESR không hoạt động trong Aggregation Pipeline",
					],
					"answer": 0,
					"explain": "API realtime phục vụ user tuyệt đối không chữa cháy bằng `allowDiskUse: true` vì Disk IOPS sẽ bão hòa khi có traffic đồng thời; phải sửa ESR Index ở `$match` + `$sort` đầu pipeline.",
				},
			],
		},
		{
			"id": "drill_shard_cdc",
			"title": "Sharding, Hot Shard & Change Streams / Outbox",
			"summary": "Monotonic hotspot, Scatter-Gather, Jumbo Chunk, reshardCollection (5.0+), Change Streams + Outbox.",
			"questions": [
				{
					"id": "mgd_shd_1",
					"q": "Cluster 8 shards dùng Ranged Shard Key `{ createdAt: 1 }` cho collection `events`. Vì sao Shard-8 luôn 100% CPU còn Shard 1–7 gần như rảnh?",
					"options": [
						"`createdAt` tăng đơn điệu nên 100% bản ghi mới rơi vào chunk cuối cùng nằm trên Shard-8 (Monotonic Hotspot)",
						"Do `mongos` chỉ kết nối tới 1 shard duy nhất",
						"Do Replica Set của Shard-8 có `w: 'majority'`",
						"Do Balancer bị lỗi khi dùng kiểu Date",
					],
					"answer": 0,
					"explain": "Trong Ranged Sharding, giá trị tăng dần theo thời gian (`createdAt` hoặc `ObjectId`) luôn nằm ở range lớn nhất `[max, MaxKey)` trên 1 shard duy nhất -> dồn toàn bộ write vào 1 máy.",
				},
				{
					"id": "mgd_shd_2",
					"q": "Collection `orders` được shard theo `{ _id: 'hashed' }`. Khi API chạy `db.orders.find({ tenantId: 'T1', status: 'PAID' })`, `mongos` thực thi thế nào?",
					"options": [
						"Scatter-Gather: `mongos` phải gửi query tới TẤT CẢ các shard rồi gộp kết quả lại vì filter không chứa Shard Key `_id`",
						"`mongos` tự đoán được shard chứa `tenantId: 'T1'`",
						"Chỉ hỏi duy nhất Primary Shard",
						"MongoDB trả về lỗi không cho phép query thiếu Shard Key",
					],
					"answer": 0,
					"explain": "Query thiếu Shard Key (hoặc thiếu prefix của Compound Shard Key) buộc `mongos` phải thực hiện Scatter-Gather lên toàn cụm, làm tăng tail latency khi scale số shard.",
				},
				{
					"id": "mgd_shd_3",
					"q": "Trong Compound Shard Key `{ tenantId: 1, _id: 'hashed' }`, trường `tenantId` có vai trò gì?",
					"options": [
						"Giúp các query có `tenantId` định tuyến đúng shard (targeted query), trong khi `_id: 'hashed'` chia đều tải nếu 1 tenant quá lớn",
						"Ép mọi dữ liệu của 1 tenant chỉ được nằm trên đúng 1 chunk không bao giờ tách",
						"Thay thế hoàn toàn nhu cầu đánh index trên `tenantId`",
						"Tắt tính năng Balancer của MongoDB",
					],
					"answer": 0,
					"explain": "Compound Shard Key `{ tenantId: 1, _id: 'hashed' }` kết hợp được Targeted Query (khi lọc theo `tenantId`) và phân tán write đều nhờ phần đuôi hashed.",
				},
				{
					"id": "mgd_shd_4",
					"q": "Khi dùng Change Streams (`collection.watch()`) để đồng bộ đơn hàng sang Kafka, làm sao không bị mất sự kiện nếu service Consumer bị restart 2 phút?",
					"options": [
						"Lưu lại `_id` (`resumeToken`) của mỗi event đã xử lý xong và truyền `resumeAfter: lastToken` khi gọi `watch()` lại",
						"Dùng `skip()` dựa trên số lượng message đã đọc",
						"Bật `w: 0` trên Producer",
						"Change Streams tự động nhớ vị trí đọc của từng client trên MongoDB Server",
					],
					"answer": 0,
					"explain": "MongoDB Server không lưu offset của client Change Streams. Client phải tự lưu `resumeToken` (và đảm bảo Oplog retention window đủ dài hơn thời gian downtime) để `resumeAfter` khi khởi động lại.",
				},
				{
					"id": "mgd_shd_5",
					"q": "Vì sao trong hệ thống tài chính cực kỳ chặt chẽ, đôi khi người ta vẫn kết hợp Outbox Pattern (ghi `outbox_events` trong cùng Multi-Doc Tx) thay vì chỉ `watch()` thẳng collection `orders`?",
					"options": [
						"Outbox lưu payload sự kiện miền (domain event) sạch, bất biến và gắn nguyên tử với transaction nghiệp vụ, tránh phụ thuộc cấu trúc document nội bộ của `orders`",
						"Vì Change Streams không hoạt động trên Replica Set",
						"Vì Change Streams chỉ hỗ trợ lệnh `insert`, không hỗ trợ `update`",
						"Vì Outbox không cần Oplog khi dùng với Change Streams",
					],
					"answer": 0,
					"explain": "Ghi `outbox_events` trong cùng Transaction với `orders` rồi dùng Change Streams (hoặc CDC) đọc từ `outbox_events` giúp tách biệt domain event contract khỏi schema nội bộ và đảm bảo atomicity.",
				},
			],
		},
	],
	"quizzes": [
		{"id": "mgq1", "q": "Thứ tự các trường tối ưu trong Compound Index của MongoDB tuân theo quy tắc nào?", "options": ["ESR: Equality → Sort → Range", "SER: Sort → Equality → Range", "RSE: Range → Sort → Equality", "Ngẫu nhiên tuỳ kích thước bảng"], "answer": 0, "explain": "Equality thu hẹp tập lọc đầu tiên, Sort tận dụng thứ tự cây để không sort RAM, Range đặt cuối."},
		{"id": "mgq2", "q": "Kích thước tối đa của một BSON document trong MongoDB là bao nhiêu?", "options": ["16 MB", "1 MB", "64 KB", "Không giới hạn"], "answer": 0, "explain": "Giới hạn 16MB đảm bảo 1 document không chiếm quá nhiều RAM và băng thông mạng; file lớn hơn dùng GridFS hoặc tách collection."},
		{"id": "mgq3", "q": "Cài đặt nào bảo đảm dữ liệu đã ghi KHÔNG bị rollback nếu Primary sập ngay sau khi trả OK?", "options": ["writeConcern: { w: 'majority' }", "writeConcern: { w: 1 }", "readPreference: 'secondary'", "allowDiskUse: true"], "answer": 0, "explain": "w:'majority' chỉ trả thành công sau khi đa số node trong Replica Set đã xác nhận ghi nhận."},
		{"id": "mgq4", "q": "Vì sao không nên chọn trường có giá trị lặp lại cao như `status` (chỉ có 3 giá trị) làm Shard Key?", "options": ["Cardinality thấp khiến chunk không tách được (Jumbo Chunk) và mất cân bằng shard", "MongoDB không cho tạo index trên chuỗi", "Làm tắt Oplog", "Gây lỗi BSON 16MB"], "answer": 0, "explain": "Shard Key cần cardinality cao và phân bố đều để balancer tách và chia đều chunk."},
		{"id": "mgq5", "q": "Trong Aggregation Pipeline, stage nào nên đặt lên đầu tiên để tận dụng Index?", "options": ["$match (và $sort ngay sau nếu cần)", "$unwind", "$group", "$lookup"], "answer": 0, "explain": "Chỉ $match và $sort ở đầu pipeline mới sử dụng được B-Tree Index của collection."},
		{"id": "mgq6", "q": "Để theo dõi thay đổi dữ liệu real-time trong MongoDB (tương tự CDC) mà không phải polling, dùng tính năng nào?", "options": ["Change Streams (watch() kèm resumeToken)", "TTL Index", "GridFS", "capped collection polling bằng skip()"], "answer": 0, "explain": "Change Streams đọc trực tiếp Oplog trên Replica Set và hỗ trợ resumeToken khi app khởi động lại."},
		{"id": "mgq7", "q": "Khi ghi batch 5.000 document mà muốn nếu 1 document lỗi trùng key thì 4.999 document còn lại vẫn được ghi tiếp, dùng gì?", "options": ["bulkWrite(ops, { ordered: false })", "insertMany(ops, { ordered: true })", "Multi-document transaction", "w: 0"], "answer": 0, "explain": "ordered: false cho phép MongoDB thực thi song song và không dừng toàn batch khi gặp lỗi cục bộ."},
		{"id": "mgq8", "q": "Trong `explain('executionStats')`, dấu hiệu nào cho thấy Index đang hoạt động tối ưu nhất?", "options": ["Stage là IXSCAN và tỷ lệ totalDocsExamined / nReturned gần 1:1 (hoặc 0)", "Stage là COLLSCAN", "totalDocsExamined gấp 1000 lần nReturned", "Có stage SORT ở cuối"], "answer": 0, "explain": "1:1 nghĩa là mỗi document đọc từ đĩa đều là kết quả trả về; = 0 nghĩa là Covered Query hoàn toàn từ Index."},
	],
	"interviews": [
		{
			"q": "Khi nào bạn chọn Embedding và khi nào chọn Referencing trong MongoDB? Nêu ví dụ thực tế.",
			"rubric": [
				("Embed cho quan hệ 1-1 / 1-ít đọc cùng lúc", ["embed", "nhúng", "1-1", "cùng lúc", "ít"]),
				("Reference khi mảng tăng vô hạn / vượt 16MB", ["reference", "tham chiếu", "16mb", "unbounded", "vô hạn", "nhiều"]),
				("Ví dụ Pattern (Subset / Bucket / Extended Ref)", ["subset", "bucket", "order", "review", "iot", "snapshot"]),
			],
			"model_answer": "Chọn Embed khi dữ liệu con ít, luôn đọc/cập nhật cùng document cha (như Order và OrderItems snapshot). Chọn Reference khi quan hệ 1-rất-nhiều, mảng có nguy cơ tăng vô hạn chạm trần 16MB, hoặc dữ liệu con được cập nhật độc lập (như Product và hàng nghìn Reviews — kết hợp Subset Pattern).",
		},
		{
			"q": "Giải thích quy tắc ESR khi đánh Compound Index trong MongoDB.",
			"rubric": [
				("Đúng thứ tự Equality -> Sort -> Range", ["equality", "sort", "range", "esr"]),
				("Lý do tránh sort in-memory (100MB)", ["memory", "ram", "100mb", "sort", "index"]),
			],
			"model_answer": "ESR viết tắt của Equality, Sort, Range. Ta đặt field so sánh bằng (=) đầu tiên để thu hẹp tập dữ liệu, tiếp theo là field Sort để B-Tree trả về đúng thứ tự luôn (tránh lỗi Sort exceeded memory limit 100MB trên RAM), và cuối cùng mới tới các điều kiện khoảng ($gt, $lt).",
		},
		{
			"q": "Làm sao tiến hoá Schema (Schema Migration) cho collection 50 triệu document trên MongoDB mà không downtime?",
			"rubric": [
				("Gắn schemaVersion trên document", ["schemaversion", "version", "phiên bản"]),
				("Lazy migration khi đọc + Dual-read/write", ["lazy", "dual", "đọc", "tương thích"]),
				("Backfill theo batch + reshard/index background", ["batch", "backfill", "background", "0-downtime"]),
			],
			"model_answer": "Thêm trường `schemaVersion` vào document. Code mới đọc hiểu được cả v1 lẫn v2 (Lazy Migration: đọc v1 thì convert sang v2 và cập nhật dần), kết hợp job backfill chạy nền theo batch nhỏ với throttle để không làm tràn WiredTiger cache và ảnh hưởng p99 production.",
		},
	],
	"facts": [
		{"kind": "FACT", "title": "_id mặc định chứa luôn thời gian tạo", "body": "4 byte đầu của ObjectId chính là Unix timestamp (tính bằng giây). Bạn có thể lấy thời gian tạo bằng objectId.getTimestamp() mà không cần trường createdAt.", "tip": "Cẩn thận: không nên lộ ObjectId nội bộ nếu bạn muốn giấu tốc độ tăng trưởng user/đơn hàng."},
		{"kind": "TIP", "title": "Cẩn thận với regex không neo đầu (^)", "body": "/abc/ chạy full collection scan dù có B-Tree index; chỉ regex neo đầu phân biệt hoa thường (/^abc/) mới dùng được Index.", "tip": "Nếu cần tìm kiếm toàn văn linh hoạt, dùng Atlas Search hoặc Text Index thay vì regex giữa chuỗi."},
		{"kind": "FACT", "title": "skip(100000) cũng chậm như OFFSET SQL", "body": "db.orders.find().skip(100000).limit(20) vẫn phải duyệt qua 100.000 index keys rồi vứt bỏ.", "tip": "Phân trang sâu hãy dùng Range-based pagination: find({ _id: { $lt: lastId } }).sort({ _id: -1 }).limit(20)."},
		{"kind": "TIP", "title": "Covered Query với Projection", "body": "Nếu mọi field trong filter VÀ projection đều nằm trong Index (kể cả ẩn _id: 0), MongoDB trả kết quả ngay từ Index mà không đọc document gốc!", "tip": "Luôn thêm { _id: 0 } nếu không cần _id để đạt Covered Query (totalDocsExamined = 0)."},
		{"kind": "FACT", "title": "WiredTiger cache mặc định lấy 50% RAM trống", "body": "WiredTiger giữ working set (index + hot documents) trong RAM (mặc định ~50% of (RAM - 1GB)). Khi working set vượt RAM, disk I/O tăng vọt làm latency dựng đứng.", "tip": "Theo dõi page faults và giữ kích thước tất cả Index nằm gọn trong WiredTiger cache."},
		{"kind": "TIP", "title": "Partial Index tiết kiệm tới 80% RAM", "body": "Nếu 95% đơn hàng là COMPLETED và app chỉ hay quét đơn PENDING, đánh Partial Index với partialFilterExpression: { status: 'PENDING' }.", "tip": "Partial Index vừa nhỏ hơn nhiều, vừa giảm chi phí cập nhật index khi ghi."},
		{"kind": "FACT", "title": "reshardCollection từ MongoDB 5.0+", "body": "Trước đây chọn sai Shard Key là 'án tử' phải dump/restore toàn cụm. Từ MongoDB 5.0+, lệnh `db.adminCommand({ reshardCollection: ..., key: ... })` cho phép đổi Shard Key trực tuyến không downtime!", "tip": "Nắm câu này khi phỏng vấn về Sharding để ghi điểm kiến thức cập nhật."},
		{"kind": "TIP", "title": "allowDiskUse(true) cho Aggregation nặng", "body": "Mỗi stage trong Aggregation Pipeline cũng bị giới hạn 100MB RAM. Nếu chạy báo cáo lớn thỉnh thoảng vượt 100MB, thêm `{ allowDiskUse: true }` (nhưng đừng dùng thay cho việc sửa Index ESR!).", "tip": "Phân biệt rõ: report chạy nền dùng allowDiskUse(true); API realtime bắt buộc sửa ESR Index."},
	],
	"whynots": [
		{
			"tag": "Schema",
			"q": "Tại sao không Embed toàn bộ dữ liệu liên quan vào 1 Document khổng lồ cho khỏi Join?",
			"physics": "BSON giới hạn cứng 16MB; mảng tăng liên tục buộc WiredTiger phải cấp phát lại vùng nhớ mới (fragmentation), kéo cả document nặng nề vào RAM cache mỗi lần đọc dù chỉ cần 2 field, và gây tranh chấp write lock trên cùng 1 document.",
			"senior": "Embed cho quan hệ 1-1 / 1-ít có giới hạn; dùng Referencing + Subset Pattern hoặc Bucket Pattern cho dữ liệu tăng mãi.",
			"exception": "Dữ liệu cố định đọc chung 100% lúc nào cũng lấy nguyên cục (vd: Order + 5 OrderItems) nên Embed.",
		},
		{
			"tag": "ACID",
			"q": "Tại sao MongoDB đã có Multi-Document Transaction mà không bật cho mọi API?",
			"physics": "Transaction phải giữ snapshot & lock nhiều document lâu hơn trong WiredTiger cache -> dễ gây cache pressure và ném `TransientTransactionError` khi 2 luồng đụng cùng document, làm giảm mạnh throughput.",
			"senior": "Ưu tiên thiết kế Schema gom dữ liệu cần atomic vào CHUNG 1 document (1-doc write luôn atomic sẵn); chỉ dùng Transaction khi thật sự cần sửa nhiều document khác collection.",
			"exception": "Nghiệp vụ tài chính chuyển số dư giữa 2 tài khoản bắt buộc dùng Multi-Doc Transaction + retry loop.",
		},
		{
			"tag": "Sharding",
			"q": "Tại sao không dùng `_id` (ObjectId) hoặc `createdAt` làm Ranged Shard Key cho đơn giản?",
			"physics": "ObjectId và timestamp tăng đơn điệu theo thời gian -> mọi bản ghi mới đều rơi vào chunk lớn nhất nằm ở đúng 1 shard cuối (Monotonic Hotspot), khiến 7 shard còn lại ngồi chơi còn 1 shard sập!",
			"senior": "Dùng Hashed Shard Key hoặc Compound Shard Key bắt đầu bằng field phân tán đều và hay lọc (`{ tenantId: 1, _id: 'hashed' }`).",
			"exception": "Nếu query thường xuyên cần quét theo dải thời gian trên tập dữ liệu nhỏ hơn RAM, cân nhắc Zone Sharding theo ngày/tháng.",
		},
		{
			"tag": "Replica",
			"q": "Tại sao không giữ `writeConcern: { w: 1 }` mãi cho tốc độ ghi nhanh nhất?",
			"physics": "Với `w: 1`, Primary ghi xong báo OK cho app trước khi Secondary kịp kéo Oplog. Nếu Primary sập nguồn lúc đó, Secondary lên làm Primary mới -> khi Primary cũ sống lại, dữ liệu kia bị Rollback biến mất!",
			"senior": "Dùng `w: 'majority'` + `readConcern: 'majority'` cho mọi dữ liệu quan trọng (đơn hàng, thanh toán) để đảm bảo không bao giờ rollback.",
			"exception": "Log truy cập, metrics, clickstream chấp nhận mất vài giây cuối có thể dùng `w: 1` để tối ưu tốc độ.",
		},
		{
			"tag": "Outbox/CDC",
			"q": "Tại sao không dùng `Change Streams` thay thẳng cho bảng Outbox, hoặc khi nào vẫn cần Outbox?",
			"physics": "Change Streams đọc thẳng từ Oplog (capped collection). Nếu Consumer chết lâu hơn thời gian lưu Oplog (oplog retention window) thì `resumeToken` bị hết hạn -> mất event!",
			"senior": "Giữ Outbox collection (hoặc đặt Oplog đủ lớn + cảnh báo lag) và luôn lưu `resumeToken` bền vững để nối lại Change Streams không mất sự kiện.",
			"exception": "Hệ thống có Oplog lưu được vài ngày và chỉ dùng Change Streams đẩy cache/search có thể không cần collection Outbox riêng.",
		},
		{
			"tag": "Inbox/MQ",
			"q": "Tại sao Consumer nhận message từ RabbitMQ/Kafka không check `findOne()` trước rồi mới `insertOne()`?",
			"physics": "`findOne()` -> thấy chưa có -> `insertOne()` có cửa sổ Race Condition ở giữa khi 2 worker chạy song song -> cả 2 cùng chèn hoặc cùng trừ tiền 2 lần!",
			"senior": "Tạo Unique Index trên `eventId` (Inbox collection) và dùng `updateOne({ eventId }, { $setOnInsert: ... }, { upsert: true })` để khoá trùng nguyên tử ở tầng WiredTiger.",
			"exception": "Không có ngoại lệ cho giao dịch tài chính; luôn ép Unique Index ở DB.",
		},
		{
			"tag": "MSA/Saga",
			"q": "Tại sao giữa Service Postgres và Service MongoDB không dùng Distributed Transaction (2PC)?",
			"physics": (
				"1) Two-Phase Commit (2PC) buộc Coordinator khoá tài nguyên trên CẢ 2 DB qua mạng trong lúc chờ các node vote/commit.\n"
				"2) Chỉ cần 1 node chậm hoặc rớt mạng giữa pha Prepare và Commit -> toàn bộ DB bị treo lock dây chuyền (blocking protocol) và throughput tụt thê thảm.\n"
				"3) Không tương thích giữa 2 engine hoàn toàn khác nhau (Postgres + Mongo)."
			),
			"senior": "Dùng Saga Pattern qua Message Queue (Kafka/RabbitMQ): mỗi bước chạy local transaction + Outbox; nếu bước sau lỗi thì phát event chạy Compensating Transaction hoàn tác.",
			"exception": "Chỉ dùng Transaction cục bộ bên trong ranh giới của 1 service duy nhất.",
		},
		{
			"tag": "ESR Index",
			"q": "Tại sao không đặt điều kiện Range ($gt, $lt) trước Sort trong Compound Index MongoDB?",
			"physics": (
				"1) B-Tree sắp xếp tuần tự theo cột trái trước rồi mới tới cột phải. Nếu đặt `(status, amount, createdAt)` cho query `status='PAID' AND amount > 100 SORT createdAt`:\n"
				"2) Tất cả bản ghi có `amount=101`, `amount=102`,... nằm rải rác các `createdAt` khác nhau -> kết quả đọc ra KHÔNG có thứ tự `createdAt`.\n"
				"3) Mongo buộc phải đọc toàn bộ tập Range vào RAM để tự Sort -> đụng trần cứng **100MB in-memory sort** là crash query!"
			),
			"senior": "Luôn đánh Compound Index theo đúng thứ tự **ESR**: Equality (`status`) -> Sort (`createdAt`) -> Range (`amount`).",
			"exception": "Khi dữ liệu kết quả cực nhỏ (< vài trăm doc) hoặc chạy báo cáo nền có bật `allowDiskUse(true)`.",
		},
		{
			"tag": "Search",
			"q": "Tại sao dùng `find({ name: /coffee/i })` lại làm CPU MongoDB vọt lên 100% dù đã đánh Index?",
			"physics": (
				"1) B-Tree sắp xếp chuỗi theo thứ tự từ trái sang phải (prefix). Một regex không neo đầu (`/.../`) hoặc có cờ `/i` (case-insensitive) không thể tìm bằng prefix của cây B-Tree bình thường.\n"
				"2) MongoDB buộc phải chuyển sang `COLLSCAN` hoặc quét toàn bộ Index key từ đầu tới cuối (100% keys examined)!"
			),
			"senior": "Chỉ dùng regex neo đầu phân biệt hoa thường (`/^coffee/`) cho B-Tree; nếu cần tìm kiếm tự do hãy dùng Text Index, Atlas Search hoặc đồng bộ sang Elasticsearch.",
			"exception": "Collection siêu nhỏ (< vài nghìn document) nằm gọn trong WiredTiger cache.",
		},
		{
			"tag": "Pagination",
			"q": "Tại sao không dùng `.skip(100000).limit(20)` cho phân trang sâu trên MongoDB?",
			"physics": (
				"1) MongoDB không giữ con trỏ đếm vị trí sẵn trên B-Tree. Để chạy `skip(100000)`, nó vẫn phải duyệt qua 100.000 index entries, đếm từng cái rồi vứt đi!\n"
				"2) Càng sang trang sâu, `totalKeysExamined` và thời gian CPU càng tăng tuyến tính O(N)."
			),
			"senior": "Dùng Range-based (Cursor) pagination: `find({ _id: { $lt: lastId } }).sort({ _id: -1 }).limit(20)` để nhảy thẳng O(log N).",
			"exception": "UI phân trang cố định số trang trên tập dữ liệu nhỏ (<5.000 docs).",
		},
		{
			"tag": "Pipeline",
			"q": "Tại sao trong Aggregation Pipeline không đặt `$match` sau `$group` hoặc `$unwind`?",
			"physics": (
				"1) Chỉ các stage `$match` và `$sort` nằm ở ĐẦU pipeline mới sử dụng được B-Tree Index của collection.\n"
				"2) Nếu đặt `$unwind` (bung mảng 100 phần tử) hoặc `$group` lên trước, MongoDB phải đọc toàn bộ collection từ đĩa, bung nhân bản dữ liệu trên RAM rồi mới lọc bỏ -> dễ tràn giới hạn 100MB/stage và ngốn CPU."
			),
			"senior": "Luôn đẩy `$match` + `$sort` lên đầu tiên, dùng `$project` sớm để cắt field thừa trước khi `$group` / `$lookup`.",
			"exception": "Lọc trên chính trường tổng hợp mới sinh ra bởi `$group` (như `total > 1000`) thì `$match` đó bắt buộc đứng sau `$group`, nhưng vẫn phải có `$match` lọc thô ở đầu.",
		},
		{
			"tag": "Atomic",
			"q": "Tại sao không `findOne()` về app rồi trừ tồn kho và gọi `replaceOne()`?",
			"physics": (
				"1) Race Condition (Lost Update): Request A và Request B cùng đọc `qty = 5`, cùng trừ 1 thành `4`, cùng ghi đè `qty = 4` -> bán 2 món nhưng kho chỉ giảm 1!\n"
				"2) Network overhead: tốn 2 round-trip mạng và gửi lại nguyên cả document lớn thay vì chỉ sửa 1 field."
			),
			"senior": "Dùng Atomic Operator ngay trên DB: `findOneAndUpdate({ _id: sku, qty: { $gte: 1 } }, { $inc: { qty: -1 } })` (1-doc write luôn atomic ở MongoDB).",
			"exception": "Không có ngoại lệ cho trừ kho/số dư; luôn dùng atomic operator hoặc Optimistic Lock (`version`).",
		},
		{
			"tag": "Batch",
			"q": "Tại sao import 10.000 document không dùng `insertMany(docs)` mặc định (ordered: true)?",
			"physics": (
				"1) `ordered: true` (mặc định) buộc MongoDB chèn TUẦN TỰ từng document một: document thứ 50 lỗi trùng `_id` -> dừng luôn 9.950 document còn lại và không tận dụng được ghi song song.\n"
				"2) Với `bulkWrite(ops, { ordered: false })`, các lệnh ghi độc lập được thực thi song song và bỏ qua lỗi cục bộ."
			),
			"senior": "Dùng `bulkWrite(ops, { ordered: false })` theo batch ~500–1.000 ops để vừa tối ưu throughput vừa không nghẽn buffer mạng 16MB.",
			"exception": "Khi thứ tự chèn bắt buộc phải dừng ngay nếu bước trước lỗi.",
		},
		{
			"tag": "Projection",
			"q": "Tại sao không đọc nguyên cả document khi API chỉ cần 2 trường `name` và `price`?",
			"physics": (
				"1) Nếu thiếu Projection, WiredTiger phải đọc cả document gốc từ đĩa/cache (kể cả mảng/text nặng), giải nén Snappy/zstd, serialize BSON gửi qua mạng.\n"
				"2) Nếu 2 trường cần lấy ĐÃ nằm trong Index và bạn thêm Projection `{ name: 1, price: 1, _id: 0 }`, MongoDB đạt **Covered Query** (`totalDocsExamined = 0` — trả thẳng từ RAM Index không chạm document gốc!)."
			),
			"senior": "Luôn dùng Projection chỉ lấy field cần thiết; thêm `_id: 0` nếu không cần `_id` để tối đa cơ hội Covered Query.",
			"exception": "Khi thực sự cần nguyên document để chỉnh sửa rồi lưu lại.",
		},
		{
			"tag": "16MB / Unbounded",
			"q": "Tại sao không `$push` toàn bộ bình luận, lịch sử đơn hàng hay log vào 1 mảng bên trong document cha?",
			"physics": (
				"1) MongoDB giới hạn cứng **16MB / document**. Mảng tăng không giới hạn (Unbounded Array) sớm muộn sẽ chạm trần 16MB và làm chết hẳn tính năng ghi.\n"
				"2) Mỗi lần `$push` làm document phình to, WiredTiger phải ghi lại bản mới + cập nhật lại toàn bộ **Multikey Index** trên mảng đó + đẩy bản ghi khổng lồ qua Oplog!"
			),
			"senior": "Giới hạn mảng con nhỏ (< vài trăm phần tử); dữ liệu tăng vô hạn phải tách collection riêng (Child Referencing), hoặc dùng **Bucket Pattern** / **Outlier Pattern**.",
			"exception": "Mảng cố định cực nhỏ (vd: 3–5 địa chỉ giao hàng hoặc tags ngắn của 1 sản phẩm).",
		},
		{
			"tag": "Over-Indexing",
			"q": "Tại sao không tạo thật nhiều Index (10–15 index mỗi collection) để query nào cũng nhanh?",
			"physics": (
				"1) Mỗi lệnh `INSERT / UPDATE / DELETE` phải cập nhật **TẤT CẢ** cây B-Tree Index trên collection đó -> ghi chậm gấp 5–10 lần.\n"
				"2) WiredTiger dùng chung **RAM Cache** (mặc định ~50% RAM) cho cả dữ liệu lẫn Index. Quá nhiều Index đẩy hot data ra khỏi RAM -> toàn bộ hệ thống đọc đĩa chậm dây chuyền!"
			),
			"senior": "Áp dụng quy tắc **ESR** để gộp nhiều query vào ít Compound Index nhất; định kỳ dùng `$indexStats` xóa các Index có `accesses.ops = 0`.",
			"exception": "Collection chỉ đọc/ít ghi (như danh mục sản phẩm cập nhật 1 lần/ngày) có thể giữ nhiều index hơn.",
		},
		{
			"tag": "Low Cardinality",
			"q": "Tại sao tạo Index cho trường boolean như `{ isDeleted: 1 }` hoặc `{ isActive: 1 }` (50/50) lại phản tác dụng?",
			"physics": (
				"1) Nếu 95% document là `isDeleted: false`, quét Index cho `false` vẫn phải nhảy qua 95% mục Index rồi nhảy ngẫu nhiên xuống đĩa lấy 95% document -> **chậm hơn `COLLSCAN` tuần tự**!\n"
				"2) Mỗi lần thêm/xóa phải cập nhật 1 cây Index không giúp lọc hẹp dữ liệu."
			),
			"senior": "Dùng **Partial Index** chỉ đánh index cho phần thiểu số hiếm gặp: `{ isDeleted: 1 }` với `partialFilterExpression: { isDeleted: true }` (hoặc `status: 'PENDING'`).",
			"exception": "Trường nằm ở đầu Compound Index? Cũng không nên — theo ESR nên đặt equality có độ chọn lọc cao hơn trước nếu không dùng Partial Index.",
		},
		{
			"tag": "Multikey Array",
			"q": "Tại sao MongoDB cấm tạo Compound Index chứa 2 trường đều là Array (`cannot index parallel arrays`)?",
			"physics": (
				"1) Nếu document có `tags` (20 phần tử) và `colors` (10 phần tử), đánh Compound Index cả 2 mảng sẽ tạo ra **tích Đề-các `20 × 10 = 200` index entries** cho chỉ 1 document!\n"
				"2) Chỉ vài nghìn document như vậy sẽ làm Index nổ tung hàng triệu entries, tràn RAM WiredTiger ngay lập tức."
			),
			"senior": "Chỉ đưa tối đa **1 trường Array** vào mỗi Compound Index; nếu cần lọc cả 2 mảng hãy tách thành 2 index riêng hoặc dùng Atlas Search / Inverted Index.",
			"exception": "Không có ngoại lệ — MongoDB chặn cứng lỗi này ở tầng engine.",
		},
		{
			"tag": "Shard Key",
			"q": "Tại sao chọn `_id` (ObjectId tăng dần) hoặc `hashed _id` làm Shard Key đều có thể gây chết cụm Sharded Cluster?",
			"physics": (
				"1) **`ObjectId` tăng dần**: Mọi document mới đều lớn hơn document cũ -> **100% lệnh ghi dồn hết vào Chunk cuối cùng trên đúng 1 Shard (Hot Shard)**, các shard khác ngồi chơi!\n"
				"2) **`hashed _id`**: Rải đều ghi, NHƯNG khi query theo khoảng thời gian/trạng thái (`createdAt >= ...`), `mongos` không biết nằm ở shard nào -> **Scatter-Gather** bắn query tới TẤT CẢ các shard!"
			),
			"senior": "Chọn Compound Shard Key có **Cardinality cao + Write Distribution đều + Khớp Query phổ biến** (vd: `{ tenantId: 1, createdAt: 1 }` hoặc `{ region: 1, userId: 1 }`).",
			"exception": "Workload thuần `findOne({ _id })` theo key đơn thì `{ _id: 'hashed' }` vẫn rất tốt.",
		},
		{
			"tag": "Low-Card Shard",
			"q": "Tại sao không dùng `{ status: 1 }` hoặc `{ country: 1 }` làm Shard Key?",
			"physics": (
				"1) Chỉ có 3–5 giá trị `status` -> không thể chia nhỏ (split) các document cùng `status = 'PAID'` ra nhiều Chunk khác nhau!\n"
				"2) Sinh ra **Jumbo Chunk** khổng lồ không di chuyển/cân bằng được giữa các shard, làm 1 shard đầy 100% đĩa trong khi shard khác trống."
			),
			"senior": "Luôn kết hợp thêm trường có độ phân mảnh cao phía sau (vd: `{ country: 1, userId: 1 }`) để chunk luôn chia nhỏ được.",
			"exception": "Không ngoại lệ cho shard key production.",
		},
		{
			"tag": "$lookup Trap",
			"q": "Tại sao lạm dụng `$lookup` join 3–4 collection hàng triệu document trên MongoDB lại chậm hơn SQL JOIN?",
			"physics": (
				"1) MongoDB không tối ưu cho multi-table relational join: `$lookup` chạy kiểu **Nested Loop** tra cứu từng document sang collection đích (đặc biệt tốn I/O nếu trường `foreignField` bên kia thiếu Index!).\n"
				"2) Trên Sharded Cluster, `$lookup` xuyên shard tốn network round-trip liên tục giữa các shard."
			),
			"senior": "Nhúng dữ liệu đọc thường xuyên (Extended Reference Pattern: lưu sẵn `customerName`, `productTitle` trong `order`), chỉ dùng `$lookup` cho báo cáo ít chạy hoặc collection nhỏ đã có Index.",
			"exception": "Pipeline analytics chạy nền (offline/batch) trên Secondary node.",
		},
		{
			"tag": "Pipeline Order",
			"q": "Tại sao đặt `$unwind` hoặc `$project` nặng trước `$match` trong Aggregation Pipeline lại gây sập RAM?",
			"physics": (
				"1) Nếu có 100.000 đơn hàng, mỗi đơn 50 sản phẩm: `$unwind('$items')` trước `$match` sẽ nhân bùng lên **5.000.000 document trung gian** trong RAM rồi mới lọc bỏ 99%!\n"
				"2) Đặt `$project` đổi tên field trước `$match` còn làm MongoDB **mất khả năng dùng Index** ở đầu pipeline."
			),
			"senior": "Luôn đặt **`$match` (và `$sort` đầu) lên ngay Stage #1** để tận dụng Index, thu hẹp số document rồi mới `$unwind` -> `$match` lần 2 -> `$group`.",
			"exception": "Khi điều kiện lọc bắt buộc phải tính từ trường sinh ra sau `$unwind` (nhưng vẫn nên lọc thô ở Stage #1 trước bằng `$elemMatch`).",
		},
		{
			"tag": "Regex Case",
			"q": "Tại sao `find({ name: /^coffee/i })` (có cờ `/i` không phân biệt hoa thường) vẫn thường quét chậm dù `name` có Index?",
			"physics": (
				"1) B-Tree mặc định phân biệt hoa thường (`'Coffee' != 'coffee'`). Khi thêm cờ `/i`, MongoDB không thể dừng ở nhánh `'c'` mà phải **quét toàn bộ cây Index** để so khớp cả `'C'` lẫn `'c'`!\n"
				"2) Tương tự, bỏ dấu `^` (`/coffee/i`) buộc `COLLSCAN` hoặc quét 100% Index."
			),
			"senior": "Lưu thêm field chuẩn hóa `nameLower` (viết thường) + query `{ nameLower: /^coffee/ }`, hoặc tạo Index có **Collation `strength: 2`**, hoặc dùng Atlas Search / Elasticsearch cho full-text.",
			"exception": "Bảng siêu nhỏ vài nghìn document.",
		},
		{
			"tag": "Multi-Doc Tx",
			"q": "Tại sao có Multi-Document Transaction (ACID) rồi mà MongoDB vẫn khuyên tránh lạm dụng?",
			"physics": (
				"1) Transaction giữ **WiredTiger Snapshot & Locks** suốt thời gian chạy -> tăng **Cache Pressure** (WiredTiger phải giữ các bản cũ trong RAM, dễ gây nghẽn toàn server nếu transaction mở lâu).\n"
				"2) Dễ gặp **`TransientTransactionError` / WriteConflict** khi nhiều client sửa cùng document -> app bắt buộc phải viết vòng lặp retry!"
			),
			"senior": "Thiết kế schema gom dữ liệu cần ACID vào **1 document** (single-document write luôn atomic mà không cần transaction); chỉ dùng Multi-Doc Tx cho luồng tiền/kho hiếm khi bắt buộc sửa 2 collection.",
			"exception": "Chuyển khoản giữa 2 tài khoản riêng biệt hoặc tạo đơn + trừ ví bắt buộc atomic chéo collection.",
		},
		{
			"tag": "WriteConcern",
			"q": "Tại sao ghi dữ liệu tài chính/đơn hàng không nên để `w: 1` (chỉ xác nhận Primary) mà phải dùng `w: 'majority'`?",
			"physics": (
				"1) Với `w: 1`, Primary ghi xong vào RAM/Oplog là báo thành công ngay cho app. Nếu 50ms sau Primary chết đột ngột trước khi kịp nhân bản sang Secondary -> Secondary lên làm Primary mới sẽ **KHÔNG có bản ghi đó**!\n"
				"2) Khi Primary cũ sống lại gia nhập Replica Set, nó phải **Rollback** (vứt bỏ) dữ liệu đã báo thành công cho khách hàng!"
			),
			"senior": "Luôn dùng `w: 'majority'` (mặc định từ MongoDB 5.0+) cho mọi dữ liệu quan trọng để đảm bảo không mất dữ liệu khi failover.",
			"exception": "Log/telemetry/metrics tần suất cao chấp nhận mất vài trăm ms cuối khi crash có thể dùng `w: 1` để giảm latency.",
		},
		{
			"tag": "Secondary Read",
			"q": "Tại sao đọc từ `readPreference: 'secondary'` để giảm tải cho Primary lại gây lỗi mất dữ liệu vừa tạo?",
			"physics": (
				"1) Nhân bản sang Secondary qua Oplog là **bất đồng bộ** (luôn trễ vài ms tới vài giây).\n"
				"2) User vừa tạo đơn (`Primary`) -> màn hình chuyển trang gọi GET chi tiết đơn (`Secondary`) -> Secondary chưa kịp apply Oplog -> trả về **404 Not Found**!"
			),
			"senior": "Mặc định đọc ở `primary` (hoặc `primaryPreferred` + **Causal Consistency Session** nếu cần đọc ở secondary mà vẫn thấy ghi của chính mình); chỉ đẩy báo cáo/analytics sang `secondary`.",
			"exception": "Báo cáo thống kê cuối ngày, tìm kiếm không đòi hỏi dữ liệu tức thời trong 1–2 giây.",
		},
		{
			"tag": "Oplog / Resume",
			"q": "Tại sao dùng Change Streams lại có nguy cơ chết luôn luồng đồng bộ với lỗi `ChangeStreamHistoryLost`?",
			"physics": (
				"1) Change Streams đọc từ **Oplog** (là một Capped Collection có dung lượng giới hạn, tự ghi đè dữ liệu cũ nhất khi đầy).\n"
				"2) Nếu service Consumer (Kafka Connect / Worker) chết 4 tiếng đúng lúc hệ thống ghi bão -> Oplog quay vòng ghi đè mất vị trí `resumeToken` -> khi Consumer bật lại sẽ bị **`ChangeStreamHistoryLost`** và mất hẳn sự kiện!"
			),
			"senior": "Định kích thước Oplog đủ chứa tối thiểu 24–72 giờ đỉnh tải (`oplogMinRetentionHours`), đặt alert Oplog window, và dùng **Outbox Collection** cho sự kiện nghiệp vụ không được phép mất.",
			"exception": "Dữ liệu có thể re-sync toàn bộ từ DB gốc khi bị mất `resumeToken` (vd: rebuild Elastic index).",
		},
		{
			"tag": "TTL Index",
			"q": "Tại sao TTL Index (`expireAfterSeconds`) không xóa document đúng từng giây và dễ gây sụt hiệu năng lúc nửa đêm?",
			"physics": (
				"1) Luồng nền xóa TTL chỉ chạy **mỗi 60 giây 1 lần** và xóa theo batch -> document có thể sống quá hạn 1–2 phút.\n"
				"2) Nếu bạn set `expireAt` cho 5 triệu session cùng hết hạn vào đúng `00:00:00`, đúng 0h đêm MongoDB phải xóa 5 triệu doc + cập nhật mọi Index + ghi 5 triệu lệnh xóa vào Oplog -> gây **I/O Spike** nghẽn cả cụm!"
			),
			"senior": "Thêm **Jitter** ngẫu nhiên vào `expireAt` để rải đều việc xóa, và với dữ liệu log khổng lồ theo ngày nên tách Collection theo ngày/tháng rồi `drop()` tức thì.",
			"exception": "Dữ liệu nhỏ vài nghìn/vài chục nghìn doc mỗi giờ thì TTL Index rất gọn và tiện.",
		},
		{
			"tag": "Sparse vs Partial",
			"q": "Tại sao dùng `sparse: true` cho Index `email` (unique) vẫn bị lỗi trùng `E11000` khi user không nhập email?",
			"physics": (
				"1) `sparse: true` chỉ bỏ qua document **không có key `email`** trong BSON; nếu app ORM/DTO gửi `{ email: null }`, `sparse` vẫn đưa `null` vào Unique Index!\n"
				"2) Chỉ cần 2 user cùng có `email: null` -> ném ngay lỗi **`E11000 duplicate key error: { email: null }`**!"
			),
			"senior": "Thay bằng **Partial Unique Index**: `{ unique: true, partialFilterExpression: { email: { $type: 'string' } } }` — chỉ đánh unique khi `email` thực sự là string.",
			"exception": "Khi chắc chắn tuyệt đối app luôn `unset` field thay vì gán `null`.",
		},
		{
			"tag": "ObjectId vs UUID",
			"q": "Tại sao dùng chuỗi UUIDv4 (`'550e8400-e29b-...'`) làm `_id` lại tốn RAM và chậm hơn `ObjectId` mặc định?",
			"physics": (
				"1) `ObjectId` là binary **12 bytes** (có 4 bytes timestamp tăng dần ở đầu -> append-only vào cuối B-Tree, cache hit cao).\n"
				"2) Chuỗi UUIDv4 dài **36 bytes** (gấp 3 lần!) và **ngẫu nhiên hoàn toàn** -> gây phân mảnh B-Tree, phình kích thước mọi Secondary Index (vì mọi Secondary Index đều lưu kèm `_id`), và làm rớt cache WiredTiger!"
			),
			"senior": "Giữ `_id` là `ObjectId` (hoặc lưu `UUIDv7` dạng `BinData` 16 bytes nếu bắt buộc dùng UUID).",
			"exception": "Hệ thống phân tán yêu cầu client tự sinh ID chuẩn UUID trước khi gọi API (nên dùng `UUIDv7` `BinData`).",
		},
		{
			"tag": "GridFS vs S3",
			"q": "Tại sao có sẵn `GridFS` trong MongoDB nhưng không nên lưu ảnh, PDF hay video vào MongoDB?",
			"physics": (
				"1) GridFS cắt file thành các chunk 255KB lưu vào `fs.chunks`: mỗi lần đọc/ghi file tốn kết nối DB, chiếm **RAM Cache WiredTiger** quý giá (đẩy dữ liệu JSON/Index nghiệp vụ ra ngoài!).\n"
				"2) File nhị phân ghi vào MongoDB còn bị nhân bản qua **Oplog** tới tất cả Secondary, làm phình đĩa và chậm replication gấp nhiều lần so với Object Storage."
			),
			"senior": "Lưu file lên **S3 / MinIO / Cloud Storage** + CDN; MongoDB chỉ lưu metadata (`url`, `size`, `mimeType`, `key`).",
			"exception": "Hệ thống air-gapped nội bộ nhỏ không được phép dựng thêm S3/MinIO và file rất ít.",
		},
		{
			"tag": "Count Trap",
			"q": "Tại sao `collection.countDocuments({})` trên collection 50 triệu document lại treo hàng chục giây?",
			"physics": (
				"1) Khác `count()` cũ đọc metadata, `countDocuments({})` chạy 1 **Aggregation Pipeline** (`$group: { _id: 1, n: { $sum: 1 } }`) để đếm chính xác theo snapshot transaction.\n"
				"2) Nếu filter rỗng `{}` hoặc filter không có Index, nó phải quét 100% document/index!"
			),
			"senior": "Dùng `estimatedDocumentCount()` (`O(1)` đọc từ metadata WiredTiger) khi không cần lọc chính xác; dùng Keyset Pagination (`_id < lastId`) để bỏ tổng số trang.",
			"exception": "Đếm chính xác trên tập kết quả đã lọc hẹp bằng Index (< vài chục nghìn doc).",
		},
		{
			"tag": "Cursor / OOM",
			"q": "Tại sao gọi `collection.find({ status: 'PAID' }).toArray()` không có `.limit()` lại dễ làm sập Pod hoặc lỗi `CursorNotFound`?",
			"physics": (
				"1) `.toArray()` hút toàn bộ hàng trăm nghìn BSON document vào **Heap RAM** của .NET/Node -> chạm giới hạn RAM container và bị Kubernetes **OOMKilled (Exit 137)**!\n"
				"2) Nếu dùng Cursor duyệt chậm mà xử lý mỗi item mất quá lâu (>10 phút không getMore), MongoDB Server tự đóng cursor và ném **`CursorNotFound`**!"
			),
			"senior": "API luôn bắt buộc `.limit()` (Keyset Pagination); batch job duyệt dữ liệu lớn dùng **Keyset Chunking** (`_id > lastId` theo lô 1.000 doc) thay vì giữ 1 cursor mở quá lâu.",
			"exception": "Danh mục cấu hình nhỏ chắc chắn dưới vài trăm document.",
		},
		{
			"tag": "Schema Validation",
			"q": "MongoDB là Schema-less, vậy tại sao bỏ trống không kiểm tra schema (`$jsonSchema`) lại gây lỗi ngầm nghiêm trọng?",
			"physics": (
				"1) Chỉ 1 bug code đẩy `'price': '15000'` (string) thay vì `15000` (int) -> MongoDB vẫn cho lưu bình thường.\n"
				"2) Khi chạy Aggregation `$sum: '$price'`, MongoDB âm thầm **bỏ qua các giá trị string (coi như 0)**, và khi `.sort({ price: 1 })` sẽ xếp lẫn lộn sai hoàn toàn!"
			),
			"senior": "Luôn validate chặt ở tầng App (DTO/FluentValidation/Zod) kết hợp bật MongoDB **`$jsonSchema` validator** (`validationLevel: 'moderate'` hoặc `'strict'`) cho các trường cốt lõi.",
			"exception": "Collection log raw tạm thời từ nhiều webhook bên thứ 3 có cấu trúc tự do.",
		},
		{
			"tag": "allowDiskUse",
			"q": "Tại sao thấy lỗi `Sort exceeded memory limit of 104857600 bytes` lại không nên chỉ nhắm mắt thêm `.allowDiskUse(true)`?",
			"physics": (
				"1) Thêm `.allowDiskUse(true)` chỉ cho phép MongoDB đổ dữ liệu sort tràn ra **file tạm trên ổ đĩa** -> tránh crash query, NHƯNG biến query thành thao tác **Disk I/O nặng nề** (chậm gấp 10–50 lần và tranh IOPS với toàn bộ cụm!).\n"
				"2) Nếu API người dùng gọi đồng thời 100 request đều spill ra disk, ổ cứng DB sẽ bão hòa ngay."
			),
			"senior": "Nguyên nhân gốc là thiếu Index khớp thứ tự Sort (theo quy tắc **ESR**: Equality -> Sort -> Range). Tạo đúng Compound Index để bỏ bước blocking `SORT` trong RAM.",
			"exception": "Báo cáo BI/Analytics chạy nền 1 lần/đêm bắt buộc sort tập dữ liệu lớn không thể đánh index hết.",
		},
	],
}
