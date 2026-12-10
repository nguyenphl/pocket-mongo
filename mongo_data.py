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
					"tag": "Bẫy",
					"heading": "Multikey Index & TTL Index",
					"body": "Index trên field mảng tạo Multikey Index (mỗi phần tử mảng là 1 entry). Không thể tạo compound index gồm 2 field đều là mảng (Cartesian explosion). TTL Index tự xoá document hết hạn sau N giây bằng background thread chạy mỗi 60s.",
					"takeaway": "1 Compound Index tối đa chỉ được chứa 1 field mảng; TTL không xoá chính xác từng mili-giây.",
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
			"title": "Change Streams, Atomic Operators, bulkWrite & Time-Series",
			"steps": [
				{
					"tag": "Thực tế",
					"heading": "Atomic Update ($inc, $addToSet, findOneAndUpdate) & Optimistic Lock",
					"body": "Đừng đọc document về app rồi tính toán và `replaceOne` (gây Lost Update). Hãy dùng operator nguyên tử ngay trên DB: `$inc` (cộng/trừ kho), `$addToSet` (thêm phần tử không trùng), `$setOnInsert` (chỉ gán khi upsert tạo mới), hoặc `findOneAndUpdate` kèm điều kiện `version`.",
					"code": "db.inventory.findOneAndUpdate({ _id: sku, qty: { $gte: 1 } }, { $inc: { qty: -1 } }, { returnDocument: 'after' })",
					"fact": "Thao tác trên 1 document đơn lẻ ở MongoDB LUÔN atomic, nên thường không cần tới Multi-Document Transaction!",
					"takeaway": "Ưu tiên update nguyên tử ($inc/$addToSet) + kiểm tra điều kiện ngay trong filter.",
				},
				{
					"tag": "Nâng cao",
					"heading": "Change Streams (CDC Real-time), bulkWrite & Time-Series Collection",
					"body": "Change Streams theo dõi Oplog theo thời gian thực để bắn thông báo hoặc đồng bộ sang Elastic/Kafka (có resumeToken chống mất sự kiện khi restart). Với batch hàng nghìn ghi, dùng `bulkWrite(..., { ordered: false })` để các lệnh chạy song song không dừng nếu 1 dòng lỗi. Time-Series Collection tự gom bucket và nén cực mạnh cho IoT/Metrics.",
					"fact": "Change Streams yêu cầu MongoDB chạy ở chế độ Replica Set (hoặc Sharded Cluster) vì nó đọc trực tiếp từ Oplog.",
					"takeaway": "Change Streams + resumeToken cho CDC real-time; bulkWrite(ordered: false) tăng tốc batch ingest.",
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
	],
}
