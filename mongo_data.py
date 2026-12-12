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
			"id": "tw_shard_hotspot",
			"topic": "Replication & Sharding",
			"scenario": "Sharded Cluster có 8 shard nhưng shard-8 CPU 100% và đầy đĩa, trong khi 7 shard còn lại nhàn rỗi dù lưu lượng ghi rất đều!",
			"options": [
				"Shard Key dùng ObjectId hoặc createdAt dạng Ranged nên mọi bản ghi mới dồn vào chunk lớn nhất ở shard-8; đổi sang Hashed/Compound Shard Key",
				"Thiếu TTL Index trên collection nên dữ liệu cũ không bao giờ được dọn và dồn hết về shard có ID lớn nhất, cần thêm TTL Index để rebalance lại tự động",
				"Read Preference đang đặt là primaryPreferred nên mọi truy vấn đọc cùng kéo CPU của một shard duy nhất",
				"WiredTiger trên shard-8 nén dữ liệu chưa đủ mạnh nên CPU và đĩa của riêng node đó cao hơn hẳn các node còn lại",
			],
			"answer": 0,
			"why": "Giá trị tăng đơn điệu luôn rơi vào range cuối cùng của Ranged Sharding, biến cluster 8 shard thành 1 node ghi đơn.",
			"interview_say": "Đây là monotonic shard key hotspot; khắc phục bằng hashed shard key hoặc prefix có cardinality cao như tenantId.",
		},
		{
			"id": "tw_esr_sort_oom",
			"topic": "Index, ESR & Explain",
			"scenario": "Query tìm đơn hàng lọc theo status='PAID', amount > 100 và sort theo createdAt báo lỗi 'Sort exceeded memory limit of 104857600 bytes'.",
			"options": [
				"Index đang để (status, amount, createdAt) sai quy tắc ESR; đổi thành (status, createdAt, amount) để index giữ sẵn thứ tự sort",
				"Một document vượt quá giới hạn 16MB nên MongoDB phải nạp thêm vào bộ nhớ sort; cần tách bớt field lớn ra collection khác và đặt lại giới hạn sort",
				"Replica Set đang mất quorum bầu Primary nên truy vấn chuyển sang Secondary và bị giới hạn bộ nhớ sort thấp hơn",
				"MongoDB không hỗ trợ sort trên trường Date nên phải đổi `createdAt` sang số nguyên epoch rồi tạo lại index",
			],
			"answer": 0,
			"why": "Range (amount > 100) đứng trước Sort (createdAt) nên index không giữ thứ tự sort được, buộc Mongo sort trên RAM (giới hạn 100MB).",
			"interview_say": "Sắp lại Compound Index theo đúng thứ tự ESR: Equality (status) -> Sort (createdAt) -> Range (amount).",
		},
		{
			"id": "tw_unbounded_array",
			"topic": "Schema Design & Modeling",
			"scenario": "Collection lưu log thiết bị có trường comments là mảng nhúng, sau 6 tháng tốc độ insert giảm thê thảm và nhiều document báo vượt 16MB.",
			"options": [
				"Dính anti-pattern Unbounded Array; tách ra collection riêng có reference hoặc áp dụng Bucket / Subset Pattern",
				"Dữ liệu đang lưu dạng BSON nặng hơn JSON text nên cần chuyển collection sang lưu chuỗi JSON để giảm kích thước",
				"writeConcern đang quá thấp nên mỗi lần `$push` bị ghi nhiều lần; tăng lên w:3 để các lần ghi được gộp lại",
				"Thiếu Multi-Document Transaction nên các lệnh `$push` bị chia nhỏ; bọc mọi cập nhật vào transaction ACID",
			],
			"answer": 0,
			"why": "Document lớn dần phải cấp phát lại vùng nhớ trên đĩa, làm tăng fragmentation và chạm trần 16MB BSON.",
			"interview_say": "Không embed mảng tăng vô hạn; tách sang collection con có reference hoặc dùng Bucket Pattern.",
		},
		{
			"id": "tw_idempotent_consumer",
			"topic": "Atomic Update & Concurrency",
			"scenario": "Consumer xử lý thanh toán nhận trùng 1 message từ Kafka khiến đơn hàng có nguy cơ bị trừ tiền 2 lần khi dùng MongoDB!",
			"options": [
				"Tạo Unique Index trên idempotencyKey/eventId và `updateOne(..., { $setOnInsert }, { upsert: true })` để chặn trùng nguyên tử",
				"Đọc `findOne()` trước, nếu chưa có thì `insertOne()` ở code app, vì đọc trước đã đủ để loại message trùng",
				"Đổi readPreference sang secondary để consumer đọc trạng thái xử lý từ node ít tải hơn, nhờ đó hai worker không còn cùng ghi vào Primary và tránh trừ tiền hai lần",
				"Tăng WiredTiger cache lên 80% RAM để kiểm tra trùng luôn đọc từ bộ nhớ nên không còn khoảng hở giữa hai worker",
			],
			"answer": 0,
			"why": "findOne() rồi insertOne() có cửa sổ Race Condition khi 2 worker chạy song song; Unique Index + $setOnInsert khoá trùng ở mức storage engine.",
			"interview_say": "Luôn đảm bảo idempotency ở tầng DB bằng Unique Index + upsert/$setOnInsert thay vì check-then-insert ở app.",
		},
		{
			"id": "tw_subset_product",
			"topic": "Schema Design & Modeling",
			"scenario": "Trang chi tiết sản phẩm tải mất 3 giây: document `product` nhúng 8.000 review (vài MB) nhưng giao diện chỉ hiện 5 review đầu tiên.",
			"options": [
				"Dùng Subset Pattern: chỉ nhúng vài review mới nhất vào `product`, phần còn lại ở collection `reviews` có index `(productId, createdAt)`",
				"Bật nén `zstd` cho collection để document nhỏ lại vài lần là đủ, vì thời gian tải chủ yếu do kích thước dữ liệu trên đĩa",
				"Thêm projection ẩn mảng `reviews` ở mọi query, vì WiredTiger chỉ đọc đúng các field được chọn từ đĩa chứ không đọc cả document",
				"Tăng WiredTiger cache lên 90% RAM để toàn bộ document sản phẩm luôn nằm sẵn trong bộ nhớ, nhờ đó không còn phải đọc đĩa hay giải nén dữ liệu cho mỗi lần tải trang",
			],
			"answer": 0,
			"why": "Document lớn vẫn phải được nạp cả cục vào cache dù query chỉ chọn vài field; nén chỉ giảm dung lượng đĩa chứ không giảm số byte phải giải nén và vận chuyển. Subset giữ working set nhỏ và document nhẹ.",
			"interview_say": "Embed phần hay đọc (5 review mới nhất + avgRating), reference phần còn lại với index (productId, createdAt).",
		},
		{
			"id": "tw_partial_not_used",
			"topic": "Index, ESR & Explain",
			"scenario": "Có partial index `{ userId: 1 }` với `partialFilterExpression: { status: 'PENDING' }`, nhưng API `find({ userId: 7 })` vẫn chạy COLLSCAN.",
			"options": [
				"Planner chỉ dùng partial index khi filter của query chắc chắn nằm trong tập document đã được index; thêm `status: 'PENDING'` vào query",
				"Partial index chỉ dùng được khi query có `.hint()` tường minh, nên cần đặt `hint({ userId: 1 })` ở mọi query theo `userId`",
				"Cần thêm `sparse: true` vào index để partial index hoạt động với query chỉ lọc theo field đầu tiên của index",
				"Index đang build ở background nên chưa dùng được; chờ build xong, planner sẽ tự dùng nó cho mọi query theo `userId`, kể cả khi query không có điều kiện `status`",
			],
			"answer": 0,
			"why": "Partial index chỉ chứa document thoả điều kiện; query `userId = 7` có thể cần cả document không PENDING nên planner không được phép dùng index (sẽ trả thiếu kết quả). Ép bằng hint có thể trả kết quả thiếu.",
			"interview_say": "Query phải bao hàm điều kiện của partialFilterExpression thì mới dùng được partial index; nếu không thì thiết kế lại index.",
		},
		{
			"id": "tw_group_push_root",
			"topic": "Aggregation & Search",
			"scenario": "Pipeline `$group: { _id: '$userId', orders: { $push: '$$ROOT' } }` báo lỗi document vượt 16MB với những user có hàng chục nghìn đơn.",
			"options": [
				"Không `$push: '$$ROOT'` cả document; chỉ tính `$sum`/`$count`, hoặc `$sort` + `$limit` trước rồi `$push` vài field cần cho kết quả",
				"Thêm `allowDiskUse: true` vì giới hạn 16MB của document kết quả sẽ được nới khi stage tràn ra đĩa tạm của server, giống cách nới giới hạn 100MB của stage",
				"Đổi `$group` thành `$bucketAuto` với 1 bucket cho mỗi user, vì `$bucketAuto` không bị giới hạn kích thước document",
				"Chạy pipeline trên Secondary bằng `readPreference: 'secondary'`, vì Secondary không áp giới hạn 16MB cho kết quả",
			],
			"answer": 0,
			"why": "Mọi document đi qua pipeline, kể cả kết quả của $group, đều bị giới hạn 16MB BSON; allowDiskUse chỉ xử lý giới hạn bộ nhớ 100MB mỗi stage chứ không nới giới hạn này.",
			"interview_say": "Không gom cả document vào mảng; chỉ giữ số liệu tổng hợp hoặc top N field cần thiết.",
		},
		{
			"id": "tw_coupon_double",
			"topic": "Atomic Update & Concurrency",
			"scenario": "Mã giảm giá một lần được redeem hai lần khi người dùng bấm đúp nút thanh toán; code hiện tại `findOne` kiểm tra rồi `updateOne` gán `usedBy`.",
			"options": [
				"Redeem bằng `updateOne({ _id: code, usedBy: null }, { $set: { usedBy: userId } })` rồi kiểm tra `modifiedCount === 1` để xác định ai thắng",
				"Thêm `readConcern: 'majority'` vào `findOne` kiểm tra coupon trước khi `updateOne`, để luôn đọc đúng trạng thái mới nhất của mã",
				"Chặn ở frontend bằng cách disable nút và debounce 500ms, vì khi đó request trùng không thể tới server, kể cả request do retry của mạng hay từ tab trình duyệt khác",
				"Bọc `findOne` và `updateOne` trong `try/catch` rồi retry khi `updateOne` ném lỗi, vì MongoDB báo lỗi nếu coupon đã dùng",
			],
			"answer": 0,
			"why": "Check rồi mới update có khoảng hở giữa hai bước; đẩy điều kiện `usedBy: null` vào filter của update làm việc kiểm tra và gán thành 1 thao tác atomic. Debounce phía client không chặn được request trùng từ retry hay từ client khác.",
			"interview_say": "Dồn điều kiện vào filter của lệnh ghi atomic và dựa vào modifiedCount, không check-then-act ở app.",
		},
		{
			"id": "tw_hot_fee_wallet",
			"topic": "Transaction & Consistency",
			"scenario": "Chuyển tiền giữa hai ví bằng transaction; load test 500 rps thì 30% request ném `WriteConflict`. Mọi giao dịch đều cộng phí vào cùng một ví hệ thống.",
			"options": [
				"Ví phí là document nóng, mọi transaction đụng nhau; tách thành N document con chọn ngẫu nhiên hoặc ghi phí bất đồng bộ qua ledger rồi cộng dồn sau",
				"Tăng `transactionLifetimeLimitSeconds` để các transaction đứng chờ nhau lâu hơn, WriteConflict sẽ tự biến mất khi có đủ thời gian chờ và hàng đợi ví phí được xử lý tuần tự",
				"Đổi `readConcern` của transaction thành `'local'`, vì WriteConflict chỉ xuất hiện khi dùng snapshot đọc theo majority",
				"Thêm retry vô hạn không có backoff trong callback `withTransaction`, vì retry càng nhanh thì càng dễ qua được xung đột",
			],
			"answer": 0,
			"why": "Snapshot Isolation làm transaction thứ hai cùng sửa 1 document bị abort; throughput bị chặn bởi document nóng, nên phải giảm tranh chấp ở tầng dữ liệu (chia counter, ghi bất đồng bộ) chứ không phải tăng thời gian chờ.",
			"interview_say": "Tìm document nóng dùng chung, chia nhỏ hoặc đưa ra khỏi đường găng của transaction; vẫn giữ withTransaction có backoff.",
		},
		{
			"id": "tw_failover_rollback",
			"topic": "Replication & Sharding",
			"scenario": "Primary sập, Secondary lên thay. Khi node cũ quay lại, 40 đơn đã trả 201 cho khách biến mất khỏi DB và node cũ ghi log 'rollback'.",
			"options": [
				"Client ghi với `w: 1` nên bản ghi chưa tới đa số bị rollback; chuyển sang `w: 'majority'` và khôi phục từ file BSON trong thư mục `rollback`",
				"Oplog quá nhỏ nên Secondary lên Primary đã bỏ qua bản ghi cũ; chỉ cần tăng kích thước oplog là các lần failover sau không còn mất dữ liệu nữa, kể cả với w: 1",
				"App đọc với `readConcern: 'local'` nên thấy cả bản ghi chưa commit; đổi sang `'majority'` thì các đơn đã ghi sẽ hiện lại",
				"Journal bị tắt trên node cũ nên bản ghi chưa flush mất lúc crash; bật `j: true` ở mọi lệnh sẽ thay thế được `w: 'majority'`",
			],
			"answer": 0,
			"why": "Rollback xảy ra khi dữ liệu mới chỉ nằm ở Primary cũ chưa kịp sang đa số; node cũ lưu phần bị rollback thành file BSON để có thể khôi phục thủ công. Từ 5.0 mặc định là majority trong hầu hết trường hợp, nhưng cấu hình tường minh w:1 hoặc cụm cũ vẫn dính.",
			"interview_say": "Ghi tài chính phải w: 'majority' (kèm retryable writes), và có quy trình khôi phục file rollback.",
		},
		{
			"id": "tw_jumbo_tenant",
			"topic": "Replication & Sharding",
			"scenario": "Collection shard theo `{ tenantId: 1 }`; một tenant lớn chiếm 40% dữ liệu, shard chứa nó đầy đĩa và Balancer báo chunk jumbo không di chuyển được.",
			"options": [
				"Chunk tenant lớn cùng một giá trị shard key nên không tách được; `refineCollectionShardKey` (4.4+) hoặc `reshardCollection` (5.0+) sang `{ tenantId: 1, orderId: 1 }`",
				"Chạy `sh.splitAt` nhiều lần trên chunk jumbo để cắt nhỏ theo `tenantId`, sau đó Balancer sẽ tự chuyển các mảnh sang shard khác",
				"Thêm shard mới vì Balancer chỉ chuyển được chunk khi số shard lớn hơn số tenant, và chunk jumbo sẽ tự rời đi sau đó",
				"Chạy `compact` trên shard đầy đĩa để thu hồi dung lượng; cờ jumbo chỉ là cảnh báo, không ảnh hưởng gì đến phân phối dữ liệu",
			],
			"answer": 0,
			"why": "Chunk mà mọi document có cùng giá trị shard key thì không có điểm chia (indivisible) nên thành jumbo. Phải làm shard key mịn hơn bằng cách thêm hậu tố (refine, cần index) hoặc reshard.",
			"interview_say": "Shard key phải có cardinality đủ mịn cho tenant lớn nhất, ví dụ { tenantId: 1, orderId: 1 }.",
		},
		{
			"id": "tw_search_sync_null",
			"topic": "Change Streams, Outbox & CDC",
			"scenario": "Consumer đồng bộ Elasticsearch dùng `fullDocument: 'updateLookup'`, thỉnh thoảng nhận event update có `fullDocument: null`.",
			"options": [
				"Document đã bị xoá hoặc đổi trước lúc lookup nên trả null; từ 6.0 dùng post-image (`fullDocument: 'required'`) hoặc xử lý theo event delete kế tiếp",
				"Event bị hỏng do `resumeToken` quá cũ; xoá token đã lưu và mở change stream mới từ đầu oplog bằng `startAtOperationTime` cũ nhất",
				"Lookup chỉ chạy được trên Primary nên consumer đọc từ Secondary luôn nhận null; đổi readPreference sang primary là hết",
				"`updateLookup` chỉ hỗ trợ document nhỏ hơn 1MB nên null xuất hiện ở document lớn; cần cắt bớt field trước khi update",
			],
			"answer": 0,
			"why": "updateLookup đọc lại document tại thời điểm sau đó nên có thể null nếu document đã bị xoá; consumer cần chịu được trường hợp này. Post-image (6.0+, phải bật changeStreamPreAndPostImages) cho trạng thái ngay sau thay đổi.",
			"interview_say": "Coi fullDocument là best-effort; dùng post-image khi cần chính xác và xử lý idempotent theo event delete.",
		},
		{
			"id": "tw_index_build_peak",
			"topic": "Ops, TTL & Data Lifecycle",
			"scenario": "Thêm index trên collection 300 triệu document vào giờ cao điểm; p99 của API tăng gấp 10 trong 20 phút.",
			"options": [
				"Index build tranh I/O và cache với tải ghi; build vào giờ thấp điểm, hoặc build lần lượt từng node (rolling) rồi theo dõi bằng `currentOp`",
				"Tạo index với `background: true` thì không ảnh hưởng tải; tuỳ chọn này vẫn có tác dụng như cũ ở mọi phiên bản MongoDB",
				"Tạo index trên Primary rồi tạm đặt `w: 0` cho mọi lệnh ghi của app để quá trình build không bị chặn bởi các lệnh ghi",
				"Đặt `readConcern: 'available'` cho mọi query để index đang build không bị planner chọn nhầm trong lúc chưa hoàn tất",
			],
			"answer": 0,
			"why": "Index build ngốn I/O, CPU và cache của WiredTiger. Từ 4.2 tuỳ chọn background bị bỏ qua (mọi build dùng cơ chế mới), nên cần lên kế hoạch thời điểm hoặc rolling build chứ không trông vào background:true.",
			"interview_say": "Index trên collection lớn là thay đổi vận hành: chọn giờ thấp điểm/rolling, theo dõi currentOp và có phương án dừng.",
		},
		{
			"id": "tw_validator_strict",
			"topic": "Ops, TTL & Data Lifecycle",
			"scenario": "Bật `$jsonSchema` validator mức strict trên collection 80 triệu document cũ; ngay sau đó các app cũ báo `Document failed validation` khi update.",
			"options": [
				"Dùng `validationAction: 'warn'` và `validationLevel: 'moderate'` trước, backfill sửa dữ liệu cũ rồi mới chuyển sang `'error'`",
				"Tắt validator hoàn toàn bằng `validator: {}` rồi bật lại lúc nửa đêm, vì MongoDB tự sửa mọi document cũ khi bật lại ở mức strict",
				"Chạy lệnh `validate` trên collection, nó sẽ tự sửa các document cũ theo `$jsonSchema` và gỡ lỗi đang chặn ghi",
				"Đặt `validationLevel: 'off'` rồi dựa vào Unique Index để chặn dữ liệu bẩn mới thay cho việc kiểm tra schema",
			],
			"answer": 0,
			"why": "Mức strict áp dụng cho mọi insert và update kể cả document cũ chưa hợp lệ; moderate chỉ kiểm document đã hợp lệ và document mới, còn warn chỉ ghi log. Lệnh validate chỉ kiểm tra cấu trúc dữ liệu, không sửa nội dung.",
			"interview_say": "Triển khai validator theo giai đoạn: warn + moderate, backfill dữ liệu cũ, rồi mới error/strict.",
		},
	],
	"deeps": [
		{
			"id": "mgd1",
			"title": "Case Study: Thiết kế Schema MongoDB cho Hệ thống Đơn hàng & Lịch sử Sản phẩm",
			"topic": "Schema Design & Modeling",
			"level": "mid",
			"sections": [
				("1. Bối cảnh và triệu chứng", "Shop online có collection `products` (khoảng 200 nghìn sản phẩm, mỗi sản phẩm vài nghìn review) và `orders` (mỗi đơn 1 đến 20 món). Bản schema đầu tiên nhúng toàn bộ review vào product và chỉ lưu `productId` trong order. Triệu chứng sau vài tháng: trang chi tiết sản phẩm hot tải chậm, trang lịch sử đơn phải `$lookup` sang products rồi hiển thị sai giá khi sản phẩm đã đổi giá, và vài document product tiến gần giới hạn 16MB. Số liệu ở đây chỉ mang tính minh hoạ, quan trọng là cơ chế."),
				("2. Chẩn đoán", "Bước 1: chạy `db.products.find({ _id: id }).explain('executionStats')` để thấy truy vấn đúng index nhưng `docsExamined` bằng 1 mà thời gian vẫn cao, tức chi phí nằm ở kích thước document chứ không ở index. Bước 2: dùng `$bsonSize` trong aggregation để xếp hạng document lớn nhất và xem phân bố kích thước. Bước 3: xem pipeline của trang lịch sử đơn, mỗi đơn kéo thêm 1 đến 20 lần tra cứu sang products qua `$lookup`. Bước 4: so sánh giá trong đơn với giá hiện tại của sản phẩm để thấy dữ liệu lịch sử đã sai."),
				("3. Nguyên nhân gốc", "Hai quyết định schema ngược với nguyên tắc 'dữ liệu được đọc cùng nhau thì lưu cùng nhau'. Thứ nhất, mảng review nhúng là Unbounded Array: mỗi lần đọc product WiredTiger phải nạp cả document nặng vào cache dù giao diện chỉ cần 5 review, và mọi lần thêm review đều sửa chính document đó nên nhiều writer tranh chấp. Thứ hai, order chỉ lưu tham chiếu nên hoá đơn phụ thuộc vào trạng thái hiện tại của product: đổi giá hay đổi tên sản phẩm làm đơn cũ sai, và mỗi lần xem đơn tốn thêm các lần tra cứu."),
				("4. Phương án A, B, C", "Phương án A: giữ nguyên, chỉ thêm index và tăng cache. Dễ làm nhưng không chữa được vấn đề kích thước và tốc độ tăng review. Phương án B: tách toàn bộ review sang collection `reviews` và `$lookup` khi cần. Document nhỏ lại nhưng trang product phải join mỗi lần tải. Phương án C: kết hợp Subset Pattern (chỉ nhúng 5 review mới nhất cùng `avgRating` và `reviewCount` trong product) với collection `reviews` đầy đủ có index `(productId, createdAt)`, và dùng Extended Reference cho order (nhúng snapshot tên, giá lúc mua trong `items`). Trade-off của C là phải duy trì bản sao: khi có review mới phải cập nhật `avgRating` và danh sách 5 review mới nhất."),
				("5. Cách làm được chọn và vì sao", "Chọn phương án C vì nó khớp mẫu truy cập thực tế: trang product đọc rất nhiều, hầu như chỉ cần vài review mới nhất và điểm trung bình; trang đơn hàng cần đúng giá lúc mua. Khi có review mới: ghi vào `reviews` rồi cập nhật product bằng một lệnh atomic trên 1 document, `$inc` cho `reviewCount`, `$push` kèm `$each` và `$slice: -5` cho danh sách review mới nhất, và cập nhật `avgRating` (lưu thêm `ratingSum` để tính trung bình bằng phép chia, tránh phải quét lại toàn bộ review). Hai bước ghi hai collection không cần transaction vì phần bản sao chấp nhận trễ một chút; có thể sửa lại bằng job đối soát."),
				("6. Rollout, rollback và đo lại", "Triển khai theo giai đoạn: thêm field mới và index trước, code mới đọc được cả hai dạng (có `schemaVersion`), backfill batch nhỏ có throttle để không làm đầy cache, rồi mới ngừng ghi vào mảng review cũ. Giữ bản cũ đọc được tới khi đo xong. Sau cùng đo lại: kích thước trung bình của document product, `executionTimeMillis` của trang product và số lần `$lookup` ở trang đơn hàng. Rollback đơn giản vì dữ liệu cũ chưa bị xoá cho tới bước cuối."),
				("7. Bài học và bẫy khi phỏng vấn", "Bẫy phổ biến là trả lời 'embed hết cho khỏi join' hoặc 'reference hết như SQL'. Câu trả lời tốt phân tích từng quan hệ theo ba tiêu chí: số lượng có giới hạn không, có luôn đọc cùng nhau không, và dữ liệu con có cần cập nhật độc lập không. Hãy nhắc cả chi phí của bản sao (duy trì nhất quán, trễ) và vì sao snapshot giá trong order là đúng nghiệp vụ chứ không phải trùng lặp dữ liệu."),
			],
			"diagram": "products (document nhỏ)            reviews (đầy đủ)\n┌──────────────────────────┐      ┌────────────────────────┐\n│ _id, title, price        │      │ productId, createdAt   │\n│ avgRating, reviewCount   │─────▶│ rating, text, userId   │\n│ latestReviews[5] (Subset)│      │ index(productId,       │\n└──────────────────────────┘      │       createdAt DESC)  │\norders: items[{productId, title,  └────────────────────────┘\n        priceAtPurchase, qty}]  <- snapshot lúc mua",
			"code": "// Thêm review: ghi reviews, rồi cập nhật bản sao trên product (1 document, atomic)\ndb.reviews.insertOne({ productId, userId, rating, text, createdAt: new Date() });\ndb.products.updateOne(\n  { _id: productId },\n  {\n    $inc: { reviewCount: 1, ratingSum: rating },\n    $push: { latestReviews: { $each: [{ userId, rating, text }], $position: 0, $slice: 5 } }\n  }\n);\n// Order: Extended Reference (snapshot giá lúc mua)\n{ _id, userId, status: 'PAID', schemaVersion: 2,\n  items: [{ productId, title, priceAtPurchase, qty }], total }",
			"qa_q": "Interviewer hỏi: avgRating và latestReviews trong product có thể lệch so với collection reviews. Bạn xử lý thế nào, và khi nào bạn dùng Multi-Document Transaction?",
			"qa_a": "Tôi chấp nhận lệch ngắn hạn vì đây là dữ liệu hiển thị, không phải số dư tiền: cập nhật product bằng một lệnh atomic ($inc, $push với $slice) ngay sau khi ghi review, và chạy job đối soát định kỳ tính lại từ collection reviews để sửa sai lệch. Tôi chỉ dùng Multi-Document Transaction khi hai thay đổi bắt buộc cùng thành công hoặc cùng thất bại, như chuyển tiền giữa hai ví; còn với 1 document đã atomic sẵn thì ưu tiên thiết kế để mọi thứ cần nhất quán nằm trong 1 document.",
		},
	],
	"topic_drills": [
		{
			"id": "drill_esr_covered",
			"topic": "Index, ESR & Explain",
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
						"Projection mặc định vẫn trả `_id`, mà `_id` không nằm trong index nên phải FETCH document; cần thêm `_id: 0`",
						"Điều kiện Range `$gt` trên `amount` khiến index bị bỏ qua hoàn toàn nên engine luôn phải đọc document để lọc lại",
						"Có `.sort()` theo `createdAt` nên MongoDB phải nạp document gốc để sắp xếp; chỉ query không sort mới covered được",
						"Collection quá lớn nên planner tắt Covered Query; cần `hint()` ép index và tăng cache WiredTiger để bật lại",
					],
					"answer": 0,
					"explain": "Mặc định MongoDB luôn trả về `_id`. Nếu `_id` không nằm trong index, engine bắt buộc phải fetch document gốc để lấy `_id` -> muốn `totalDocsExamined: 0` phải chỉ định `{ _id: 0, createdAt: 1, amount: 1 }`.",
				},
				{
					"id": "mgd_esr_3",
					"q": "Khi dùng `$in` với một danh sách nhỏ giá trị như `{ status: { $in: ['PAID', 'SHIPPED'] }, createdAt: { $gt: d } }` và `.sort({ createdAt: -1 })`, điều gì xảy ra với index `{ status: 1, createdAt: -1 }`?",
					"options": [
						"Mỗi giá trị `$in` là một khoảng index riêng; thứ tự `createdAt` chỉ giữ nếu planner dùng SORT_MERGE, không thì có SORT chặn trên RAM",
						"`$in` bị xử lý như Range nên phải đặt `status` sau `createdAt` trong index, nếu không index bị bỏ qua và chạy COLLSCAN trên toàn bộ collection orders",
						"Index `{ status: 1, createdAt: -1 }` chỉ phục vụ sort khi filter là một giá trị đơn; với `$in` luôn sort lại ở app",
						"Planner tự chuyển `$in` thành `$or` rồi bỏ qua index vì `$or` không bao giờ dùng được index cho từng nhánh",
					],
					"answer": 0,
					"explain": "`$in` với nhiều giá trị tương đương nhiều Equality lookup riêng lẻ trên B-Tree; MongoDB có thể phải thực hiện in-memory SORT (hoặc IXSCAN nhiều nhánh) tuỳ selectivity và cardinality.",
				},
				{
					"id": "mgd_esr_4",
					"q": "Trong `explain('executionStats')`, cặp chỉ số nào chứng tỏ Index đang lọc cực kém dù vẫn thấy `stage: 'IXSCAN'`?",
					"options": [
						"`totalKeysExamined: 450000`, `totalDocsExamined: 450000`, `nReturned: 12`: quét 450 nghìn key để giữ lại 12 kết quả",
						"`totalKeysExamined: 12`, `totalDocsExamined: 0`, `nReturned: 12`: mọi key quét đều trả về, không fetch document (Covered Query)",
						"`totalKeysExamined: 15`, `totalDocsExamined: 12`, `nReturned: 12`: chỉ quét thừa 3 key so với 12 kết quả trả về",
						"`executionTimeMillis: 1`, `totalKeysExamined: 1`, `totalDocsExamined: 1`, `nReturned: 1`: mỗi bước chỉ đúng 1 mục",
					],
					"answer": 0,
					"explain": "IXSCAN không đồng nghĩa với nhanh! Nếu phải duyệt 450.000 keys/docs chỉ để trả về 12 docs, index đang đặt sai thứ tự cột hoặc thiếu điều kiện lọc có selectivity cao.",
				},
				{
					"id": "mgd_esr_5",
					"q": "Tại sao MongoDB từ chối tạo Compound Index `{ tags: 1, categories: 1 }` nếu cả `tags` và `categories` đều là Array trong cùng 1 document?",
					"options": [
						"Để tránh Cartesian explosion: một document sẽ sinh m × n index entry (parallel arrays)",
						"Vì mỗi phần tử mảng phải có `_id` riêng làm khoá phụ cho Multikey Index trên cả hai mảng cùng lúc",
						"Vì BSON không cho phép hai field kiểu Array cùng tồn tại trong một document đã có Multikey Index",
						"Vì WiredTiger chỉ giữ được một multikey path cho mỗi Compound Index và không nén được các key lặp",
					],
					"answer": 0,
					"explain": "Nếu 1 doc có 100 tags và 100 categories, compound multikey sẽ tạo 10.000 entries chỉ cho 1 doc. MongoDB giới hạn tối đa 1 array field trong 1 Compound Index.",
				},
			],
		},
		{
			"id": "drill_search_collation",
			"topic": "Aggregation & Search",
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
						"Tạo index `{ email: 1 }` thường rồi query `/^alice@co\\.com$/i`, regex neo đầu cuối nên vẫn đi range scan",
						"Tạo `$text` index trên `email` rồi query `$text: { $search: 'alice@co.com' }`, vì `$text` không phân biệt hoa/thường",
						"Dùng `$expr: { $eq: [{ $toLower: '$email' }, 'alice@co.com'] }`, MongoDB tự dựng function index cho biểu thức",
					],
					"answer": 0,
					"explain": "Collation `strength: 2` bỏ qua hoa/thường ở tầng B-Tree index. Lưu ý query bắt buộc phải truyền đúng `collation` khớp với định nghĩa index mới dùng được index đó.",
				},
				{
					"id": "mgd_search_3",
					"q": "Giới hạn kiến trúc nào của MongoDB native `$text` index thường khiến team phải chuyển sang Atlas Search (Lucene) hoặc Elasticsearch?",
					"options": [
						"Mỗi collection chỉ có 1 `$text` index và không hỗ trợ fuzzy/typo tolerance hay autocomplete n-gram",
						"`$text` index không hỗ trợ stemming và stop words nên không dùng được cho văn bản tiếng Anh thực tế",
						"`$text` index buộc phải nằm trong Multi-document Transaction nên mọi truy vấn tìm kiếm chịu chi phí snapshot lớn",
						"`$text` index không dùng được với `.limit()` hay `$meta: 'textScore'` nên không thể xếp hạng theo độ liên quan",
					],
					"answer": 0,
					"explain": "MongoDB chỉ cho phép 1 `$text` index duy nhất trên mỗi collection, không có fuzzy typo tolerance (`maxEdits`), không có n-gram autocomplete tốt như Lucene.",
				},
				{
					"id": "mgd_search_4",
					"q": "Trong `$text: { $search: '\"wiredtiger cache\" -mmap' }`, cú pháp dấu ngoặc kép và dấu `-` có ý nghĩa gì?",
					"options": [
						"Tìm đúng cụm `'wiredtiger cache'` (exact phrase) và loại các document chứa từ `mmap`",
						"Tìm OR giữa ba từ `wiredtiger`, `cache`, `mmap` rồi xếp hạng theo textScore, dấu `-` chỉ là ký tự phân cách",
						"Chạy regex không phân biệt hoa/thường cho cả cụm, dấu `-` đảo ngược kết quả regex (NOT match)",
						"Bắt buộc cả ba từ cùng xuất hiện (AND) theo bất kỳ thứ tự nào, ngoặc kép chỉ để escape khoảng trắng",
					],
					"answer": 0,
					"explain": "Trong `$text.$search`, ngoặc kép `\"...\"` biểu thị exact phrase match (AND theo đúng thứ tự từ), còn tiền tố `-word` là negation (loại trừ document chứa từ đó).",
				},
			],
		},
		{
			"id": "drill_atomic_occ",
			"topic": "Atomic Update & Concurrency",
			"title": "Oversell, Atomic Update & Optimistic Lock",
			"summary": "Chống race condition Flash Sale, findOneAndUpdate, version-based OCC, vì sao 1 doc không cần Tx.",
			"questions": [
				{
					"id": "mgd_atom_1",
					"q": "Flash Sale còn `qty: 1`. Hai request đồng thời chạy `doc = findOne({ _id: sku })`, thấy `qty >= 1` rồi gọi `replaceOne({ _id: sku }, { ...doc, qty: doc.qty - 1 })`. Kết quả là gì?",
					"options": [
						"Cả hai cùng thành công và ghi `qty: 0`: bán 2 món khi kho chỉ có 1 (Lost Update / Oversell)",
						"Request đến sau nhận `WriteConflict` vì `replaceOne` giữ snapshot, nên chỉ một request thành công và app phải retry",
						"MongoDB tự khoá document từ `findOne()` tới `replaceOne()` trong cùng session nên request thứ hai bị chặn lại",
						"Request thứ hai nhận lỗi `DuplicateKey` vì `replaceOne` cố ghi lại `_id` đã tồn tại với nội dung khác",
					],
					"answer": 0,
					"explain": "`findOne()` không giữ write lock cho tới `replaceOne()`. Hai thread cùng đọc `qty: 1` rồi cùng ghi `qty: 0` gây Lost Update / Oversell.",
				},
				{
					"id": "mgd_atom_2",
					"q": "Đoạn code nào giải quyết triệt để bài toán trừ kho Flash Sale trên 1 document SKU với hiệu năng cao nhất?",
					"options": [
						"`db.inv.findOneAndUpdate({ _id: sku, qty: { $gte: n } }, { $inc: { qty: -n } }, { returnDocument: 'after' })`",
						"`findOne()` kiểm tra `qty >= n` rồi `updateOne({ _id: sku }, { $inc: { qty: -n } })` trong cùng một `session` để driver khoá document",
						"`updateOne({ _id: sku }, { $inc: { qty: -n } })` rồi đọc lại; nếu `qty < 0` thì cộng trả lại n, chấp nhận âm tạm thời",
						"Thêm `maxTimeMS: 10` và `readConcern: 'linearizable'` vào `findOne()` trước `updateOne()` để luôn đọc bản mới nhất",
					],
					"answer": 0,
					"explain": "Thao tác trên 1 document đơn lẻ ở MongoDB luôn atomic. Đưa điều kiện `qty: { $gte: n }` vào filter của `findOneAndUpdate` sẽ khoá và trừ nguyên tử; nếu hết hàng trả về `null`.",
				},
				{
					"id": "mgd_atom_3",
					"q": "Khi nghiệp vụ phức tạp buộc phải đọc document về App Server để tính toán rồi mới ghi đè lại, cách triển khai Optimistic Concurrency Control (OCC) chuẩn là gì?",
					"code": "// doc đọc về có version: 5",
					"options": [
						"`updateOne({ _id, version: 5 }, { $set: {...}, $inc: { version: 1 } })`; nếu `matchedCount === 0` thì đọc lại và retry",
						"`updateOne({ _id }, { $set: {...}, $inc: { version: 1 } })` rồi so `version` trả về với 5 để phát hiện ghi đè sau khi đã ghi",
						"Đọc với `readConcern: 'majority'` rồi `replaceOne({ _id }, newDoc)`; majority đảm bảo không ai ghi xen vào giữa",
						"Bật `upsert: true` cho mọi lệnh update, nếu document đã bị đổi thì upsert tạo bản mới thay cho bản cũ",
					],
					"answer": 0,
					"explain": "Lọc theo `version: 5` trong filter và tăng `$inc: { version: 1 }` cùng lúc: nếu có thread khác đã sửa trước (version thành 6), `matchedCount` sẽ là 0 giúp app phát hiện xung đột và retry.",
				},
				{
					"id": "mgd_atom_4",
					"q": "Để xử lý idempotency khi Kafka giao trùng event `evt_99`, lệnh nào đảm bảo chỉ insert đúng 1 lần mà không dính race condition?",
					"options": [
						"Unique Index trên `eventId` cùng `updateOne({ eventId: 'evt_99' }, { $setOnInsert: { at: now } }, { upsert: true })`",
						"`if (!(await findOne({ eventId: 'evt_99' }))) await insertOne({ eventId: 'evt_99' })` bọc trong `try/catch` toàn handler",
						"`findOneAndReplace({ eventId: 'evt_99' }, doc, { upsert: true })` trên collection chỉ có index thường `{ eventId: 1 }` không unique",
						"Lưu `evt_99` vào Redis với TTL 5 giây trước khi gọi `insertOne`, nếu key đã có thì bỏ qua message",
					],
					"answer": 0,
					"explain": "Check-then-insert ở app luôn có cửa sổ race condition. Unique Index + `$setOnInsert` với `upsert: true` thực thi kiểm tra và chèn nguyên tử ngay tại storage engine.",
				},
			],
		},
		{
			"id": "drill_tx_isolation",
			"topic": "Transaction & Consistency",
			"title": "Multi-Doc Tx, WriteConflict & Isolation",
			"summary": "Snapshot Isolation, TransientTransactionError, withTransaction() retry và deterministic ordering.",
			"questions": [
				{
					"id": "mgd_tx_1",
					"q": "Trong MongoDB Multi-Document Transaction, khi Transaction A và Transaction B cùng cập nhật một document `wallets._id = 'W1'`, điều gì xảy ra?",
					"options": [
						"Dưới Snapshot Isolation, transaction ghi sau nhận `WriteConflict` (`TransientTransactionError`) và bị abort, app phải retry",
						"Transaction B tự chờ A commit rồi chạy tiếp từ trạng thái mới nhất, giống `SELECT ... FOR UPDATE` của SQL",
						"Cả hai commit thành công, bản commit sau ghi đè bản trước vì MongoDB mặc định dùng Last-Write-Wins cho mọi document",
						"MongoDB hạ cả hai về `readConcern: 'local'` rồi gộp hai thay đổi bằng cách cộng dồn các `$inc` vào cùng document",
					],
					"answer": 0,
					"explain": "MongoDB không dùng pessimistic lock đợi lâu như SQL; dưới Snapshot Isolation, xung đột ghi trên cùng document sẽ abort 1 transaction với nhãn `TransientTransactionError`.",
				},
				{
					"id": "mgd_tx_2",
					"q": "Tại sao tài liệu MongoDB luôn khuyên dùng `session.withTransaction(async () => ...)` thay vì tự gọi `startTransaction()` / `commitTransaction()` thủ công?",
					"options": [
						"`withTransaction()` tự retry khi gặp `TransientTransactionError` và `UnknownTransactionCommitResult` theo logic chuẩn của driver",
						"`withTransaction()` bỏ qua giới hạn `transactionLifetimeLimitSeconds` 60 giây nên không cần lo transaction chạy lâu",
						"`withTransaction()` cho phép chạy transaction trên Standalone node nhờ driver giả lập snapshot ở phía client, không cần dựng Replica Set như `startTransaction()`",
						"`withTransaction()` tự bật `w: 1` và `readConcern: 'local'` để giảm độ trễ commit so với `commitTransaction()` thủ công",
					],
					"answer": 0,
					"explain": "Driver helper `withTransaction()` tích hợp sẵn vòng lặp retry với backoff cho cả lỗi `TransientTransactionError` (WriteConflict) lẫn `UnknownTransactionCommitResult` (mạng chập chờn lúc commit).",
				},
				{
					"id": "mgd_tx_3",
					"q": "Khi một transaction cần trừ kho nhiều SKU cùng lúc (ví dụ `[skuB, skuA]`), làm sao giảm thiểu tỷ lệ `WriteConflict` / xung đột chéo giữa các request song song?",
					"options": [
						"Sắp xếp danh sách SKU theo `_id` tăng dần (`[skuA, skuB]`) rồi mới update, để mọi transaction chạm tài nguyên theo cùng một thứ tự",
						"Dùng `bulkWrite` với `ordered: false` để MongoDB tự xếp lại thứ tự thực thi các update và tránh xung đột giữa các transaction chạy song song nhau",
						"Đổi `readConcern` của transaction sang `'available'` để transaction không giữ snapshot và không bao giờ đụng nhau",
						"Tăng `transactionLifetimeLimitSeconds` lên 3600 để các transaction có đủ thời gian chờ nhau thay vì bị abort",
					],
					"answer": 0,
					"explain": "Deterministic document ordering (sort IDs tăng dần) đảm bảo mọi transaction chạm cùng tập tài nguyên theo một chiều cố định, tránh xung đột vòng tròn và giảm hẳn retry.",
				},
				{
					"id": "mgd_tx_4",
					"q": "Độ trễ và chi phí lớn nhất khi lạm dụng Multi-Document Transaction quá 60 giây hoặc sửa hàng chục nghìn document trong 1 Tx là gì?",
					"options": [
						"Snapshot cũ buộc WiredTiger giữ thêm history, phình cache; quá 60 giây (mặc định) thì server tự abort transaction",
						"Collection bị chuyển thành Capped Collection khi transaction chạm hơn 10.000 document trong cùng một lần commit",
						"Oplog bị khoá ghi cho tới khi transaction commit, nên mọi client khác trên Replica Set không ghi được trong lúc đó",
						"Mọi index của collection bị drop tạm thời trong suốt transaction rồi build lại ở lúc commit để đảm bảo atomic",
					],
					"answer": 0,
					"explain": "Transaction mở lâu buộc WiredTiger phải giữ lại các bản ghi lịch sử (history store) phục vụ Snapshot Isolation, làm phình cache và dễ chạm trần `transactionLifetimeLimitSeconds` (60s).",
				},
			],
		},
		{
			"id": "drill_partial_ttl_schema",
			"topic": "Index, ESR & Explain",
			"title": "Partial, Sparse, TTL & Schema Validation",
			"summary": "Bẫy null của sparse: true, Partial Index nhỏ hơn index đầy đủ, TTL 60s jitter và $jsonSchema.",
			"questions": [
				{
					"id": "mgd_idx_1",
					"q": "Tạo `db.users.createIndex({ phone: 1 }, { unique: true, sparse: true })`. Khi insert 2 user đều có `{ phone: null }`, chuyện gì xảy ra?",
					"options": [
						"User thứ hai lỗi `E11000 duplicate key` vì `sparse` vẫn index giá trị `null` (chỉ bỏ qua document thiếu field)",
						"Cả hai insert thành công vì `sparse: true` coi `phone: null` như thiếu field và bỏ khỏi index",
						"User thứ hai nhận `WriteConflict` vì hai document cùng giữ một khoá `null`, driver tự retry tới khi qua",
						"MongoDB tự xoá field `phone` của user thứ hai để thoả ràng buộc unique rồi insert bình thường",
					],
					"answer": 0,
					"explain": "Đây là bẫy kinh điển: `sparse: true` chỉ bỏ qua document KHÔNG CÓ field `phone`, còn nếu có `phone: null` thì vẫn đưa vào index và đụng Unique!",
				},
				{
					"id": "mgd_idx_2",
					"q": "Cách khắc phục chuẩn cho bài toán Unique trên field optional (cho phép thiếu field HOẶC `null`, chỉ duy nhất khi là string khác rỗng)?",
					"options": [
						"`createIndex({ phone: 1 }, { unique: true, partialFilterExpression: { phone: { $type: 'string' } } })`",
						"`createIndex({ phone: 1 }, { unique: true, background: true })` rồi bỏ qua lỗi E11000 ở tầng app khi `phone` là `null`",
						"`createIndex({ phone: 'hashed' }, { unique: true })` để các giá trị `null` được băm thành những khoá khác nhau",
						"`createIndex({ phone: 1 }, { unique: true, collation: { locale: 'en', strength: 2 } })` để `null` được coi là khác nhau",
					],
					"answer": 0,
					"explain": "`partialFilterExpression: { phone: { $type: 'string' } }` chỉ index những document có `phone` thực sự là string, bỏ qua cả trường hợp thiếu field lẫn `null`.",
				},
				{
					"id": "mgd_idx_3",
					"q": "TTL Index `expireAfterSeconds: 60` trên `otp_codes` vừa tạo xong. Vì sao ở giây thứ 75 sau khi tạo, query `findOne()` vẫn đôi khi thấy OTP chưa bị xoá?",
					"options": [
						"TTL monitor chỉ chạy mỗi 60 giây (có thể trễ thêm khi đĩa bận), nên khi đọc vẫn phải lọc `expiresAt > new Date()`",
						"TTL Index chỉ chạy trên Secondary; Primary chỉ xoá khi nhận lại oplog từ Secondary sau một chu kỳ đồng bộ",
						"`expireAfterSeconds` nhỏ hơn 3600 bị làm tròn lên thành 3600 giây nên OTP chỉ bị xoá sau tối thiểu một giờ",
						"TTL chỉ xét document khi `findOne()` chạm tới nó, nên OTP chưa được đọc sẽ không bị xoá đúng hạn",
					],
					"answer": 0,
					"explain": "TTL monitor thread thức dậy mỗi 60 giây một lần để quét và xoá. Nếu vừa lỡ nhịp hoặc disk đang bận, document hết hạn có thể tồn tại thêm 60s+.",
				},
				{
					"id": "mgd_idx_4",
					"q": "Collection `orders` không bật `$jsonSchema`. Một bug đẩy `'amount': '25000'` (string) thay vì `25000` (int). Khi chạy `$group: { _id: null, total: { $sum: '$amount' } }`, MongoDB xử lý thế nào?",
					"options": [
						"`$sum` âm thầm bỏ qua giá trị không phải số (string, null), doanh thu bị thiếu tiền mà không có lỗi nào",
						"MongoDB tự ép `'25000'` sang số `25000` ở runtime vì `$sum` dùng ép kiểu mềm giống JavaScript",
						"Pipeline ném `TypeError` ở document đầu tiên sai kiểu và dừng toàn bộ aggregation, không trả kết quả nào",
						"Document sai kiểu bị loại khỏi `$group` và MongoDB ghi cảnh báo vào log để dev kịp xử lý lại sau đó",
					],
					"answer": 0,
					"explain": "`$sum` trong Aggregation âm thầm bỏ qua mọi giá trị không phải số (string, null, object). Bật `$jsonSchema` validator ở tầng DB giúp chặn dữ liệu bẩn ngay lúc ghi.",
				},
			],
		},
		{
			"id": "drill_agg_lookup",
			"topic": "Aggregation & Search",
			"title": "Aggregation Pipeline & $lookup",
			"summary": "Thứ tự stage tối ưu ($match/$sort đầu), bẫy $unwind mảng lớn, $lookup index và 100MB stage limit.",
			"questions": [
				{
					"id": "mgd_agg_1",
					"q": "Pipeline nào tận dụng được B-Tree Index và giảm tối đa lượng RAM tiêu thụ giữa các stage?",
					"options": [
						"`$match -> $sort -> $limit -> $lookup -> $project`: lọc, sort, cắt top N bằng index rồi mới join và định hình output",
						"`$project -> $lookup -> $match -> $sort -> $limit`: cắt field và join sớm cho nhẹ, lọc bằng `$match` ở sau cùng",
						"`$unwind -> $match -> $group -> $sort`: bung mảng trước để mỗi phần tử được lọc độc lập bằng index của collection",
						"`$group -> $match -> $sort -> $limit`: gom nhóm trước cho ít document hơn, rồi lọc kết quả bằng index trên trường gom",
					],
					"answer": 0,
					"explain": "Đặt `$match` + `$sort` + `$limit` lên đầu để dùng Index lọc và cắt tập kết quả xuống chỉ còn N document trước khi thực hiện `$lookup` (join) đắt đỏ.",
				},
				{
					"id": "mgd_agg_2",
					"q": "Khi dùng `{ $lookup: { from: 'reviews', localField: '_id', foreignField: 'productId', as: 'reviews' } }` trên collection `reviews` 20 triệu doc, điều gì bắt buộc phải có để tránh sập DB?",
					"options": [
						"Index trên `reviews.productId` (`foreignField`); thiếu nó, mỗi document cha kích hoạt một lần COLLSCAN trên `reviews`",
						"Index `$text` trên `reviews._id` vì `localField` luôn được so khớp theo ngữ nghĩa văn bản chứ không phải so bằng",
						"`allowDiskUse: false` để `$lookup` buộc giữ toàn bộ kết quả join trong RAM, nhờ đó không bao giờ phải đọc đĩa",
						"Bật Sharding cho cả hai collection vì `$lookup` chỉ chạy được khi `from` và collection gốc cùng nằm trên cụm sharded",
					],
					"answer": 0,
					"explain": "`$lookup` thực chất chạy truy vấn sang collection đích cho từng document đầu vào; thiếu index ở `foreignField` biến phép join thành O(N * M) COLLSCAN.",
				},
				{
					"id": "mgd_agg_3",
					"q": "Một `$lookup` gom toàn bộ `reviews` của 1 sản phẩm hot (50.000 reviews) vào mảng `as: 'reviews'` bị crash. Nguyên nhân là gì?",
					"options": [
						"Document kết quả của `$lookup` (cha + mảng 50.000 reviews) vượt giới hạn 16MB BSON; dùng `$lookup` có `pipeline` kèm `$limit`",
						"`$lookup` chỉ cho phép `as` chứa tối đa 100 phần tử nên với 50.000 reviews stage này ném lỗi ngay khi chạy",
						"MongoDB cấm `$lookup` trên collection có hơn một triệu document trừ khi nó đã được shard theo `productId`",
						"WiredTiger không hỗ trợ lưu mảng lồng trong kết quả trung gian của Aggregation nên `$lookup` luôn cần `$unwind` kèm theo ngay sau đó",
					],
					"answer": 0,
					"explain": "Mọi document đi qua các stage Aggregation (trước khi `$unwind`) vẫn bị giới hạn 16MB BSON. Hãy dùng `$lookup` dạng `pipeline` có `$sort` + `$limit` bên trong để chỉ lấy top N.",
				},
				{
					"id": "mgd_agg_4",
					"q": "Sự khác biệt giữa `allowDiskUse: true` và tối ưu Index ESR khi gặp lỗi `Sort exceeded memory limit of 104857600 bytes`?",
					"options": [
						"`allowDiskUse: true` đổ sort ra đĩa (chậm, tốn IOPS, hợp report nền); index ESR loại bỏ hẳn bước sort trong RAM",
						"`allowDiskUse: true` nâng giới hạn RAM của WiredTiger lên gấp đôi nên sort nhanh ngang với sort dùng index ESR",
						"Hai cách cho p99 tương đương, nên API realtime cứ bật `allowDiskUse` cho gọn, đỡ phải tạo thêm index tốn RAM",
						"Index ESR không áp dụng cho Aggregation Pipeline, chỉ áp dụng cho `find()`; pipeline luôn phải dùng `allowDiskUse`",
					],
					"answer": 0,
					"explain": "API realtime phục vụ user tuyệt đối không chữa cháy bằng `allowDiskUse: true` vì Disk IOPS sẽ bão hòa khi có traffic đồng thời; phải sửa ESR Index ở `$match` + `$sort` đầu pipeline.",
				},
			],
		},
		{
			"id": "drill_shard_cdc",
			"topic": "Replication & Sharding",
			"title": "Sharding, Hot Shard & Change Streams / Outbox",
			"summary": "Monotonic hotspot, Scatter-Gather, Jumbo Chunk, reshardCollection (5.0+), Change Streams + Outbox.",
			"questions": [
				{
					"id": "mgd_shd_1",
					"q": "Cluster 8 shards dùng Ranged Shard Key `{ createdAt: 1 }` cho collection `events`. Vì sao Shard-8 luôn 100% CPU còn Shard 1–7 gần như rảnh?",
					"options": [
						"`createdAt` tăng đơn điệu nên mọi bản ghi mới rơi vào chunk cuối cùng nằm trên Shard-8 (Monotonic Hotspot)",
						"`mongos` chỉ giữ kết nối tới shard cuối cùng trong danh sách nên mọi lệnh ghi mới đều được route về Shard-8",
						"Replica Set của Shard-8 dùng `w: 'majority'` còn các shard khác dùng `w: 1`, nên CPU Shard-8 cao hơn hẳn",
						"Balancer không hỗ trợ khoá kiểu Date nên chunk không bao giờ được chia nhỏ ở bất kỳ shard nào",
					],
					"answer": 0,
					"explain": "Trong Ranged Sharding, giá trị tăng dần theo thời gian (`createdAt` hoặc `ObjectId`) luôn nằm ở range lớn nhất `[max, MaxKey)` trên 1 shard duy nhất -> dồn toàn bộ write vào 1 máy.",
				},
				{
					"id": "mgd_shd_2",
					"q": "Collection `orders` được shard theo `{ _id: 'hashed' }`. Khi API chạy `db.orders.find({ tenantId: 'T1', status: 'PAID' })`, `mongos` thực thi thế nào?",
					"options": [
						"Scatter-Gather: `mongos` gửi tới TẤT CẢ shard vì filter không chứa shard key `_id`, rồi gộp kết quả",
						"`mongos` dựa vào index `{ tenantId: 1 }` để đoán shard chứa `T1` rồi chỉ gửi query tới shard đó",
						"Query chỉ gửi tới Primary Shard của database vì đây là nơi lưu metadata về mọi chunk của collection",
						"MongoDB từ chối thực thi và trả lỗi vì query trên collection sharded bắt buộc phải chứa shard key",
					],
					"answer": 0,
					"explain": "Query thiếu Shard Key (hoặc thiếu prefix của Compound Shard Key) buộc `mongos` phải thực hiện Scatter-Gather lên toàn cụm, làm tăng tail latency khi scale số shard.",
				},
				{
					"id": "mgd_shd_3",
					"q": "Trong Compound Shard Key `{ tenantId: 1, _id: 'hashed' }`, trường `tenantId` có vai trò gì?",
					"options": [
						"`tenantId` giúp query có tenant được route đúng shard (targeted), còn `_id: 'hashed'` rải đều tải khi một tenant rất lớn",
						"`tenantId` ép toàn bộ dữ liệu của một tenant nằm trong đúng một chunk cố định, không bao giờ được tách hay di chuyển",
						"`tenantId` thay thế hoàn toàn nhu cầu đánh index riêng vì shard key tự động trở thành index cho mọi field khác",
						"`tenantId` bắt buộc cho Balancer vì phần hashed chỉ chạy được khi đứng sau một trường nhóm có kiểu chuỗi",
					],
					"answer": 0,
					"explain": "Compound Shard Key `{ tenantId: 1, _id: 'hashed' }` kết hợp được Targeted Query (khi lọc theo `tenantId`) và phân tán write đều nhờ phần đuôi hashed.",
				},
				{
					"id": "mgd_shd_4",
					"q": "Khi dùng Change Streams (`collection.watch()`) để đồng bộ đơn hàng sang Kafka, làm sao không bị mất sự kiện nếu service Consumer bị restart 2 phút?",
					"options": [
						"Lưu `resumeToken` của event đã xử lý xong và truyền `resumeAfter` khi `watch()` lại (oplog phải còn đủ dài)",
						"Dùng `skip()` theo số message đã đọc để bỏ qua phần đã xử lý khi mở lại cursor của Change Stream",
						"Bật `w: 0` ở Producer để event không phải chờ ack, nhờ đó consumer luôn kịp đọc hết khi bật lại",
						"Không cần làm gì vì MongoDB Server nhớ offset đọc của từng client theo `clientId` trong `system.sessions`",
					],
					"answer": 0,
					"explain": "MongoDB Server không lưu offset của client Change Streams. Client phải tự lưu `resumeToken` (và đảm bảo Oplog retention window đủ dài hơn thời gian downtime) để `resumeAfter` khi khởi động lại.",
				},
				{
					"id": "mgd_shd_5",
					"q": "Vì sao trong hệ thống tài chính cực kỳ chặt chẽ, đôi khi người ta vẫn kết hợp Outbox Pattern (ghi `outbox_events` trong cùng Multi-Doc Tx) thay vì chỉ `watch()` thẳng collection `orders`?",
					"options": [
						"Outbox giữ domain event bất biến, ghi cùng transaction với `orders`, tách hợp đồng sự kiện khỏi schema nội bộ",
						"Change Streams không chạy được trên Replica Set nên bắt buộc phải có collection trung gian để poll bằng cron",
						"Change Streams chỉ phát sự kiện `insert`, không phát `update` hay `delete`, nên đơn đổi trạng thái sẽ bị sót",
						"Outbox không cần Oplog kể cả khi đọc bằng Change Streams, nên consumer chết bao lâu cũng không mất resumeToken",
					],
					"answer": 0,
					"explain": "Ghi `outbox_events` trong cùng Transaction với `orders` rồi dùng Change Streams (hoặc CDC) đọc từ `outbox_events` giúp tách biệt domain event contract khỏi schema nội bộ và đảm bảo atomicity.",
				},
			],
		},
	],
	"quizzes": [
		{
			"id": "mgq1",
			"topic": "Index, ESR & Explain",
			"q": "Thứ tự các trường tối ưu trong Compound Index của MongoDB tuân theo quy tắc nào?",
			"options": [
				"ESR: Equality trước, rồi Sort, cuối cùng mới tới Range",
				"SER: Sort trước để index trả đúng thứ tự, rồi Equality, sau cùng Range",
				"RSE: Range trước để thu hẹp khoảng quét, rồi Sort, cuối cùng Equality",
				"Theo cardinality tăng dần: field ít giá trị khác nhau nhất đứng đầu index",
			],
			"answer": 0,
			"explain": "Equality thu hẹp tập lọc đầu tiên, Sort tận dụng thứ tự cây để không sort RAM, Range đặt cuối. Đặt Range trước Sort làm index mất thứ tự theo field sort; xếp theo cardinality không phản ánh cách query dùng index.",
		},
		{
			"id": "mgq2",
			"topic": "Schema Design & Modeling",
			"q": "Kích thước tối đa của một BSON document trong MongoDB là bao nhiêu?",
			"options": [
				"16 MB mỗi document; vượt thì dùng GridFS hoặc tách sang collection khác",
				"64 MB mỗi document ở bản 64-bit, còn 16 MB chỉ áp dụng cho bản 32-bit cũ",
				"Không có giới hạn cứng, chỉ bị chặn mềm khi document lớn hơn WiredTiger cache",
				"1 MB mỗi document, document lớn hơn bị tự cắt thành các chunk 255 KB như GridFS",
			],
			"answer": 0,
			"explain": "Giới hạn 16MB đảm bảo 1 document không chiếm quá nhiều RAM và băng thông mạng; file lớn hơn dùng GridFS hoặc tách collection. Chunk 255KB chỉ là cơ chế riêng của GridFS, không tự áp dụng cho document thường.",
		},
		{
			"id": "mgq3",
			"topic": "Replication & Sharding",
			"q": "Cài đặt nào bảo đảm dữ liệu đã ghi KHÔNG bị rollback nếu Primary sập ngay sau khi trả OK?",
			"options": [
				"`writeConcern: { w: 'majority' }`: chỉ trả OK khi đa số node voting đã ghi nhận",
				"`writeConcern: { w: 1, j: true }`: journal đã flush trên Primary nên sống sót mọi lần failover",
				"`readPreference: 'secondary'`: mọi lệnh ghi đi qua Secondary trước nên không thể bị rollback",
				"`readConcern: 'majority'`: đọc majority làm bản ghi vừa insert không còn bị rollback nữa",
			],
			"answer": 0,
			"explain": "w:'majority' chỉ trả thành công sau khi đa số node đã xác nhận. `j: true` chỉ đảm bảo journal trên Primary, vẫn rollback được; readConcern và readPreference điều khiển phía đọc, không đổi độ bền của lệnh ghi.",
		},
		{
			"id": "mgq4",
			"topic": "Replication & Sharding",
			"q": "Vì sao không nên chọn trường có giá trị lặp lại cao như `status` (chỉ có 3 giá trị) làm Shard Key?",
			"options": [
				"Cardinality thấp nên chunk không tách nhỏ được (Jumbo Chunk), dữ liệu lệch giữa các shard",
				"Shard key bắt buộc có unique index riêng, mà `status` lặp lại nhiều lần nên không tạo được",
				"Field kiểu chuỗi không băm được thành khoá số nên MongoDB từ chối shard theo `status`",
				"Mỗi giá trị `status` cần một oplog riêng nên oplog của từng shard phình to rất nhanh",
			],
			"answer": 0,
			"explain": "Shard Key cần cardinality cao và phân bố đều để balancer tách và chia đều chunk. Shard key không bắt buộc unique, chuỗi vẫn shard được (ranged hoặc hashed) và oplog không phụ thuộc số giá trị khoá.",
		},
		{
			"id": "mgq5",
			"topic": "Aggregation & Search",
			"q": "Trong Aggregation Pipeline, stage nào nên đặt lên đầu tiên để tận dụng Index?",
			"options": [
				"`$match` (và `$sort` ngay sau nếu cần) để lọc bằng index trước khi dữ liệu đi tiếp",
				"`$project` để cắt field sớm nhất làm index nhỏ lại và pipeline tự chọn index hợp lý",
				"`$group` để gom nhóm trước cho ít document hơn rồi `$match` lọc nhẹ hơn ở sau",
				"`$lookup` để join sớm giúp planner biết đủ thông tin chọn index cho các stage sau",
			],
			"answer": 0,
			"explain": "Chỉ $match và $sort ở đầu pipeline mới sử dụng được B-Tree Index của collection; $group hay $lookup đặt trước chỉ làm tăng số document phải xử lý.",
		},
		{
			"id": "mgq6",
			"topic": "Change Streams, Outbox & CDC",
			"q": "Để theo dõi thay đổi dữ liệu real-time trong MongoDB (tương tự CDC) mà không phải polling, dùng tính năng nào?",
			"options": [
				"Change Streams: `watch()` kèm `resumeToken`, nối lại được sau khi app restart",
				"Tailable cursor trên collection thường có TTL Index, lấy document mới theo `_id`",
				"Polling `find({ updatedAt: { $gt: last } })` mỗi giây với index trên `updatedAt`",
				"Đọc trực tiếp file journal WiredTiger trên đĩa của Primary để lấy thay đổi mới",
			],
			"answer": 0,
			"explain": "Change Streams đọc trực tiếp Oplog trên Replica Set và hỗ trợ resumeToken khi app khởi động lại. Tailable cursor chỉ dùng cho capped collection; polling vẫn là polling; file journal là định dạng nội bộ không có API ổn định.",
		},
		{
			"id": "mgq7",
			"topic": "Ops, TTL & Data Lifecycle",
			"q": "Khi ghi batch 5.000 document mà muốn nếu 1 document lỗi trùng key thì 4.999 document còn lại vẫn được ghi tiếp, dùng gì?",
			"options": [
				"`bulkWrite(ops, { ordered: false })`: lỗi một dòng không chặn các dòng còn lại",
				"`insertMany(docs, { ordered: true })`: mặc định vẫn ghi tiếp sau khi một dòng lỗi",
				"Multi-document transaction bọc cả 5.000 insert, các dòng hợp lệ vẫn commit khi dòng lỗi",
				"`writeConcern: { w: 0 }`: fire-and-forget nên driver tự bỏ qua dòng lỗi và ghi tiếp",
			],
			"answer": 0,
			"explain": "ordered: false cho phép MongoDB thực thi song song và không dừng toàn batch khi gặp lỗi cục bộ. ordered: true dừng ở lỗi đầu tiên; transaction thì abort cả batch; w:0 không báo lỗi nhưng không đổi hành vi dừng.",
		},
		{
			"id": "mgq8",
			"topic": "Index, ESR & Explain",
			"q": "Trong `explain('executionStats')`, dấu hiệu nào cho thấy Index đang hoạt động tối ưu nhất?",
			"options": [
				"Stage `IXSCAN` và `totalDocsExamined` xấp xỉ `nReturned` (hoặc bằng 0 nếu Covered Query)",
				"Stage `COLLSCAN`, vì quét tuần tự cả collection luôn nhanh hơn nhảy ngẫu nhiên theo index",
				"`totalDocsExamined` gấp khoảng 1000 lần `nReturned` nhưng `executionTimeMillis` thấp trên máy dev",
				"Có stage `SORT` ở cuối cây thực thi, vì nó chứng tỏ kết quả đã được sắp xếp đúng yêu cầu",
			],
			"answer": 0,
			"explain": "1:1 nghĩa là mỗi document đọc từ đĩa đều là kết quả trả về; = 0 nghĩa là Covered Query hoàn toàn từ Index. Thời gian nhanh trên máy dev với dữ liệu ít không chứng minh index tốt; stage SORT chặn trên RAM là dấu hiệu xấu.",
		},
		{
			"id": "mgq9",
			"topic": "Schema Design & Modeling",
			"q": "Cần lưu 60 điểm đo cảm biến mỗi phút của 10.000 thiết bị mà không để index phình ra. Pattern nào hợp lý nhất?",
			"options": [
				"Bucket Pattern: gom nhiều điểm đo của một thiết bị trong một khoảng thời gian vào 1 document (hoặc Time-Series Collection từ 5.0)",
				"Một document cho mỗi điểm đo với index `{ deviceId: 1, ts: 1 }`, vì index trên từng điểm đo nhỏ gọn hơn mọi cách gom nhóm khác và truy vấn theo khoảng thời gian luôn nhanh",
				"Một document cho mỗi thiết bị với mảng `readings` được `$push` mãi, vì đọc một thiết bị chỉ tốn một lần seek",
				"Băm `deviceId` thành `_id` rồi upsert từng điểm đo để mỗi lần ghi đều đè lên cùng một document duy nhất",
			],
			"answer": 0,
			"explain": "Bucket gom nhiều điểm đo vào một document nên số index entry giảm mạnh, mà mảng vẫn bị giới hạn theo khung thời gian. Mảng tăng vô hạn chạm 16MB; một document mỗi điểm đo tạo hàng tỷ index entry; upsert đè sẽ mất dữ liệu lịch sử.",
		},
		{
			"id": "mgq10",
			"topic": "Schema Design & Modeling",
			"q": "Order lưu `items[].name` và `unitPrice` tại thời điểm mua thay vì chỉ `productId`. Đây là kỹ thuật gì và lý do chính là gì?",
			"options": [
				"Extended Reference/snapshot: hoá đơn giữ đúng giá lúc mua dù sản phẩm đổi giá, đỡ phải `$lookup`",
				"Polymorphic Pattern: các item của đơn có hình dạng khác nhau nên phải lưu đủ field của từng loại sản phẩm",
				"Outlier Pattern: tách đơn có quá nhiều item sang document tràn để document chính không vượt 16MB",
				"Computed Pattern: tính sẵn tổng tiền từng dòng khi ghi để `$sum` lúc đọc không phải tính lại mỗi lần",
			],
			"answer": 0,
			"explain": "Snapshot tên và giá lúc mua vừa giữ đúng dữ liệu lịch sử vừa tránh $lookup khi xem đơn (Extended Reference). Polymorphic nói về nhiều hình dạng trong 1 collection, Outlier xử lý ngoại lệ về kích thước, Computed lưu giá trị tính sẵn.",
		},
		{
			"id": "mgq11",
			"topic": "Index, ESR & Explain",
			"q": "Nghi ngờ một index 40GB không còn query nào dùng. Cách an toàn nhất để quyết định bỏ nó là gì?",
			"options": [
				"Xem `$indexStats` (`accesses.ops`), rồi `hideIndex()` (4.4+) một thời gian; nếu không có regression mới drop",
				"Drop ngay vào giờ thấp điểm, nếu query chậm thì tạo lại vì build index luôn xong trong vài giây",
				"Đổi tên index bằng lệnh `renameIndex` thêm hậu tố `_old` để planner bỏ qua nó rồi theo dõi một tuần",
				"Đặt `expireAfterSeconds` rất lớn lên index để MongoDB tự drop nếu không ai dùng trong thời hạn đó",
			],
			"answer": 0,
			"explain": "hideIndex làm planner bỏ qua index nhưng index vẫn được cập nhật khi ghi, nên có thể unhide tức thì nếu hiệu năng tụt (index lớn build lại có thể rất lâu). Không có lệnh renameIndex và expireAfterSeconds chỉ dành cho TTL trên dữ liệu.",
		},
		{
			"id": "mgq12",
			"topic": "Aggregation & Search",
			"q": "Cần lấy 5 review mới nhất cho mỗi sản phẩm trong pipeline. Cách dùng `$lookup` nào đúng và an toàn với sản phẩm có 50.000 review?",
			"options": [
				"`$lookup` dạng `let` + `pipeline`: bên trong `$match` theo `productId`, `$sort` giảm dần theo `createdAt`, `$limit: 5`",
				"`$lookup` dạng `localField`/`foreignField` rồi cắt mảng bằng `$slice: ['$reviews', 5]` ở stage `$project` phía sau, cách này tận dụng index trên `productId`",
				"`$unwind` collection reviews, `$group` theo `productId` với `$push` rồi `$limit: 5` ở cuối toàn bộ pipeline",
				"`$facet` hai nhánh sản phẩm và reviews rồi ghép lại ở app vì `$lookup` không giới hạn được số dòng trả về",
			],
			"answer": 0,
			"explain": "`$lookup` có `pipeline` cho phép `$sort` + `$limit` ngay trong nhánh join nên mỗi sản phẩm chỉ kéo 5 review. Cách `$slice` vẫn gom hết 50.000 review vào mảng trước, có nguy cơ vượt 16MB; `$unwind`+`$group` nhân bản dữ liệu.",
		},
		{
			"id": "mgq13",
			"topic": "Aggregation & Search",
			"q": "Phân trang cursor với `.sort({ createdAt: -1 })` nhưng nhiều bản ghi trùng `createdAt`. Cách nào không bị mất hoặc lặp dòng giữa các trang?",
			"options": [
				"Sort `{ createdAt: -1, _id: -1 }` rồi lọc trang kế bằng `$or`: `createdAt < c` hoặc (`createdAt == c` và `_id < lastId`)",
				"Chỉ lọc `createdAt < lastCreatedAt`, vì thời điểm trùng nhau rất hiếm và bản ghi bị bỏ sót sẽ xuất hiện ở trang sau; cách này đơn giản nhất và dùng tốt index `{ createdAt: -1 }`",
				"Dùng `skip(pageSize * page)` với `sort({ createdAt: -1 })`, vì sort luôn ổn định giữa các lần gọi nên không lặp dòng",
				"Dùng `hint` ép index `{ createdAt: 1 }` để MongoDB đảm bảo thứ tự giữa các bản ghi trùng thời điểm luôn cố định",
			],
			"answer": 0,
			"explain": "Sort chỉ theo field không duy nhất thì thứ tự giữa các bản ghi trùng giá trị là không xác định; thêm `_id` làm tie-breaker rồi lọc bằng điều kiện kép mới đảm bảo keyset đúng. `skip` vừa chậm vừa không sửa được thứ tự không ổn định.",
		},
		{
			"id": "mgq14",
			"topic": "Atomic Update & Concurrency",
			"q": "Nhiều worker cùng poll collection `jobs` để nhận job `READY`. Cách nào đảm bảo hai worker không nhận cùng một job?",
			"options": [
				"`findOneAndUpdate({ status: 'READY' }, { $set: { status: 'RUNNING', workerId } }, { sort: { createdAt: 1 } })`, claim nguyên tử",
				"`find({ status: 'READY' }).limit(1)` rồi `updateOne({ _id }, { $set: { status: 'RUNNING' } })`, vì `_id` là duy nhất nên không ai trùng",
				"Mỗi worker `find` job READY theo `sort({ _id: 1 })`, rồi ngủ ngẫu nhiên 0 đến 100ms trước khi `updateOne` để giảm khả năng trùng",
				"Đặt `readConcern: 'majority'` khi `find` job READY để mọi worker thấy cùng một trạng thái đầu hàng đợi, sau đó mới update",
			],
			"answer": 0,
			"explain": "Tìm và đổi trạng thái trong một lệnh trên 1 document là atomic, nên chỉ một worker thắng. Tách find rồi update tạo cửa sổ race (cả hai cùng thấy READY); ngủ ngẫu nhiên chỉ giảm xác suất; readConcern không tạo khoá nào.",
		},
		{
			"id": "mgq15",
			"topic": "Atomic Update & Concurrency",
			"q": "Cần giảm `balance` và đặt `status = 'LOW'` nếu số dư mới < 100, trong 1 lệnh atomic dựa trên giá trị hiện tại. Dùng gì?",
			"options": [
				"Update dạng aggregation pipeline (4.2+): `updateOne({ _id }, [{ $set: { balance: { $subtract: ['$balance', n] } } }, { $set: { status: ... } }])`",
				"`$inc` cho `balance` kèm `$set: { status: 'LOW' }` trong cùng operator document, rồi app đọc lại và sửa `status` nếu số dư hoá ra đủ lớn so với ngưỡng",
				"Hai lệnh `updateOne` liên tiếp trong cùng `session` không transaction, MongoDB gộp chúng thành một thao tác atomic theo session",
				"`$where` với hàm JavaScript chạy phía server để đọc `balance` cũ rồi gán `status`, vì `$where` hỗ trợ cả đọc lẫn ghi",
			],
			"answer": 0,
			"explain": "Từ 4.2, update nhận pipeline nên tham chiếu được field hiện tại ($balance) và dùng $cond trong cùng 1 thao tác atomic. Operator document không tính điều kiện theo giá trị mới; hai lệnh riêng không atomic; $where chỉ dùng trong query.",
		},
		{
			"id": "mgq16",
			"topic": "Atomic Update & Concurrency",
			"q": "Cần đổi `qty` của đúng phần tử có `sku: 'A'` trong mảng `items` của một order mà không phải đọc document về app. Lệnh nào đúng?",
			"options": [
				"`updateOne({ _id, 'items.sku': 'A' }, { $set: { 'items.$.qty': 5 } })`, toán tử `$` trỏ phần tử khớp filter",
				"`updateOne({ _id }, { $set: { 'items.qty': 5 } })`, MongoDB tự áp dụng cho phần tử khớp `sku` gần nhất trong mảng",
				"`findOne` lấy order, sửa `items` bằng `Array.find` ở app rồi `replaceOne` kèm điều kiện `version` để chống ghi đè",
				"`updateOne({ _id }, { $push: { items: { sku: 'A', qty: 5 } } })`, `$push` thay thế phần tử cùng `sku` nếu đã có",
			],
			"answer": 0,
			"explain": "Positional operator `$` (hoặc `arrayFilters` với `$[x]`) cập nhật đúng phần tử khớp ngay tại server trong 1 thao tác atomic. `$set` vào `items.qty` không có chỉ số sẽ lỗi/không như mong muốn; `$push` luôn thêm phần tử mới.",
		},
		{
			"id": "mgq17",
			"topic": "Transaction & Consistency",
			"q": "Multi-document transaction chạm nhiều shard trong sharded cluster được hỗ trợ từ phiên bản nào, và hệ quả chính là gì?",
			"options": [
				"Từ 4.2 (replica set từ 4.0); chạm nhiều shard cần phối hợp commit giữa các shard nên tốn thêm độ trễ",
				"Từ 4.0 cho cả replica set lẫn sharded cluster, transaction nhiều shard chỉ ghi vào oplog của Primary Shard",
				"Chỉ có trên Atlas; bản Community tự host chỉ có atomic cho từng document, không có transaction nào",
				"Từ 3.6 trên standalone, sharded cluster dùng mongos làm coordinator và không cần Replica Set cho từng shard",
			],
			"answer": 0,
			"explain": "Transaction trên replica set có từ 4.0, trên sharded cluster từ 4.2; nó yêu cầu replica set cho từng shard và việc commit xuyên shard tốn thêm một vòng phối hợp. Không bị giới hạn ở Atlas và không chạy trên standalone.",
		},
		{
			"id": "mgq18",
			"topic": "Transaction & Consistency",
			"q": "Trong một transaction, `readConcern` và `writeConcern` nên được đặt ở đâu?",
			"options": [
				"Ở mức transaction (options của `startTransaction`/`withTransaction`); commit cần `w: 'majority'` để không bị rollback",
				"Riêng từng lệnh trong transaction, mỗi `updateOne` có thể dùng `w` khác nhau để đánh đổi giữa tốc độ và độ bền của từng bước ghi riêng lẻ",
				"Transaction luôn dùng `readConcern: 'available'` và `w: 0` nên không cần cấu hình, driver bỏ qua mọi tuỳ chọn",
				"Chỉ cần đặt ở mức collection bằng `collMod`, mọi transaction chạm collection đó tự kế thừa cấu hình",
			],
			"answer": 0,
			"explain": "Concern đặt ở mức transaction, các lệnh bên trong không tự đặt riêng. Commit với w:'majority' đảm bảo dữ liệu không bị rollback khi failover; không có chế độ 'available' hay w:0 mặc định cho transaction.",
		},
		{
			"id": "mgq19",
			"topic": "Transaction & Consistency",
			"q": "Sau khi gọi `commitTransaction()` app nhận `UnknownTransactionCommitResult` do mạng chập chờn. Nên xử lý thế nào?",
			"options": [
				"Retry chính lệnh `commitTransaction` (commit có tính idempotent), không chạy lại toàn bộ thân transaction",
				"Chạy lại toàn bộ thân transaction từ `startTransaction` vì chưa chắc commit trước đó đã được ghi nhận",
				"Coi như commit thất bại, abort và báo lỗi cho người dùng vì kết quả không xác định thì không thể tiếp tục",
				"Đổi sang `w: 1` rồi commit lại để tránh timeout chờ majority khi mạng chập chờn lần nữa",
			],
			"answer": 0,
			"explain": "Với UnknownTransactionCommitResult chỉ cần retry commit; chạy lại thân transaction có nguy cơ làm nghiệp vụ hai lần nếu commit trước đó thật ra đã thành công. Với TransientTransactionError thì mới retry toàn bộ transaction.",
		},
		{
			"id": "mgq20",
			"topic": "Replication & Sharding",
			"q": "Replica set gồm Primary, 1 Secondary và 1 Arbiter (PSA); node Secondary chết. Điều gì xảy ra với lệnh ghi `w: 'majority'`?",
			"options": [
				"Ghi chờ tới timeout vì Arbiter không giữ dữ liệu để xác nhận; majority commit point đứng yên gây áp lực cache",
				"Vẫn thành công vì Arbiter được tính là một phiếu xác nhận ghi, nên cụm chạy bình thường như lúc đủ ba node",
				"Primary tự hạ xuống Secondary ngay vì mất đa số node mang dữ liệu, mọi lệnh ghi đều bị từ chối `NotWritablePrimary`",
				"Arbiter tự chuyển thành data-bearing node và đồng bộ lại toàn bộ dataset trong vài giây để thay thế node chết",
			],
			"answer": 0,
			"explain": "Primary vẫn giữ quyền vì còn 2/3 phiếu (Primary + Arbiter), nhưng w:'majority' cần xác nhận từ node có dữ liệu nên bị treo và majority commit point không tiến, gây áp lực cache. Vì vậy PSA không khuyến nghị cho workload cần majority; Arbiter không bao giờ tự thành data node.",
		},
		{
			"id": "mgq21",
			"topic": "Change Streams, Outbox & CDC",
			"q": "Change stream mở với `fullDocument: 'updateLookup'`. Trường `fullDocument` của event update chứa gì?",
			"options": [
				"Document hiện tại tại thời điểm lookup, có thể đã mới hơn thay đổi của event nếu có update xen giữa",
				"Đúng bản document ngay sau update của event đó, bất biến dù có update tiếp theo xen giữa lúc đọc",
				"Document trước khi update (pre-image), không cần bật cấu hình nào ở phía collection",
				"Chỉ các field đã đổi cùng mảng lồng chứa chúng, vì change stream không bao giờ lưu document đầy đủ",
			],
			"answer": 0,
			"explain": "updateLookup thực hiện một lần đọc riêng nên là trạng thái hiện tại chứ không phải ảnh ngay sau event (null nếu document đã bị xoá). Muốn pre/post-image chính xác phải bật changeStreamPreAndPostImages (6.0+).",
		},
		{
			"id": "mgq22",
			"topic": "Change Streams, Outbox & CDC",
			"q": "Cần event delete mang theo nội dung document vừa xoá để ghi audit. Cách đúng là gì?",
			"options": [
				"Từ 6.0 bật `changeStreamPreAndPostImages: { enabled: true }` bằng `collMod`, rồi `watch` với `fullDocumentBeforeChange: 'required'`",
				"Dùng `fullDocument: 'updateLookup'`: event delete luôn kèm document vừa xoá trong trường `fullDocument` của event, nhờ cơ chế lookup trước khi xoá khỏi collection",
				"Bật `oplogMinRetentionHours` để event delete giữ nguyên document gốc trong oplog theo khoảng thời gian đã đặt",
				"Mở `$changeStream` với `showExpandedEvents: true` để event delete tự đính kèm toàn bộ nội dung trước khi xoá",
			],
			"answer": 0,
			"explain": "Event delete mặc định chỉ có documentKey. Pre-image phải bật bằng collMod (6.0+) rồi yêu cầu qua fullDocumentBeforeChange. updateLookup không áp dụng cho delete; oplogMinRetentionHours chỉ điều khiển thời gian giữ oplog; showExpandedEvents dành cho sự kiện DDL.",
		},
		{
			"id": "mgq23",
			"topic": "Ops, TTL & Data Lifecycle",
			"q": "Collection log 1 tỷ document chia theo tháng, cần bỏ dữ liệu cũ hơn 90 ngày với ít I/O nhất. Cách nào rẻ nhất?",
			"options": [
				"Tách collection theo tháng rồi `drop()` collection cũ, xoá file dữ liệu thay vì xoá từng document và cập nhật mọi index",
				"`deleteMany({ ts: { $lt: cutoff } })` mỗi đêm, vì xoá hàng loạt một lần luôn rẻ hơn xoá rải rác theo đợt của TTL",
				"TTL Index đúng 90 ngày, vì TTL xoá thẳng ở tầng file, không ghi oplog hay cập nhật các index còn lại",
				"`updateMany` đặt cờ `deleted: true` rồi để WiredTiger tự thu hồi dung lượng ở checkpoint kế tiếp",
			],
			"answer": 0,
			"explain": "drop collection là thao tác metadata/file nên rẻ hơn rất nhiều so với xoá từng document. TTL và deleteMany đều xoá từng document, cập nhật mọi index và ghi oplog; cờ deleted không giải phóng dung lượng.",
		},
		{
			"id": "mgq24",
			"topic": "Ops, TTL & Data Lifecycle",
			"q": "Một query nặng đang làm treo cụm. Cách tìm và dừng nó đúng cách là gì?",
			"options": [
				"`db.currentOp({ secs_running: { $gt: 5 } })` lấy `opid` rồi `db.killOp(opid)`; lần sau đặt `maxTimeMS` cho query",
				"`db.serverStatus().connections` để xem câu lệnh đang chạy, rồi `db.killAllSessions()` cho tới khi hết tải",
				"Mở `system.profile`: nó liệt kê query đang chạy hiện tại và `db.system.profile.remove()` sẽ dừng chúng",
				"Restart `mongod` trên Primary vì chỉ restart mới giải phóng được cursor và lock của query đang chạy dở",
			],
			"answer": 0,
			"explain": "currentOp liệt kê thao tác đang chạy kèm opid; killOp dừng đúng thao tác đó, còn maxTimeMS chặn từ gốc. serverStatus chỉ cho số liệu tổng; system.profile là nhật ký query đã chạy chứ không phải danh sách đang chạy; restart là biện pháp thái quá.",
		},
	],
	"interviews": [
		{
			"id": "iv_embed_vs_ref",
			"topic": "Schema Design & Modeling",
			"q": "Thiết kế schema e-commerce: Product có hàng nghìn Review, Order có 1-20 món và giá sản phẩm đổi theo thời gian. Khi nào bạn embed, khi nào reference? Giải thích và nêu pattern bạn dùng.",
			"rubric": [
				("Embed khi con ít, có giới hạn và luôn đọc cùng cha", ["embed", "embedded", "nhúng vào", "đọc cùng", "one-to-few"]),
				("Reference khi mảng tăng vô hạn, vượt 16MB hoặc con cập nhật độc lập", ["reference", "tham chiếu", "unbounded", "tăng vô hạn", "16mb", "cập nhật độc lập"]),
				("Pattern cụ thể: Subset / Extended Reference / Bucket", ["subset", "extended reference", "bucket", "snapshot", "outlier", "computed pattern"]),
				("Index cho phía reference và chi phí $lookup/working set", ["$lookup", "index", "productid", "createdat", "working set", "join"]),
			],
			"model_answer": "Tôi embed khi dữ liệu con ít, có giới hạn và luôn đọc cùng cha, ví dụ Order với 1 đến 20 item, kèm snapshot tên và giá lúc mua (Extended Reference) để hoá đơn không đổi khi giá gốc đổi. Với Product và hàng nghìn Review tôi dùng reference: collection reviews có index (productId, createdAt), còn trên Product chỉ nhúng 5 review mới nhất cùng avgRating (Subset Pattern) để giữ document nhỏ và working set vừa cache. Lý do là mảng tăng vô hạn sẽ chạm 16MB, document phình ra khiến mỗi lần đọc phải nạp cả cục và nhiều writer tranh chấp cùng một document. Trade-off là phải duy trì bản sao (avgRating, review mới nhất) bằng cập nhật hoặc job nền, và $lookup chỉ dùng cho báo cáo ít chạy.",
		},
		{
			"id": "iv_esr",
			"topic": "Index, ESR & Explain",
			"q": "API liệt kê đơn hàng lọc theo tenantId + status, khoảng amount và sort theo createdAt giảm dần chạy chậm, thỉnh thoảng báo 'Sort exceeded memory limit'. Bạn điều tra và sửa thế nào?",
			"rubric": [
				("Chẩn đoán bằng explain executionStats", ["explain", "executionstats", "totaldocsexamined", "totalkeysexamined", "nreturned", "collscan"]),
				("Thiết kế index đúng thứ tự ESR", ["esr", "equality", "range", "compound index", "thứ tự"]),
				("Giải thích vì sao sort trong bộ nhớ vỡ giới hạn 100MB", ["100mb", "104857600", "in-memory sort", "sort exceeded", "blocking sort", "allowdiskuse"]),
				("Triển khai an toàn và kiểm chứng sau khi sửa", ["hideindex", "hidden index", "hint", "explain lại", "profiler", "maxtimems", "rolling"]),
			],
			"model_answer": "Trước hết tôi chạy explain('executionStats') để xem stage (COLLSCAN hay IXSCAN), tỷ lệ totalDocsExamined so với nReturned và có stage SORT chặn trong bộ nhớ không. Lỗi 100MB xuất hiện vì index đang để Range (amount) trước Sort (createdAt) nên index không giữ thứ tự sort, MongoDB phải đọc hết tập Range vào bộ nhớ để sort. Tôi tạo compound index theo ESR: (tenantId, status, createdAt, amount), Equality trước, Sort giữa, Range cuối, rồi explain lại để thấy SORT biến mất và docsExamined gần nReturned. allowDiskUse chỉ là chữa cháy cho báo cáo nền vì nó đẩy sort ra đĩa. Về triển khai, tạo index vào giờ thấp điểm, theo dõi p99 bằng profiler và chỉ drop index cũ sau khi hideIndex một thời gian mà không có regression.",
		},
		{
			"id": "iv_schema_migration",
			"topic": "Schema Design & Modeling",
			"q": "Làm sao tiến hoá schema (schema migration) cho collection 50 triệu document trên MongoDB mà không downtime?",
			"rubric": [
				("Gắn schemaVersion trên document", ["schemaversion", "schema version", "version field", "phiên bản schema"]),
				("Code đọc tương thích hai phiên bản, lazy migration", ["lazy migration", "lazy", "backward compatible", "tương thích ngược", "dual-read", "dual read"]),
				("Backfill theo batch có throttle", ["backfill", "batch", "throttle", "bulkwrite", "rate limit", "giới hạn tốc độ"]),
				("Rollback và đo tiến độ trước khi bỏ code cũ", ["rollback", "feature flag", "đo tiến độ", "count", "validator", "jsonschema"]),
			],
			"model_answer": "Tôi thêm trường `schemaVersion` vào document. Code mới đọc hiểu được cả v1 lẫn v2 (lazy migration: đọc v1 thì convert sang v2 và ghi lại dần), có feature flag để rollback. Song song chạy job backfill nền theo batch nhỏ với bulkWrite và throttle để không làm tràn WiredTiger cache hay đẩy p99 production lên. Tôi đo tiến độ bằng count các document còn schemaVersion cũ, và chỉ gỡ code đọc v1 khi số này bằng 0. Sau cùng mới bật $jsonSchema validator ở mức moderate rồi strict, để chặn dữ liệu sai phiên bản mới phát sinh.",
		},
		{
			"id": "iv_agg_report",
			"topic": "Aggregation & Search",
			"q": "Dashboard doanh thu theo ngày và tenant chạy `$lookup` rồi `$group` trên 200 triệu đơn, mất 40 giây và làm chậm API chính. Bạn tối ưu thế nào?",
			"rubric": [
				("Đưa $match/$sort lên đầu để dùng index và cắt dữ liệu sớm", ["$match", "ixscan", "$project", "explain", "đầu pipeline", "index"]),
				("Tránh $lookup đắt: denormalize / Extended Reference", ["$lookup", "foreignfield", "extended reference", "denormalize", "computed pattern", "nhúng sẵn"]),
				("Pre-aggregate / materialized view bằng $merge hoặc $out", ["$merge", "$out", "materialized", "pre-aggregate", "pre-aggregation", "summary collection"]),
				("Cách ly tải: secondary, allowDiskUse, maxTimeMS", ["secondary", "readpreference", "allowdiskuse", "maxtimems", "analytics node", "tách tải"]),
			],
			"model_answer": "Đầu tiên tôi xem explain của pipeline: $match phải nằm đầu và dùng index (tenantId, createdAt) để chỉ quét khoảng thời gian cần, rồi $project cắt field thừa trước khi đi tiếp. $lookup trên hàng trăm triệu document rất đắt nên tôi bỏ nó bằng cách lưu sẵn field hay dùng vào đơn (Extended Reference). Với dashboard, cách tốt nhất là pre-aggregate: một job nền gom doanh thu theo ngày và tenant rồi ghi bằng $merge vào summary collection, dashboard chỉ đọc collection nhỏ này. Phần báo cáo nặng còn lại chạy trên Secondary hoặc node analytics với readPreference riêng, đặt maxTimeMS và dùng allowDiskUse chỉ cho job nền, để tải báo cáo không ảnh hưởng API chính.",
		},
		{
			"id": "iv_oversell",
			"topic": "Atomic Update & Concurrency",
			"q": "Flash sale 1.000 request/giây tranh 50 sản phẩm tồn kho. Bạn thiết kế trừ kho trên MongoDB thế nào để không oversell, và khi một SKU quá nóng thì làm gì?",
			"rubric": [
				("Atomic conditional update trên 1 document", ["findoneandupdate", "$inc", "$gte", "atomic", "conditional update", "modifiedcount"]),
				("Hiểu lỗi read-modify-write gây lost update", ["lost update", "race condition", "read-modify-write", "oversell", "findone", "replaceone"]),
				("Optimistic concurrency với version khi logic phức tạp", ["optimistic", "version", "occ", "matchedcount", "retry", "compare-and-set"]),
				("Xử lý hot document: chia counter, queue, reservation", ["hot document", "sharded counter", "chia counter", "reservation", "queue", "pre-allocate"]),
			],
			"model_answer": "Tôi không đọc rồi ghi đè ở app vì hai request cùng đọc qty 1 rồi cùng ghi 0 sẽ gây lost update và oversell. Thay vào đó dùng findOneAndUpdate({ _id: sku, qty: { $gte: n } }, { $inc: { qty: -n } }), thao tác trên một document là atomic nên chỉ request nào thấy đủ hàng mới thành công; nếu trả null thì báo hết hàng, không cần transaction. Khi logic phải tính ở app thì dùng optimistic concurrency với trường version trong filter và kiểm tra matchedCount để retry. Nếu một SKU nóng đến mức chính document đó thành nút thắt, tôi chia tồn kho thành nhiều counter con (sharded counter) hoặc đưa yêu cầu qua queue và pre-allocate reservation theo lô, đổi lại phải xử lý việc hoàn trả khi reservation hết hạn.",
		},
		{
			"id": "iv_tx_design",
			"topic": "Transaction & Consistency",
			"q": "Chuyển tiền giữa hai ví và ghi một dòng sổ cái trên MongoDB: bạn dùng transaction thế nào, xử lý lỗi và giới hạn ra sao? Khi nào bạn không dùng transaction?",
			"rubric": [
				("Multi-doc transaction: Snapshot Isolation, cần replica set", ["snapshot isolation", "replica set", "withtransaction", "startsession", "session", "acid"]),
				("Xử lý lỗi: TransientTransactionError và retry", ["transienttransactionerror", "writeconflict", "unknowntransactioncommitresult", "retry", "backoff", "withtransaction"]),
				("Giữ transaction ngắn, thứ tự cố định, giới hạn 60 giây", ["60 giây", "transactionlifetimelimitseconds", "deterministic", "sắp xếp", "thứ tự cố định", "sort id"]),
				("Phương án thay thế: 1 document atomic, outbox, idempotency, saga", ["single document", "1 document", "outbox", "idempotency", "saga", "idempotent"]),
			],
			"model_answer": "Tôi dùng session.withTransaction để driver tự retry khi gặp TransientTransactionError (ví dụ WriteConflict do Snapshot Isolation) và UnknownTransactionCommitResult, với writeConcern majority. Trong transaction tôi cập nhật hai ví theo thứ tự _id cố định (sort id tăng dần) để giảm xung đột, giữ transaction ngắn vì mặc định có giới hạn 60 giây và transaction dài giữ snapshot làm phình cache. Callback có thể chạy lại nên phải idempotent. Nếu có thể tôi tránh transaction bằng cách gom dữ liệu cần atomic vào một document, vì ghi một document vốn đã atomic. Khi liên quan dịch vụ khác, tôi dùng outbox cùng saga thay vì cố kéo transaction qua nhiều hệ thống.",
		},
		{
			"id": "iv_failover",
			"topic": "Replication & Sharding",
			"q": "Replica set 3 node mất Primary lúc cao điểm. Bạn đảm bảo không mất đơn đã báo thành công như thế nào, và điều gì xảy ra với dữ liệu chưa nhân bản?",
			"rubric": [
				("Election và quorum", ["election", "quorum", "đa số", "voting", "priority", "electiontimeoutmillis"]),
				("Write concern majority và cơ chế rollback", ["majority", "rollback", "write concern", "writeconcern", "oplog", "j: true"]),
				("Read concern, retryable writes và idempotency phía client", ["readconcern", "retryable writes", "retrywrites", "causal consistency", "idempotent", "linearizable"]),
				("Vận hành: oplog window, replication lag, giám sát", ["oplog window", "replication lag", "replsetgetstatus", "heartbeat", "alert", "arbiter"]),
			],
			"model_answer": "Khi Primary mất, các node còn lại bầu cử (election) và cần đa số phiếu voting; với 3 node thì 2 node còn lại đủ quorum, mặc định mất khoảng 10 giây chờ hết electionTimeoutMillis. Dữ liệu chỉ ghi với w:1 và chưa kịp sang đa số sẽ bị rollback khi node cũ quay lại, nên với đơn hàng tôi dùng writeConcern w:'majority' (kèm j:true khi cần), bật retryable writes để driver tự thử lại một lần và thiết kế thao tác idempotent. Phía đọc dùng readConcern majority hoặc causal consistency session khi đọc secondary. Về vận hành tôi theo dõi replication lag, oplog window và trạng thái bằng rs.status, đặt alert khi lag tăng, và không dùng Arbiter nếu cần w:majority ổn định.",
		},
		{
			"id": "iv_shardkey",
			"topic": "Replication & Sharding",
			"q": "Collection events có 5 tỷ document, ghi 20k/s, query thường theo tenantId cộng khoảng thời gian. Bạn chọn shard key thế nào, kiểm chứng ra sao, và nếu đã chọn sai thì làm gì?",
			"rubric": [
				("Tiêu chí shard key: cardinality, frequency, không đơn điệu", ["cardinality", "frequency", "monotonic", "hotspot", "tăng đơn điệu", "jumbo"]),
				("Đề xuất cụ thể: compound có tenantId và hashed/hậu tố mịn", ["tenantid", "hashed", "compound shard key", "compound", "zone", "hậu tố"]),
				("Targeted query hay scatter-gather", ["targeted", "scatter-gather", "scatter gather", "mongos", "shard key prefix", "broadcast"]),
				("Sửa khi chọn sai: reshardCollection / refineCollectionShardKey", ["reshardcollection", "refinecollectionshardkey", "resharding", "reshard", "balancer", "chunk"]),
			],
			"model_answer": "Tôi cân nhắc ba tiêu chí: cardinality cao, phân bố ghi đều (frequency) và không đơn điệu để tránh hotspot. Vì query thường theo tenantId nên tôi chọn compound shard key { tenantId: 1, _id: 'hashed' }: query có tenantId được mongos route đúng shard (targeted), còn phần hashed rải ghi đều ngay cả khi một tenant rất lớn. Tôi kiểm chứng bằng cách chạy thử với dữ liệu thật, xem explain có SINGLE_SHARD hay scatter-gather và theo dõi phân bố chunk giữa các shard. Nếu đã chọn sai, từ 5.0 có reshardCollection để đổi shard key trực tuyến (tốn tài nguyên nên phải lên kế hoạch), hoặc refineCollectionShardKey từ 4.4 để thêm hậu tố cho shard key hiện tại.",
		},
		{
			"id": "iv_cdc",
			"topic": "Change Streams, Outbox & CDC",
			"q": "Thiết kế đồng bộ đơn hàng từ MongoDB sang Elasticsearch/Kafka sao cho không mất sự kiện, chịu được consumer chết vài giờ và xử lý được sự kiện trùng.",
			"rubric": [
				("Change Streams và resumeToken", ["change stream", "change streams", "resumetoken", "resumeafter", "startafter", "watch"]),
				("Oplog retention window và lỗi ChangeStreamHistoryLost", ["oplog", "retention", "changestreamhistorylost", "oplogminretentionhours", "replsetresizeoplog", "window"]),
				("Outbox khi cần atomic với nghiệp vụ", ["outbox", "transaction", "domain event", "dual write", "atomic", "inbox"]),
				("Consumer idempotent trong ngữ nghĩa at-least-once", ["idempotent", "at-least-once", "unique index", "$setoninsert", "eventid", "dedupe", "upsert"]),
			],
			"model_answer": "Tôi dùng Change Streams để đọc thay đổi từ oplog theo thời gian thực và lưu resumeToken bền vững sau khi đã xử lý xong từng event, để restart thì watch lại với resumeAfter. Rủi ro là consumer chết lâu hơn oplog window sẽ gặp ChangeStreamHistoryLost, nên tôi tăng kích thước oplog hoặc oplogMinRetentionHours đủ vài ngày và đặt alert khi oplog window thu hẹp. Với sự kiện nghiệp vụ không được mất, tôi ghi một document outbox cùng transaction với đơn hàng rồi publish từ đó, tránh dual write. Hệ thống là at-least-once nên consumer phải idempotent: dùng unique index trên eventId kết hợp upsert với $setOnInsert để bỏ qua bản trùng.",
		},
		{
			"id": "iv_lifecycle",
			"topic": "Ops, TTL & Data Lifecycle",
			"q": "Collection log có 2 tỷ document, tăng 50 triệu mỗi ngày, cần giữ 90 ngày. Bạn thiết kế vòng đời dữ liệu (xoá, lưu trữ, sao lưu) thế nào?",
			"rubric": [
				("TTL Index: đặc điểm và giới hạn", ["ttl", "expireafterseconds", "60 giây", "jitter", "expireat", "background thread"]),
				("Chia theo thời gian rồi drop, hoặc Time-Series Collection", ["drop", "time-series", "time series", "partition", "timefield", "metafield", "zone sharding"]),
				("Dữ liệu nóng/lạnh: archive sang lưu trữ rẻ", ["archive", "cold", "object storage", "parquet", "online archive", "tiered"]),
				("Sao lưu, khôi phục và kiểm thử restore", ["mongodump", "snapshot", "point-in-time", "oplog", "mongorestore", "pitr"]),
			],
			"model_answer": "Với 50 triệu document mỗi ngày tôi tránh xoá từng document bằng TTL vì mỗi lần xoá cập nhật mọi index và ghi oplog; TTL còn chạy mỗi 60 giây nên không chính xác từng giây và có thể gây I/O spike nếu nhiều document hết hạn cùng lúc. Tôi chia collection theo ngày hoặc tháng, hoặc dùng Time-Series Collection (5.0+) với timeField và metaField, rồi drop collection cũ để thu hồi dung lượng gần như tức thì. Dữ liệu lạnh được archive sang object storage như S3 theo định dạng rẻ hơn. Về sao lưu tôi dùng snapshot cùng oplog để khôi phục theo thời điểm, và định kỳ thử restore thật vì backup chưa từng restore thì chưa đáng tin.",
		},
	],
	"facts": [
		{"kind": "FACT", "title": "_id mặc định chứa luôn thời gian tạo", "body": "4 byte đầu của ObjectId chính là Unix timestamp (tính bằng giây). Bạn có thể lấy thời gian tạo bằng objectId.getTimestamp() mà không cần trường createdAt.", "tip": "Cẩn thận: không nên lộ ObjectId nội bộ nếu bạn muốn giấu tốc độ tăng trưởng user/đơn hàng."},
		{"kind": "TIP", "title": "Cẩn thận với regex không neo đầu (^)", "body": "/abc/ chạy full collection scan dù có B-Tree index; chỉ regex neo đầu phân biệt hoa thường (/^abc/) mới dùng được Index.", "tip": "Nếu cần tìm kiếm toàn văn linh hoạt, dùng Atlas Search hoặc Text Index thay vì regex giữa chuỗi."},
		{"kind": "FACT", "title": "skip(100000) cũng chậm như OFFSET SQL", "body": "db.orders.find().skip(100000).limit(20) vẫn phải duyệt qua 100.000 index keys rồi vứt bỏ.", "tip": "Phân trang sâu hãy dùng Range-based pagination: find({ _id: { $lt: lastId } }).sort({ _id: -1 }).limit(20)."},
		{"kind": "TIP", "title": "Covered Query với Projection", "body": "Nếu mọi field trong filter VÀ projection đều nằm trong Index (kể cả ẩn _id: 0), MongoDB trả kết quả ngay từ Index mà không đọc document gốc!", "tip": "Luôn thêm { _id: 0 } nếu không cần _id để đạt Covered Query (totalDocsExamined = 0)."},
		{"kind": "FACT", "title": "WiredTiger cache mặc định lấy 50% RAM trống", "body": "WiredTiger giữ working set (index + hot documents) trong RAM (mặc định ~50% of (RAM - 1GB)). Khi working set vượt RAM, disk I/O tăng vọt làm latency dựng đứng.", "tip": "Theo dõi page faults và giữ kích thước tất cả Index nằm gọn trong WiredTiger cache."},
		{"kind": "TIP", "title": "Partial Index chỉ đánh index phần document cần truy vấn", "body": "Ví dụ minh hoạ: nếu phần lớn đơn hàng (giả sử 95%) là COMPLETED và app chỉ hay quét đơn PENDING, đánh Partial Index với partialFilterExpression: { status: 'PENDING' } thì index chỉ chứa phần nhỏ còn lại, nhỏ hơn index đầy đủ tương ứng.", "tip": "Partial Index vừa nhỏ hơn nhiều, vừa giảm chi phí cập nhật index khi ghi."},
		{"kind": "FACT", "title": "reshardCollection từ MongoDB 5.0+", "body": "Trước đây chọn sai Shard Key là 'án tử' phải dump/restore toàn cụm. Từ MongoDB 5.0+, lệnh `db.adminCommand({ reshardCollection: ..., key: ... })` cho phép đổi Shard Key trực tuyến không downtime!", "tip": "Nắm câu này khi phỏng vấn về Sharding để ghi điểm kiến thức cập nhật."},
		{"kind": "TIP", "title": "allowDiskUse(true) cho Aggregation nặng", "body": "Mỗi stage trong Aggregation Pipeline cũng bị giới hạn 100MB RAM. Nếu chạy báo cáo lớn thỉnh thoảng vượt 100MB, thêm `{ allowDiskUse: true }` (nhưng đừng dùng thay cho việc sửa Index ESR!).", "tip": "Phân biệt rõ: report chạy nền dùng allowDiskUse(true); API realtime bắt buộc sửa ESR Index."},
	],
	"whynots": [
		{
			"id": "wn_schema",
			"topic": "Schema Design & Modeling",
			"tag": "Schema",
			"q": "Tại sao không Embed toàn bộ dữ liệu liên quan vào 1 Document khổng lồ cho khỏi Join?",
			"physics": "BSON giới hạn cứng 16MB; mảng tăng liên tục buộc WiredTiger phải cấp phát lại vùng nhớ mới (fragmentation), kéo cả document nặng nề vào RAM cache mỗi lần đọc dù chỉ cần 2 field, và gây tranh chấp write lock trên cùng 1 document.",
			"senior": "Embed cho quan hệ 1-1 / 1-ít có giới hạn; dùng Referencing + Subset Pattern hoặc Bucket Pattern cho dữ liệu tăng mãi.",
			"exception": "Dữ liệu cố định đọc chung 100% lúc nào cũng lấy nguyên cục (vd: Order + 5 OrderItems) nên Embed.",
		},
		{
			"id": "wn_acid",
			"topic": "Transaction & Consistency",
			"tag": "ACID",
			"q": "Tại sao MongoDB đã có Multi-Document Transaction mà không bật cho mọi API?",
			"physics": "Transaction phải giữ snapshot & lock nhiều document lâu hơn trong WiredTiger cache -> dễ gây cache pressure và ném `TransientTransactionError` khi 2 luồng đụng cùng document, làm giảm mạnh throughput.",
			"senior": "Ưu tiên thiết kế Schema gom dữ liệu cần atomic vào CHUNG 1 document (1-doc write luôn atomic sẵn); chỉ dùng Transaction khi thật sự cần sửa nhiều document khác collection.",
			"exception": "Nghiệp vụ tài chính chuyển số dư giữa 2 tài khoản bắt buộc dùng Multi-Doc Transaction + retry loop.",
		},
		{
			"id": "wn_sharding",
			"topic": "Replication & Sharding",
			"tag": "Sharding",
			"q": "Tại sao không dùng `_id` (ObjectId) hoặc `createdAt` làm Ranged Shard Key cho đơn giản?",
			"physics": "ObjectId và timestamp tăng đơn điệu theo thời gian -> mọi bản ghi mới đều rơi vào chunk lớn nhất nằm ở đúng 1 shard cuối (Monotonic Hotspot), khiến 7 shard còn lại ngồi chơi còn 1 shard sập!",
			"senior": "Dùng Hashed Shard Key hoặc Compound Shard Key bắt đầu bằng field phân tán đều và hay lọc (`{ tenantId: 1, _id: 'hashed' }`).",
			"exception": "Nếu query thường xuyên cần quét theo dải thời gian trên tập dữ liệu nhỏ hơn RAM, cân nhắc Zone Sharding theo ngày/tháng.",
		},
		{
			"id": "wn_replica",
			"topic": "Replication & Sharding",
			"tag": "Replica",
			"q": "Tại sao không giữ `writeConcern: { w: 1 }` mãi cho tốc độ ghi nhanh nhất?",
			"physics": "Với `w: 1`, Primary ghi xong báo OK cho app trước khi Secondary kịp kéo Oplog. Nếu Primary sập nguồn lúc đó, Secondary lên làm Primary mới -> khi Primary cũ sống lại, dữ liệu kia bị Rollback biến mất!",
			"senior": "Dùng `w: 'majority'` + `readConcern: 'majority'` cho mọi dữ liệu quan trọng (đơn hàng, thanh toán) để đảm bảo không bao giờ rollback.",
			"exception": "Log truy cập, metrics, clickstream chấp nhận mất vài giây cuối có thể dùng `w: 1` để tối ưu tốc độ.",
		},
		{
			"id": "wn_outbox_cdc",
			"topic": "Change Streams, Outbox & CDC",
			"tag": "Outbox/CDC",
			"q": "Tại sao không dùng `Change Streams` thay thẳng cho bảng Outbox, hoặc khi nào vẫn cần Outbox?",
			"physics": "Change Streams đọc thẳng từ Oplog (capped collection). Nếu Consumer chết lâu hơn thời gian lưu Oplog (oplog retention window) thì `resumeToken` bị hết hạn -> mất event!",
			"senior": "Giữ Outbox collection (hoặc đặt Oplog đủ lớn + cảnh báo lag) và luôn lưu `resumeToken` bền vững để nối lại Change Streams không mất sự kiện.",
			"exception": "Hệ thống có Oplog lưu được vài ngày và chỉ dùng Change Streams đẩy cache/search có thể không cần collection Outbox riêng.",
		},
		{
			"id": "wn_inbox_mq",
			"topic": "Atomic Update & Concurrency",
			"tag": "Inbox/MQ",
			"q": "Tại sao Consumer nhận message từ RabbitMQ/Kafka không check `findOne()` trước rồi mới `insertOne()`?",
			"physics": "`findOne()` -> thấy chưa có -> `insertOne()` có cửa sổ Race Condition ở giữa khi 2 worker chạy song song -> cả 2 cùng chèn hoặc cùng trừ tiền 2 lần!",
			"senior": "Tạo Unique Index trên `eventId` (Inbox collection) và dùng `updateOne({ eventId }, { $setOnInsert: ... }, { upsert: true })` để khoá trùng nguyên tử ở tầng WiredTiger.",
			"exception": "Không có ngoại lệ cho giao dịch tài chính; luôn ép Unique Index ở DB.",
		},
		{
			"id": "wn_msa_saga",
			"topic": "Transaction & Consistency",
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
			"id": "wn_esr_index",
			"topic": "Index, ESR & Explain",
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
			"id": "wn_search",
			"topic": "Aggregation & Search",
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
			"id": "wn_pagination",
			"topic": "Index, ESR & Explain",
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
			"id": "wn_pipeline",
			"topic": "Aggregation & Search",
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
			"id": "wn_atomic",
			"topic": "Atomic Update & Concurrency",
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
			"id": "wn_batch",
			"topic": "Ops, TTL & Data Lifecycle",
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
			"id": "wn_projection",
			"topic": "Index, ESR & Explain",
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
			"id": "wn_unbounded",
			"topic": "Schema Design & Modeling",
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
			"id": "wn_over_index",
			"topic": "Index, ESR & Explain",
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
			"id": "wn_low_card",
			"topic": "Index, ESR & Explain",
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
			"id": "wn_multikey",
			"topic": "Index, ESR & Explain",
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
			"id": "wn_shard_key",
			"topic": "Replication & Sharding",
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
			"id": "wn_low_card_shard",
			"topic": "Replication & Sharding",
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
			"id": "wn_lookup",
			"topic": "Aggregation & Search",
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
			"id": "wn_pipeline_order",
			"topic": "Aggregation & Search",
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
			"id": "wn_regex_case",
			"topic": "Aggregation & Search",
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
			"id": "wn_multi_doc_tx",
			"topic": "Transaction & Consistency",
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
			"id": "wn_writeconcern",
			"topic": "Replication & Sharding",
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
			"id": "wn_secondary_read",
			"topic": "Replication & Sharding",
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
			"id": "wn_oplog_resume",
			"topic": "Change Streams, Outbox & CDC",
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
			"id": "wn_ttl",
			"topic": "Ops, TTL & Data Lifecycle",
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
			"id": "wn_sparse_partial",
			"topic": "Index, ESR & Explain",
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
			"id": "wn_objectid_uuid",
			"topic": "Schema Design & Modeling",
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
			"id": "wn_gridfs",
			"topic": "Schema Design & Modeling",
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
			"id": "wn_count",
			"topic": "Ops, TTL & Data Lifecycle",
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
			"id": "wn_cursor_oom",
			"topic": "Ops, TTL & Data Lifecycle",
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
			"id": "wn_schema_validation",
			"topic": "Schema Design & Modeling",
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
			"id": "wn_allowdiskuse",
			"topic": "Aggregation & Search",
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

SPEC["topics"] = [
	"Schema Design & Modeling",
	"Index, ESR & Explain",
	"Aggregation & Search",
	"Atomic Update & Concurrency",
	"Transaction & Consistency",
	"Replication & Sharding",
	"Change Streams, Outbox & CDC",
	"Ops, TTL & Data Lifecycle",
]

from mongo_cases import DEEPS as _EXTRA_DEEPS  # noqa: E402
from mongo_labs import LABS as _LABS  # noqa: E402

SPEC["deeps"] = SPEC["deeps"] + _EXTRA_DEEPS
SPEC["labs"] = _LABS

import mongo_extra as _x  # noqa: E402

SPEC["lessons"] = SPEC["lessons"] + _x.LESSONS
SPEC["shorts"] = SPEC["shorts"] + _x.SHORTS
SPEC["facts"] = SPEC["facts"] + _x.FACTS
SPEC["quizzes"] = SPEC["quizzes"] + _x.QUIZZES
SPEC["twists"] = SPEC["twists"] + _x.TWISTS
SPEC["whynots"] = SPEC["whynots"] + _x.WHYNOTS
SPEC["interviews"] = SPEC["interviews"] + _x.INTERVIEWS
SPEC["topic_drills"] = SPEC["topic_drills"] + _x.DRILLS
SPEC["deeps"] = SPEC["deeps"] + _x.DEEPS
SPEC["labs"] = SPEC["labs"] + _x.LABS
