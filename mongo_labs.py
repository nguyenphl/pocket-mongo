"""Lab viết code có judge — gán vào SPEC["labs"]. Schema: pocket-techkit/CONTENT_SCHEMA.md

Chỉ dùng `checks` (regex, cờ IGNORECASE|DOTALL). Key object cho phép có/không nháy; nháy đơn hoặc kép.
"""

# tiện viết regex: nháy tuỳ chọn quanh tên field, nháy đơn hoặc kép quanh chuỗi
_Q = "['\"]?"

LABS = [
	{
		"id": "lb_mg_esr_index",
		"topic": "Index, ESR & Explain",
		"level": "mid",
		"title": "Compound index đúng ESR",
		"task": "Truy vấn: db.orders.find({ tenantId: t, total: { $gte: 500 } }).sort({ createdAt: -1 }).limit(20). Đang bị SORT trong RAM. Viết lệnh createIndex theo quy tắc Equality - Sort - Range cho truy vấn này.",
		"starter": "db.orders.createIndex({ tenantId: 1, total: 1, createdAt: -1 })",
		"hints": [
			"Equality là field so khớp bằng, Sort là field trong sort(), Range là $gte/$lt. Thứ tự index đi theo E, S, R.",
			"Equality: tenantId. Sort: createdAt. Range: total. Vậy createdAt đứng trước total.",
		],
		"solution": "db.orders.createIndex({ tenantId: 1, createdAt: -1, total: 1 })",
		"explain": "Index đi theo ESR: tenantId thu hẹp nhánh B-Tree, createdAt giữ sẵn thứ tự sắp xếp nên không có stage SORT chặn, total (range) đứng cuối và được lọc ngay trong index. Starter đặt Range (total) trước Sort nên các key trong cùng tenantId không còn theo thứ tự createdAt, buộc SORT trong bộ nhớ.",
		"checks": {
			"must": [
				[r"createIndex\(\s*\{\s*" + _Q + r"tenantId" + _Q + r"\s*:\s*1\s*,\s*" + _Q + r"createdAt" + _Q + r"\s*:\s*-?1\s*,\s*" + _Q + r"total" + _Q + r"\s*:\s*1\s*\}", "index { tenantId, createdAt, total } theo thứ tự E-S-R"],
			],
			"forbid": [
				[r"createIndex\(\s*\{[^}]*total[^}]*createdAt", "Range (total) không được đứng trước Sort (createdAt)"],
				[r"allowDiskUse", "allowDiskUse chỉ che triệu chứng, hãy sửa index"],
			],
		},
	},
	{
		"id": "lb_mg_atomic_oversell",
		"topic": "Atomic Update & Concurrency",
		"level": "mid",
		"title": "Chống oversell bằng điều kiện trong filter",
		"task": "Trừ qty tồn kho của sản phẩm có sku đã cho, chỉ khi còn đủ hàng, trong một lệnh duy nhất atomic. Dùng findOneAndUpdate (hoặc updateOne) trên collection inventory, biến sku và qty có sẵn.",
		"starter": "const p = db.inventory.findOne({ sku })\nif (p.stock >= qty) {\n  db.inventory.updateOne({ sku }, { $set: { stock: p.stock - qty } })\n}",
		"hints": [
			"Điều kiện kiểm tra tồn kho phải nằm trong filter của chính lệnh ghi, không tách thành bước đọc riêng.",
			"filter: { sku, stock: { $gte: qty } }, update: { $inc: { stock: -qty } }. Kiểm tra giá trị trả về để biết có trừ được không.",
		],
		"solution": "const r = db.inventory.findOneAndUpdate(\n  { sku, stock: { $gte: qty } },\n  { $inc: { stock: -qty } },\n  { returnDocument: 'after' }\n)\nif (r === null) throw new Error('SOLD_OUT')",
		"explain": "Một document luôn được cập nhật nguyên tử: filter có stock >= qty và $inc âm được thực hiện như một thao tác duy nhất, hai request đồng thời không thể cùng thấy stock cũ. Starter đọc rồi tính và $set giá trị tuyệt đối: hai request cùng đọc stock = 1 sẽ cùng ghi, gây oversell và ghi đè mất cập nhật.",
		"checks": {
			"must": [
				[r"(findOneAndUpdate|updateOne)\s*\(", "findOneAndUpdate hoặc updateOne"],
				[r"stock\s*:\s*\{\s*\$gte\s*:\s*(qty|\d+)\s*\}", "điều kiện stock $gte qty nằm trong filter"],
				[r"\$inc\s*:\s*\{\s*" + _Q + r"stock" + _Q + r"\s*:\s*-\s*(qty|\d+)\s*\}", "$inc stock âm theo qty"],
			],
			"forbid": [
				[r"\$set\s*:\s*\{\s*" + _Q + r"stock", "không $set giá trị tuyệt đối tính từ bước đọc trước (read-modify-write)"],
			],
		},
	},
	{
		"id": "lb_mg_match_before_lookup",
		"topic": "Aggregation & Search",
		"level": "mid",
		"title": "$match trước $lookup và $group",
		"task": "Tính doanh thu theo region của đơn PAID trong tháng 12/2026. Pipeline dưới đây nối customers rồi mới lọc. Viết lại sao cho $match đứng đầu pipeline (lọc status và createdAt trước), rồi $lookup, rồi $group theo region.",
		"starter": "db.orders.aggregate([\n  { $lookup: { from: 'customers', localField: 'customerId', foreignField: '_id', as: 'c' } },\n  { $match: { status: 'PAID', createdAt: { $gte: ISODate('2026-12-01') } } },\n  { $group: { _id: '$c.region', revenue: { $sum: '$total' } } }\n])",
		"hints": [
			"Stage lọc theo field của document gốc phải đứng trước các stage tốn kém để giảm số document đi vào $lookup.",
			"Thứ tự: $match -> $lookup -> $group. Đừng quên $unwind nếu group theo field của phần đã nối.",
		],
		"solution": "db.orders.aggregate([\n  { $match: { status: 'PAID', createdAt: { $gte: ISODate('2026-12-01') } } },\n  { $lookup: { from: 'customers', localField: 'customerId', foreignField: '_id', as: 'c' } },\n  { $unwind: '$c' },\n  { $group: { _id: '$c.region', revenue: { $sum: '$total' } } }\n])",
		"explain": "Mỗi document đi vào $lookup tốn một lần tra cứu collection ngoài, nên phải loại bớt trước. $match theo status và createdAt dùng được index và giảm tập đầu vào. Starter lọc sau khi nối: nối toàn bộ rồi mới bỏ, tốn gấp nhiều lần. Optimizer đôi khi đẩy được $match lên, nhưng không nên dựa vào đó.",
		"checks": {
			"must": [
				[r"aggregate\(\s*\[\s*\{\s*\$match\s*:", "$match là stage đầu tiên"],
				[r"\$match[\s\S]*\$lookup[\s\S]*\$group", "thứ tự $match, $lookup, $group"],
				[r"status\s*:\s*" + _Q + r"PAID" + _Q, "lọc status PAID"],
			],
			"forbid": [
				[r"\$lookup[\s\S]*\$match", "không để $match sau $lookup"],
				[r"\$where", "không dùng $where"],
			],
		},
	},
	{
		"id": "lb_mg_partial_unique",
		"topic": "Index, ESR & Explain",
		"level": "mid",
		"title": "Unique index cho field tuỳ chọn bằng partialFilterExpression",
		"task": "Collection users có email là field tuỳ chọn; nhiều user không có email. Tạo unique index trên email chỉ áp dụng cho document có email kiểu string, để các user thiếu email không đụng nhau. Không dùng sparse.",
		"starter": "db.users.createIndex({ email: 1 }, { unique: true, sparse: true })",
		"hints": [
			"Dùng option partialFilterExpression trong tham số thứ hai của createIndex.",
			"partialFilterExpression: { email: { $type: 'string' } } cùng unique: true.",
		],
		"solution": "db.users.createIndex(\n  { email: 1 },\n  { unique: true, partialFilterExpression: { email: { $type: 'string' } } }\n)",
		"explain": "partialFilterExpression chỉ index document khớp điều kiện, nên các user không có email (hoặc email null) không tham gia ràng buộc unique. Starter dùng sparse: sparse vẫn index giá trị null được ghi tường minh, nên hai document email: null vẫn báo trùng; partial chính xác và linh hoạt hơn.",
		"checks": {
			"must": [
				[r"createIndex\(\s*\{\s*" + _Q + r"email" + _Q + r"\s*:\s*1\s*\}", "index trên email"],
				[r"unique\s*:\s*true", "unique: true"],
				[r"partialFilterExpression\s*:\s*\{\s*" + _Q + r"email" + _Q + r"\s*:\s*\{\s*\$(type|exists)\s*:\s*(" + _Q + r"string" + _Q + r"|true)", "partialFilterExpression với $type string (hoặc $exists true)"],
			],
			"forbid": [
				[r"sparse\s*:\s*true", "sparse không thay được partial"],
			],
		},
	},
	{
		"id": "lb_mg_ttl_index",
		"topic": "Ops, TTL & Data Lifecycle",
		"level": "basic",
		"title": "TTL index xoá log sau 7 ngày",
		"task": "Collection logs có field createdAt kiểu Date. Tạo TTL index để document tự bị xoá sau 7 ngày kể từ createdAt. Ghi giá trị giây tường minh (có thể viết phép nhân).",
		"starter": "db.logs.createIndex({ createdAt: 1 })",
		"hints": [
			"TTL là một option của createIndex trên field kiểu Date.",
			"Option tên expireAfterSeconds. 7 ngày = 7 * 24 * 60 * 60 giây.",
		],
		"solution": "db.logs.createIndex({ createdAt: 1 }, { expireAfterSeconds: 7 * 24 * 60 * 60 })",
		"explain": "TTL index là single-field index trên Date có expireAfterSeconds. Thread nền kiểm tra khoảng mỗi 60 giây nên document có thể sống thêm chút ít sau hạn. Starter chỉ là index thường: không có expireAfterSeconds thì không xoá gì. TTL không dùng được trên compound index.",
		"checks": {
			"must": [
				[r"createIndex\(\s*\{\s*" + _Q + r"createdAt" + _Q + r"\s*:\s*1\s*\}", "index đơn trên createdAt"],
				[r"expireAfterSeconds\s*:\s*(604800|7\s*\*\s*24\s*\*\s*60\s*\*\s*60|60\s*\*\s*60\s*\*\s*24\s*\*\s*7|86400\s*\*\s*7|7\s*\*\s*86400|24\s*\*\s*60\s*\*\s*60\s*\*\s*7)", "expireAfterSeconds = 7 ngày (604800 giây)"],
			],
			"forbid": [
				[r"createIndex\(\s*\{[^}]*,[^}]*\}\s*,\s*\{[^}]*expireAfterSeconds", "TTL phải là index một field, không compound"],
			],
		},
	},
	{
		"id": "lb_mg_collation_ci",
		"topic": "Aggregation & Search",
		"level": "mid",
		"title": "Tìm không phân biệt hoa thường bằng collation",
		"task": "Tìm user theo email không phân biệt hoa thường, vẫn dùng được index. Tạo index { email: 1 } với collation locale en, strength 2, rồi viết find khớp 'Nam@Example.com' với cùng collation. Không dùng regex hay toLowerCase.",
		"starter": "db.users.find({ email: /^nam@example.com$/i })",
		"hints": [
			"collation: { locale: 'en', strength: 2 } có hai chỗ dùng: option của createIndex và option của find (cursor.collation).",
			"Index và truy vấn phải cùng collation thì index mới được dùng.",
		],
		"solution": "db.users.createIndex({ email: 1 }, { collation: { locale: 'en', strength: 2 } })\ndb.users.find({ email: 'Nam@Example.com' }).collation({ locale: 'en', strength: 2 })",
		"explain": "strength: 2 so sánh không phân biệt hoa thường (nhưng vẫn phân biệt dấu). Index tạo với collation chỉ phục vụ truy vấn có cùng collation. Regex có cờ i không dùng index hiệu quả (phải quét key); toLowerCase lưu thêm field và dễ lệch dữ liệu.",
		"checks": {
			"must": [
				[r"createIndex\([\s\S]*collation\s*:\s*\{[^}]*locale\s*:\s*" + _Q + r"en" + _Q + r"[^}]*strength\s*:\s*2", "index với collation locale en strength 2"],
				[r"strength\s*:\s*2[\s\S]*strength\s*:\s*2", "find cũng phải có collation strength 2"],
				[r"\.find\(", "một lệnh find"],
			],
			"forbid": [
				[r"\/[^\/\n]+\/i\b", "không dùng regex cờ i"],
				[r"\$regex", "không dùng $regex"],
				[r"toLowerCase|\$toLower", "không dùng toLowerCase/$toLower"],
			],
		},
	},
	{
		"id": "lb_mg_merge_rollup",
		"topic": "Aggregation & Search",
		"level": "mid",
		"title": "$merge cộng dồn vào collection tổng hợp",
		"task": "Gộp đơn PAID theo ngày thành tổng doanh thu và ghi vào collection daily_revenue với _id là ngày. Chạy lại phải cập nhật bản ghi cũ chứ không xoá collection. Dùng $group rồi $merge (không dùng $out).",
		"starter": "db.orders.aggregate([\n  { $match: { status: 'PAID' } },\n  { $group: { _id: { $dateTrunc: { date: '$createdAt', unit: 'day' } }, revenue: { $sum: '$total' } } },\n  { $out: 'daily_revenue' }\n])",
		"hints": [
			"$out thay thế toàn bộ collection đích. $merge chèn hoặc cập nhật từng document.",
			"$merge: { into: 'daily_revenue', on: '_id', whenMatched: 'replace', whenNotMatched: 'insert' }.",
		],
		"solution": "db.orders.aggregate([\n  { $match: { status: 'PAID' } },\n  { $group: { _id: { $dateTrunc: { date: '$createdAt', unit: 'day' } }, revenue: { $sum: '$total' } } },\n  { $merge: { into: 'daily_revenue', on: '_id', whenMatched: 'replace', whenNotMatched: 'insert' } }\n])",
		"explain": "$merge ghi kết quả vào collection có sẵn, khớp theo trường on và quyết định whenMatched/whenNotMatched, nên chạy lại là idempotent (cập nhật bản ghi cũ). $out xoá và thay collection đích trong mỗi lần chạy: mất các ngày không nằm trong kết quả lần này và không phù hợp với job gia tăng.",
		"checks": {
			"must": [
				[r"\$group\s*:", "stage $group"],
				[r"\$merge\s*:\s*\{", "stage $merge"],
				[r"into\s*:\s*" + _Q + r"daily_revenue" + _Q, "into daily_revenue"],
				[r"whenMatched\s*:", "khai báo whenMatched"],
			],
			"forbid": [
				[r"\$out\b", "không dùng $out (thay cả collection)"],
			],
		},
	},
	{
		"id": "lb_mg_tx_with_transaction",
		"topic": "Transaction & Consistency",
		"level": "adv",
		"title": "Chuyển tiền bằng withTransaction + majority",
		"task": "Chuyển amount từ ví from sang ví to trong collection wallets. Dùng session.withTransaction (tự retry lỗi tạm thời), mọi thao tác truyền { session }, trừ ví nguồn chỉ khi balance >= amount, writeConcern majority.",
		"starter": "db.wallets.updateOne({ _id: from }, { $inc: { balance: -amount } })\ndb.wallets.updateOne({ _id: to }, { $inc: { balance: amount } })",
		"hints": [
			"const session = db.getMongo().startSession(); session.withTransaction(() => { ... }, { writeConcern: { w: 'majority' } }).",
			"Trong callback dùng session.getDatabase('bank').wallets, hoặc truyền { session } cho mỗi lệnh (driver). Điều kiện balance: { $gte: amount } đặt trong filter nguồn.",
		],
		"solution": "const session = db.getMongo().startSession()\nsession.withTransaction(() => {\n  const w = session.getDatabase('bank').wallets\n  const r = w.updateOne({ _id: from, balance: { $gte: amount } }, { $inc: { balance: -amount } }, { session })\n  if (r.matchedCount === 0) throw new Error('INSUFFICIENT')\n  w.updateOne({ _id: to }, { $inc: { balance: amount } }, { session })\n}, { readConcern: { level: 'snapshot' }, writeConcern: { w: 'majority' } })",
		"explain": "withTransaction bọc callback trong transaction và tự retry khi gặp TransientTransactionError hay UnknownTransactionCommitResult, nên đúng hơn tự gọi startTransaction/commit. Điều kiện balance >= amount trong filter chặn số dư âm; ném lỗi khi không khớp sẽ abort cả transaction. writeConcern majority bảo đảm commit không bị rollback khi failover. Starter hai lệnh rời nhau: lỗi giữa chừng làm mất tiền.",
		"checks": {
			"must": [
				[r"startSession\(", "mở session"],
				[r"withTransaction\s*\(", "dùng withTransaction"],
				[r"balance\s*:\s*\{\s*\$gte\s*:\s*amount", "kiểm tra balance >= amount trong filter"],
				[r"\$inc\s*:\s*\{\s*" + _Q + r"balance" + _Q + r"\s*:\s*-\s*amount[\s\S]*\$inc\s*:\s*\{\s*" + _Q + r"balance" + _Q + r"\s*:\s*amount", "hai $inc: trừ nguồn, cộng đích"],
				[r"writeConcern\s*:\s*\{\s*w\s*:\s*" + _Q + r"majority" + _Q, "writeConcern w majority"],
				[r"\{\s*session\s*\}|session\.getDatabase\(", "thao tác gắn với session"],
			],
			"forbid": [
				[r"startTransaction\s*\(", "dùng withTransaction thay vì startTransaction thủ công"],
			],
		},
	},
	{
		"id": "lb_mg_changestream_resume",
		"topic": "Change Streams, Outbox & CDC",
		"level": "adv",
		"title": "Change stream có thể resume",
		"task": "Nghe thao tác insert trên collection outbox. Mở change stream chỉ lọc operationType insert, tiếp tục từ resume token đã lưu trong biến token (nếu có), và sau mỗi event xử lý xong thì lưu token ev._id vào cdc_checkpoints (upsert, field token).",
		"starter": "setInterval(() => {\n  db.outbox.find({ status: 'NEW' }).forEach(handle)\n}, 1000)",
		"hints": [
			"db.outbox.watch(pipeline, options) trả cursor; lặp bằng vòng for await hoặc tryNext.",
			"options: { resumeAfter: token }. Lưu: updateOne({ _id: 'outbox' }, { $set: { token: ev._id } }, { upsert: true }).",
		],
		"solution": "const cs = db.outbox.watch(\n  [{ $match: { operationType: 'insert' } }],\n  token ? { resumeAfter: token } : {}\n)\nwhile (!cs.isClosed()) {\n  const ev = cs.tryNext()\n  if (!ev) continue\n  handle(ev.fullDocument)\n  db.cdc_checkpoints.updateOne({ _id: 'outbox' }, { $set: { token: ev._id } }, { upsert: true })\n}",
		"explain": "Change stream đẩy sự kiện thay vì polling, và resume token (_id của event) cho phép tiếp tục đúng chỗ sau khi worker restart, miễn vị trí còn trong oplog. Lưu token sau khi xử lý xong cho at-least-once (không mất event, có thể trùng nên handle phải idempotent). Starter polling định kỳ: tải đều lên DB và không có vị trí tiếp tục.",
		"checks": {
			"must": [
				[r"\.watch\s*\(", "mở change stream bằng watch"],
				[r"operationType\s*:\s*" + _Q + r"insert" + _Q, "lọc operationType insert"],
				[r"(resumeAfter|startAfter)\s*:", "tiếp tục từ token (resumeAfter)"],
				[r"cdc_checkpoints[\s\S]*\$set\s*:\s*\{\s*" + _Q + r"token" + _Q + r"\s*:\s*\w+\._id", "lưu ev._id vào cdc_checkpoints"],
				[r"upsert\s*:\s*true", "upsert checkpoint"],
			],
			"forbid": [
				[r"setInterval|setTimeout", "không polling bằng timer"],
			],
		},
	},
	{
		"id": "lb_mg_optimistic_lock",
		"topic": "Atomic Update & Concurrency",
		"level": "mid",
		"title": "Optimistic lock bằng version",
		"task": "Cập nhật title của document trong notes chỉ khi version vẫn bằng expectedVersion (biến có sẵn), đồng thời tăng version thêm 1 nguyên tử. Nếu không khớp, ném lỗi CONFLICT.",
		"starter": "db.notes.updateOne({ _id: id }, { $set: { title } })",
		"hints": [
			"Đưa version vào filter. matchedCount cho biết lệnh có khớp không.",
			"updateOne({ _id: id, version: expectedVersion }, { $set: { title }, $inc: { version: 1 } }); nếu r.matchedCount === 0 thì ném lỗi.",
		],
		"solution": "const r = db.notes.updateOne(\n  { _id: id, version: expectedVersion },\n  { $set: { title }, $inc: { version: 1 } }\n)\nif (r.matchedCount === 0) throw new Error('CONFLICT')",
		"explain": "Filter chứa version làm phép so sánh-và-ghi nguyên tử: nếu ai đó đã sửa (version đã tăng) thì không khớp và ta biết có xung đột để đọc lại, merge, thử lại. $inc tăng version trong cùng lệnh nên không có khoảng hở. Starter ghi đè vô điều kiện nên mất cập nhật của người khác.",
		"checks": {
			"must": [
				[r"updateOne\(\s*\{[^}]*version\s*:\s*\w+[^}]*\}", "version nằm trong filter"],
				[r"\$inc\s*:\s*\{\s*" + _Q + r"version" + _Q + r"\s*:\s*1\s*\}", "$inc version 1"],
				[r"(matchedCount|modifiedCount)\s*(===?|==|<|!==?)\s*0|!\s*\w+\.(matchedCount|modifiedCount)", "kiểm tra matchedCount để phát hiện xung đột"],
			],
			"forbid": [
				[r"updateOne\(\s*\{\s*_id\s*:\s*\w+\s*\}\s*,", "filter chỉ có _id là ghi đè vô điều kiện"],
			],
		},
	},
	{
		"id": "lb_mg_bulkwrite_unordered",
		"topic": "Atomic Update & Concurrency",
		"level": "mid",
		"title": "bulkWrite ordered:false thay vòng lặp",
		"task": "Đồng bộ danh sách products (mảng items, mỗi phần tử có sku và price): upsert theo sku. Thay vòng lặp await từng lệnh bằng một bulkWrite các updateOne upsert, ordered: false để lỗi một dòng không dừng cả lô.",
		"starter": "for (const it of items) {\n  await db.products.updateOne({ sku: it.sku }, { $set: { price: it.price } }, { upsert: true })\n}",
		"hints": [
			"Dựng mảng ops bằng items.map, mỗi phần tử { updateOne: { filter, update, upsert: true } }.",
			"db.products.bulkWrite(ops, { ordered: false }).",
		],
		"solution": "const ops = items.map(it => ({\n  updateOne: { filter: { sku: it.sku }, update: { $set: { price: it.price } }, upsert: true }\n}))\ndb.products.bulkWrite(ops, { ordered: false })",
		"explain": "bulkWrite gom nhiều thao tác vào ít round-trip, giảm độ trễ mạng so với vòng lặp tuần tự. ordered: false cho phép server tiếp tục khi một thao tác lỗi và có thể xử lý song song, ghi nhận lỗi theo từng dòng. Cần chia lô khi danh sách rất lớn.",
		"checks": {
			"must": [
				[r"bulkWrite\s*\(", "dùng bulkWrite"],
				[r"ordered\s*:\s*false", "ordered: false"],
				[r"upsert\s*:\s*true", "upsert: true"],
				[r"updateOne\s*:\s*\{", "thao tác updateOne trong bulkWrite"],
			],
			"forbid": [
				[r"for\s*\([^)]*\)\s*\{?\s*(await\s+)?db\.\w+\.(updateOne|insertOne)", "không gọi từng lệnh trong vòng for"],
				[r"ordered\s*:\s*true", "ordered: true làm dừng cả lô khi lỗi"],
			],
		},
	},
	{
		"id": "lb_mg_covered_query",
		"topic": "Index, ESR & Explain",
		"level": "mid",
		"title": "Covered query với projection _id: 0",
		"task": "Có index { userId: 1, status: 1 }. Viết find lấy status của mọi đơn thuộc userId u sao cho truy vấn được covered (totalDocsExamined = 0): chỉ trả field có trong index.",
		"starter": "db.orders.find({ userId: u })",
		"hints": [
			"Projection chỉ gồm field nằm trong index, và _id mặc định luôn được trả nên phải tắt.",
			"db.orders.find({ userId: u }, { _id: 0, userId: 1, status: 1 }).",
		],
		"solution": "db.orders.find({ userId: u }, { _id: 0, userId: 1, status: 1 })",
		"explain": "Query covered khi mọi field trong filter và projection đều nằm trong index: MongoDB trả dữ liệu thẳng từ index, không FETCH document. _id luôn được trả mặc định mà không nằm trong index này nên phải đặt _id: 0, nếu không engine vẫn phải fetch.",
		"checks": {
			"must": [
				[r"\.find\(\s*\{\s*" + _Q + r"userId" + _Q + r"\s*:\s*\w+\s*\}\s*,\s*\{", "find có projection"],
				[r"_id\s*:\s*0", "_id: 0"],
				[r"status\s*:\s*1", "chiếu status"],
			],
			"forbid": [
				[r"\b(total|createdAt|items|amount)\s*:\s*1", "chỉ chiếu field có trong index"],
			],
		},
	},
	{
		"id": "lb_mg_keyset_pagination",
		"topic": "Index, ESR & Explain",
		"level": "mid",
		"title": "Phân trang keyset thay skip",
		"task": "Danh sách feed sắp theo createdAt giảm dần, _id làm tie-breaker. Lấy trang kế sau con trỏ (lastCreatedAt, lastId), 20 bản ghi. Không dùng skip.",
		"starter": "db.feed.find().sort({ createdAt: -1 }).skip(page * 20).limit(20)",
		"hints": [
			"Điều kiện lấy các bản ghi đứng sau con trỏ: createdAt nhỏ hơn, hoặc bằng createdAt và _id nhỏ hơn.",
			"$or: [{ createdAt: { $lt: lastCreatedAt } }, { createdAt: lastCreatedAt, _id: { $lt: lastId } }] và sort({ createdAt: -1, _id: -1 }).",
		],
		"solution": "db.feed.find({\n  $or: [\n    { createdAt: { $lt: lastCreatedAt } },\n    { createdAt: lastCreatedAt, _id: { $lt: lastId } }\n  ]\n}).sort({ createdAt: -1, _id: -1 }).limit(20)",
		"explain": "skip(n) vẫn phải duyệt và bỏ n bản ghi nên chậm dần theo số trang. Keyset đi thẳng tới vị trí con trỏ qua index { createdAt: -1, _id: -1 }, chi phí không đổi theo độ sâu. _id làm tie-breaker để các bản ghi cùng createdAt không bị lặp hoặc sót.",
		"checks": {
			"must": [
				[r"\$lt\s*:\s*lastCreatedAt", "điều kiện createdAt $lt con trỏ"],
				[r"_id\s*:\s*\{\s*\$lt\s*:\s*lastId", "tie-breaker _id $lt lastId"],
				[r"sort\(\s*\{\s*" + _Q + r"createdAt" + _Q + r"\s*:\s*-1\s*,\s*" + _Q + r"_id" + _Q + r"\s*:\s*-1\s*\}\s*\)", "sort createdAt -1, _id -1"],
				[r"\.limit\(\s*20\s*\)", "limit 20"],
			],
			"forbid": [
				[r"\.skip\(", "không dùng skip"],
			],
		},
	},
	{
		"id": "lb_mg_pipeline_update_migrate",
		"topic": "Schema Design & Modeling",
		"level": "adv",
		"title": "Migrate schemaVersion bằng update dạng pipeline",
		"task": "Nâng users từ schemaVersion 1 lên 2: tạo fullName bằng nối first và last, đặt schemaVersion 2, bỏ first và last. Dùng một updateMany với pipeline update (mảng stage) và filter schemaVersion: 1 để chạy lại an toàn.",
		"starter": "db.users.updateMany({}, { $set: { schemaVersion: 2 } })",
		"hints": [
			"Update dạng mảng [ {$set: ...}, {$unset: ...} ] cho phép tham chiếu giá trị field của chính document (từ 4.2).",
			"[{ $set: { fullName: { $concat: ['$first', ' ', '$last'] }, schemaVersion: 2 } }, { $unset: ['first', 'last'] }].",
		],
		"solution": "db.users.updateMany(\n  { schemaVersion: 1 },\n  [\n    { $set: { fullName: { $concat: ['$first', ' ', '$last'] }, schemaVersion: 2 } },\n    { $unset: ['first', 'last'] }\n  ]\n)",
		"explain": "Pipeline update (4.2+) tính giá trị mới từ field hiện có của document, nguyên tử theo từng document. Filter schemaVersion: 1 làm migration idempotent: chạy lại không động tới document đã nâng và không ghi đè dữ liệu mới. Thực tế nên chạy theo lô nhỏ có điều tiết thay vì một lệnh cho cả collection lớn. Starter chỉ đổi số phiên bản mà không chuyển dữ liệu, và chạy trên mọi document.",
		"checks": {
			"must": [
				[r"updateMany\(\s*\{\s*" + _Q + r"schemaVersion" + _Q + r"\s*:\s*1\s*\}", "filter schemaVersion: 1"],
				[r"\[\s*\{\s*\$set\s*:", "update dạng pipeline (mảng stage $set)"],
				[r"\$concat\s*:\s*\[\s*" + r"['\"]\$first['\"]", "nối $first"],
				[r"schemaVersion\s*:\s*2", "đặt schemaVersion 2"],
				[r"\$unset\s*:", "bỏ field cũ bằng $unset"],
			],
			"forbid": [
				[r"\$where", "không dùng $where"],
				[r"updateMany\(\s*\{\s*\}", "filter rỗng ghi đè mọi document"],
			],
		},
	},
	{
		"id": "lb_mg_bucket_upsert",
		"topic": "Schema Design & Modeling",
		"level": "adv",
		"title": "Bucket pattern: ghi số đo vào bucket có giới hạn",
		"task": "Thay vì $push vào document thiết bị, ghi số đo { t, v } vào collection readings_b: tìm bucket của deviceId còn dưới 200 số đo, $push số đo và $inc count thêm 1; nếu không có bucket nào thì upsert tạo mới.",
		"starter": "db.devices.updateOne({ _id: deviceId }, { $push: { readings: { t, v } } })",
		"hints": [
			"Filter có count: { $lt: 200 } để khi bucket đầy thì không khớp và upsert mở bucket mới.",
			"updateOne({ deviceId, count: { $lt: 200 } }, { $push: { readings: { t, v } }, $inc: { count: 1 } }, { upsert: true }).",
		],
		"solution": "db.readings_b.updateOne(\n  { deviceId, count: { $lt: 200 } },\n  { $push: { readings: { t, v } }, $inc: { count: 1 } },\n  { upsert: true }\n)",
		"explain": "Bucket giới hạn số phần tử giữ document nhỏ và có cận trên rõ ràng (khác mảng nhúng vô hạn dễ chạm 16MB và làm cache phình). Điều kiện count < 200 trong filter đảm bảo bucket đầy sẽ bị bỏ qua, và upsert tạo bucket mới với deviceId từ filter. Cần index { deviceId: 1, count: 1 } để tìm bucket còn chỗ nhanh.",
		"checks": {
			"must": [
				[r"readings_b\s*\.\s*updateOne\(", "ghi vào collection readings_b"],
				[r"count\s*:\s*\{\s*\$lt\s*:\s*\d+\s*\}", "filter count $lt giới hạn bucket"],
				[r"\$push\s*:\s*\{\s*" + _Q + r"readings" + _Q + r"\s*:", "$push vào mảng readings"],
				[r"\$inc\s*:\s*\{\s*" + _Q + r"count" + _Q + r"\s*:\s*1\s*\}", "$inc count 1"],
				[r"upsert\s*:\s*true", "upsert để mở bucket mới"],
			],
			"forbid": [
				[r"db\.devices", "không $push vào document devices"],
			],
		},
	},
	{
		"id": "lb_mg_write_concern_majority",
		"topic": "Transaction & Consistency",
		"level": "basic",
		"title": "Ghi quan trọng với w:majority",
		"task": "Chèn một document thanh toán vào payments sao cho khi lệnh báo thành công thì dữ liệu đã nằm trên đa số node (không bị rollback khi failover). Đặt writeConcern majority kèm wtimeout 5000 ms.",
		"starter": "db.payments.insertOne({ orderId, amount }, { writeConcern: { w: 1 } })",
		"hints": [
			"insertOne nhận option writeConcern.",
			"{ writeConcern: { w: 'majority', wtimeout: 5000 } }.",
		],
		"solution": "db.payments.insertOne({ orderId, amount }, { writeConcern: { w: 'majority', wtimeout: 5000 } })",
		"explain": "w: 1 chỉ chờ primary, nếu primary sập trước khi nhân bản thì thao tác bị rollback dù app đã báo thành công. w: majority chờ đa số xác nhận nên không bị rollback sau election. wtimeout chặn chờ vô hạn; hết hạn không có nghĩa ghi thất bại mà là chưa đủ xác nhận, nên thử lại phải idempotent.",
		"checks": {
			"must": [
				[r"writeConcern\s*:\s*\{[^}]*w\s*:\s*" + _Q + r"majority" + _Q, "w: majority"],
				[r"wtimeout\s*:\s*5000", "wtimeout 5000"],
			],
			"forbid": [
				[r"\bw\s*:\s*[01]\b", "không dùng w:0 hoặc w:1 cho ghi quan trọng"],
			],
		},
	},
	{
		"id": "lb_mg_idempotent_insert",
		"topic": "Atomic Update & Concurrency",
		"level": "mid",
		"title": "Idempotency key bằng unique index",
		"task": "Chống tạo đơn trùng khi client retry: tạo unique index trên idempotencyKey của orders, rồi chèn order; nếu lỗi trùng khoá (mã 11000) thì đọc lại order đã có bằng findOne theo idempotencyKey.",
		"starter": "db.orders.insertOne(order)",
		"hints": [
			"Unique index làm lần chèn thứ hai thất bại với E11000, đây là tín hiệu để trả kết quả cũ.",
			"try { insertOne } catch (e) { if (e.code === 11000) return findOne({ idempotencyKey }) else throw e }.",
		],
		"solution": "db.orders.createIndex({ idempotencyKey: 1 }, { unique: true })\ntry {\n  db.orders.insertOne(order)\n} catch (e) {\n  if (e.code !== 11000) throw e\n  db.orders.findOne({ idempotencyKey: order.idempotencyKey })\n}",
		"explain": "Chống trùng phải do database bảo đảm: unique index là ràng buộc nguyên tử, còn kiểm tra tồn tại rồi mới chèn trong code có race. Bắt đúng mã 11000 (duplicate key) và các lỗi khác ném tiếp. Trả lại order cũ làm retry của client cho cùng kết quả (idempotent).",
		"checks": {
			"must": [
				[r"createIndex\(\s*\{\s*" + _Q + r"idempotencyKey" + _Q + r"\s*:\s*1\s*\}\s*,\s*\{\s*unique\s*:\s*true", "unique index trên idempotencyKey"],
				[r"catch\s*(\(|\{)", "bắt lỗi khi chèn"],
				[r"11000", "nhận diện lỗi duplicate key 11000"],
				[r"findOne\(\s*\{\s*" + _Q + r"idempotencyKey" + _Q, "đọc lại order theo idempotencyKey"],
			],
			"forbid": [
				[r"count(Documents)?\(", "không kiểm tra tồn tại bằng count rồi mới chèn (race)"],
			],
		},
	},
	{
		"id": "lb_mg_prefix_search_anchored",
		"topic": "Aggregation & Search",
		"level": "basic",
		"title": "Regex tìm tiền tố có neo ^",
		"task": "Collection users có index { username: 1 }. Tìm user có username bắt đầu bằng 'nguy' sao cho dùng được index (regex neo đầu, phân biệt hoa thường). Viết một find.",
		"starter": "db.users.find({ username: /nguy/i })",
		"hints": [
			"Index chỉ cắt được khoảng khi regex neo ở đầu chuỗi và không có cờ i.",
			"db.users.find({ username: /^nguy/ }) hoặc { $regex: '^nguy' }.",
		],
		"solution": "db.users.find({ username: /^nguy/ })",
		"explain": "Regex có tiền tố neo ^ và phân biệt hoa thường được chuyển thành khoảng so sánh trên B-Tree nên duyệt rất ít key. Regex không neo hoặc có cờ i phải quét toàn bộ key của index (hoặc collection), chậm. Nếu cần không phân biệt hoa thường mà vẫn nhanh, dùng collation strength 2 thay vì cờ i.",
		"checks": {
			"must": [
				[r"(\/\^\s*nguy[^\/]*\/(?![a-z])|\$regex\s*:\s*['\"]\^\s*nguy)", "regex neo đầu ^nguy"],
				[r"\.find\(", "một lệnh find"],
			],
			"forbid": [
				[r"nguy[^\/]*\/[a-z]*i\b", "cờ i làm index không dùng hiệu quả"],
				[r"\$where", "không dùng $where"],
				[r"\/(?!\^)\s*nguy", "regex không neo đầu"],
			],
		},
	},
]
