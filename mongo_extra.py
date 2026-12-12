"""Nội dung bổ sung (mongo): bài học, câu hỏi, case, lab thêm vào SPEC. Schema: ../pocket-techkit/CONTENT_SCHEMA.md."""

LESSONS = [
	{
		"id": "mg_cs_resume",
		"level": "adv",
		"title": "Change Streams: resume token, startAfter & oplog window",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "Resume token là con trỏ vị trí trong oplog",
				"body": (
					"Mỗi event của change stream có `_id` chính là resume token. Khi mở lại stream, truyền NGUYÊN document `_id` đó vào một trong ba tham số loại trừ nhau:\n"
					"1) `resumeAfter`: bắt đầu sau event có token. KHÔNG dùng được sau khi stream bị invalidate (drop/rename collection).\n"
					"2) `startAfter`: cũng nhận token nhưng mở một stream MỚI nên đi tiếp được sau invalidate.\n"
					"3) `startAtOperationTime`: một Timestamp, nếu nằm trong quá khứ thì phải còn trong oplog."
				),
				"code": (
					"const saved = db.cdc_checkpoints.findOne({ _id: 'orders' })\n"
					"const cs = db.orders.watch([], saved ? { startAfter: saved.token } : {})\n"
					"const ev = cs.next()   // ev._id chính là resume token"
				),
				"takeaway": "Lưu cả `_id` của event; ưu tiên `startAfter` vì nó sống sót qua invalidate, `resumeAfter` thì không.",
			},
			{
				"tag": "Nâng cao",
				"heading": "Oplog window: consumer chết quá lâu là mất token",
				"body": (
					"Token trỏ vào oplog. Nếu oplog đã quay vòng qua vị trí đó thì stream không resume được. Khoảng thời gian oplog còn giữ gọi là oplog window, xem bằng `rs.printReplicationInfo()`.\n"
					"Khi mất token: không có đường tắt, phải backfill lại bằng snapshot dữ liệu rồi mở stream mới từ thời điểm hiện tại.\n"
					"Khi resume phải dùng ĐÚNG pipeline và options như lúc tạo token, nếu không hành vi không lường trước được."
				),
				"code": (
					"rs.printReplicationInfo()   // đọc oplog window\n"
					"db.adminCommand({ replSetResizeOplog: 1, size: Double(16384), minRetentionHours: 24 })"
				),
				"fact": "Driver tự thử resume MỘT lần sau lỗi tạm thời; `mongosh` thì không tự resume, vòng lặp tự viết phải bắt lỗi rồi mở lại bằng token.",
				"takeaway": "Báo động khi lag của consumer vượt nửa oplog window; tăng oplog và `minRetentionHours` là bảo hiểm rẻ.",
			},
			{
				"tag": "Why-Not",
				"heading": "Hỏi ngược: Sao không lưu timestamp rồi luôn dùng `startAtOperationTime`?",
				"body": (
					"1) Timestamp chỉ cho biết 'từ thời điểm nào', token xác định chính xác 'sau event nào' nên resume không bỏ sót hay lặp thừa ở ranh giới.\n"
					"2) Token do server sinh ra từ chính oplog, còn timestamp tự lưu ở app dễ lệch khi đồng hồ app khác đồng hồ cluster.\n"
					"3) `startAtOperationTime` hợp cho lần mở ĐẦU TIÊN khi chưa có token: ghi lại operationTime, chạy backfill, rồi mở stream từ mốc đó."
				),
				"fact": "Ngoại lệ: pipeline đổi hẳn (stream mới, không cần giữ ngữ nghĩa cũ) thì mở bằng `startAtOperationTime` là hợp lý.",
				"takeaway": "Có token thì dùng token; timestamp chỉ để khởi động lần đầu hoặc sau backfill.",
			},
		],
	},
	{
		"id": "mg_cs_images",
		"level": "adv",
		"title": "Change Streams: updateLookup vs Pre/Post Images (6.0+)",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "`updateLookup` đọc lại document ở thời điểm SAU này",
				"body": (
					"Mặc định event `update` chỉ mang `updateDescription` (phần delta). Với `fullDocument: 'updateLookup'`, server tra cứu bản majority-committed HIỆN TẠI của document rồi gắn vào event.\n"
					"Đó không phải bản ngay sau lần update của event: nếu document bị sửa tiếp thì thấy bản mới hơn, nếu đã bị xoá thì `fullDocument` là `null`. Mỗi event còn tốn thêm một lần đọc."
				),
				"code": "db.orders.watch([], { fullDocument: 'updateLookup' })",
				"takeaway": "`updateLookup` cho 'trạng thái mới nhất', không phải 'ảnh tại thời điểm event'.",
			},
			{
				"tag": "Nâng cao",
				"heading": "Pre/Post images: ảnh trước và sau đúng thời điểm (MongoDB 6.0+)",
				"body": (
					"1) Bật trên collection: `collMod` với `changeStreamPreAndPostImages: { enabled: true }` (hoặc lúc tạo collection). Phải bật TRƯỚC các update/delete cần chụp.\n"
					"2) Khi watch: `fullDocument: 'whenAvailable' | 'required'` cho post-image, `fullDocumentBeforeChange: 'whenAvailable' | 'required'` cho pre-image. `required` báo lỗi nếu ảnh không còn, `whenAvailable` trả null.\n"
					"3) Pre-image nằm trong `config.system.preimages`, bị xoá nền bất đồng bộ."
				),
				"code": (
					"db.runCommand({ collMod: 'orders', changeStreamPreAndPostImages: { enabled: true } })\n"
					"db.orders.watch([], {\n"
					"  fullDocument: 'whenAvailable',\n"
					"  fullDocumentBeforeChange: 'whenAvailable'\n"
					"})"
				),
				"fact": "Mặc định ảnh giữ đến khi event tương ứng rời khỏi oplog; có thể đặt tối thiểu bằng cluster parameter `changeStreamOptions.preAndPostImages.expireAfterSeconds`. Đặt thấp hơn lag của consumer thì consumer mất ảnh.",
				"takeaway": "Cần diff trước/sau hoặc xử lý delete có ngữ cảnh thì bật pre/post images; chỉ cần bản mới nhất thì `updateLookup` đủ.",
			},
			{
				"tag": "Why-Not",
				"heading": "Hỏi ngược: Sao không bật pre/post images cho mọi collection cho chắc?",
				"body": (
					"1) Chi phí ghi: mỗi update/delete trên collection đã bật phải lưu thêm pre-image vào `config.system.preimages`, tăng I/O và dung lượng.\n"
					"2) Phình dung lượng: collection `config.system.preimages` phình to nếu consumer chậm hoặc không đặt `expireAfterSeconds`; theo dõi bằng `db.system.preimages.totalSize()` trong database `config`.\n"
					"3) `required` biến thiếu ảnh thành lỗi làm dừng stream, nên consumer phải thật sự cần ảnh mới dùng chế độ này."
				),
				"fact": "Ngoại lệ: collection audit/đồng bộ search cần before/after, tần suất ghi vừa phải thì bật chọn lọc là đáng giá.",
				"takeaway": "Bật theo từng collection cần thiết, đặt `expireAfterSeconds` lớn hơn lag tối đa của consumer cộng đệm.",
			},
		],
	},
	{
		"id": "mg_cs_consumer",
		"level": "adv",
		"title": "Consumer Change Stream: at-least-once, checkpoint nguyên tử & scale",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "Thứ tự lưu token quyết định mất event hay trùng event",
				"body": (
					"1) Lưu token TRƯỚC khi xử lý: crash giữa chừng thì lần resume sau bỏ qua event đó, tức at-most-once, MẤT dữ liệu.\n"
					"2) Xử lý XONG rồi mới lưu token: crash giữa chừng thì event được giao lại, tức at-least-once, có thể TRÙNG.\n"
					"Chọn cách 2 và làm hiệu ứng idempotent: upsert theo `documentKey._id`, hoặc so version, hoặc ghi dấu event đã áp."
				),
				"code": (
					"for (const ev of cursor) {            // pseudo-code vòng lặp\n"
					"  applyIdempotent(ev)                  // upsert / so version\n"
					"  saveToken(ev._id)                    // sau khi xong hiệu ứng\n"
					"}"
				),
				"takeaway": "Thà xử lý hai lần (idempotent) còn hơn không xử lý lần nào.",
			},
			{
				"tag": "Nâng cao",
				"heading": "Checkpoint nguyên tử với hiệu ứng",
				"body": (
					"Nếu hiệu ứng cũng ghi vào MongoDB, đặt hiệu ứng và token vào cùng một transaction (hoặc cùng một document bằng một `updateOne`). Khi đó 'xong việc' và 'đã đánh dấu' không thể tách nhau: crash thì cả hai cùng huỷ.\n"
					"Hiệu ứng ra hệ ngoài (HTTP, Kafka) không nằm trong transaction DB: cần idempotency key phía nhận, vì ghi checkpoint và gọi ngoài vẫn có thể tách nhau."
				),
				"code": (
					"session.withTransaction(() => {\n"
					"  const s = session.getDatabase('app')\n"
					"  s.balances.updateOne({ _id: ev.documentKey._id }, { $inc: { total: delta } })\n"
					"  s.cdc_checkpoints.updateOne({ _id: 'bal' }, { $set: { token: ev._id } }, { upsert: true })\n"
					"})"
				),
				"takeaway": "Hiệu ứng và checkpoint cùng một đơn vị nguyên tử, hoặc hiệu ứng phải idempotent.",
			},
			{
				"tag": "Scale",
				"heading": "Scale consumer: mỗi stream là một cursor và nhận MỌI event",
				"body": (
					"1) Mỗi change stream giữ một kết nối chờ `getMore`. Số stream đang mở vượt kích thước connection pool thì sinh độ trễ thông báo, nên pool phải lớn hơn số stream.\n"
					"2) Mở N stream giống nhau KHÔNG chia việc: mỗi stream nhận đủ event. Muốn chia việc: một reader đẩy vào queue phân vùng theo `documentKey`, hoặc mỗi worker mở stream với `$match` theo tenant/khoảng key riêng.\n"
					"3) Sharded cluster: change stream có tổng thứ tự nhờ global logical clock, nhưng shard 'lạnh' làm tăng độ trễ vì mongos phải hỏi từng shard; giảm bằng `periodicNoopIntervalSecs`."
				),
				"takeaway": "Chia việc theo key để giữ thứ tự trong cùng key; đừng nhân bản stream để scale.",
			},
		],
	},
	{
		"id": "mg_outbox_cdc",
		"level": "adv",
		"title": "Outbox Collection: Change Stream hay Polling?",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "Dual-write và cách thoát bằng Outbox",
				"body": (
					"Ghi order vào MongoDB rồi publish lên Kafka là hai hệ thống, crash ở giữa thì mất hoặc lệch event (dual-write).\n"
					"Outbox: trong CÙNG một transaction ghi order và một document `outbox` mô tả event. Một relay riêng đọc `outbox` rồi publish; tin nhắn đến broker là at-least-once nên consumer phải idempotent."
				),
				"code": (
					"session.withTransaction(() => {\n"
					"  const d = session.getDatabase('shop')\n"
					"  d.orders.insertOne({ _id: id, status: 'NEW' })\n"
					"  d.outbox.insertOne({ _id: id, type: 'order.created', sentAt: null })\n"
					"})"
				),
				"takeaway": "Dữ liệu nghiệp vụ và ý định phát event commit cùng nhau; việc gửi đi để relay lo.",
			},
			{
				"tag": "Nâng cao",
				"heading": "Relay bằng Polling hay Change Stream",
				"body": (
					"Polling: `find({ sentAt: null }).sort({ _id: 1 }).limit(100)` theo chu kỳ. Đơn giản, không phụ thuộc oplog, nhưng độ trễ bằng chu kỳ và tốn truy vấn khi rảnh; cần index như `{ sentAt: 1, _id: 1 }`.\n"
					"Change stream trên `outbox` (lọc `operationType: 'insert'`): độ trễ thấp, không quét; đổi lại cần replica set, lưu token và còn phụ thuộc oplog window.\n"
					"Thực tế an toàn: change stream cho độ trễ thấp CỘNG một job quét định kỳ vớt các dòng `sentAt: null` bị sót."
				),
				"diagram": (
					"order+outbox --(1 tx)--> MongoDB\n"
					"     MongoDB --change stream--> Relay --> Broker\n"
					"     MongoDB <--sweeper (sentAt:null)-- Relay"
				),
				"takeaway": "Change stream là đường nhanh, polling là lưới an toàn; dùng cả hai cho độ tin cậy.",
			},
			{
				"tag": "Vận hành",
				"heading": "Gửi trước, đánh dấu sau, rồi dọn outbox",
				"body": (
					"1) Relay publish xong mới set `sentAt`: crash giữa chừng chỉ gây gửi trùng, không gây mất event.\n"
					"2) Outbox không được phình mãi: TTL index trên `sentAt` (`expireAfterSeconds`) chỉ xoá các dòng ĐÃ gửi, vì document không có giá trị Date ở field đó thì không bao giờ hết hạn.\n"
					"3) Event nên mang khoá idempotency ổn định (chính `_id` của outbox) để consumer dedupe."
				),
				"code": "db.outbox.createIndex({ sentAt: 1 }, { expireAfterSeconds: 7 * 24 * 60 * 60 })",
				"takeaway": "Publish trước, đánh dấu sau; dọn bằng TTL trên mốc thời gian đã gửi.",
			},
		],
	},
	{
		"id": "mg_ttl_lifecycle",
		"level": "mid",
		"title": "TTL, Capped & Time Series: dọn dữ liệu theo vòng đời",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "TTL Index: những điều tài liệu chốt rõ",
				"body": (
					"1) Chỉ index MỘT field kiểu Date (hoặc mảng Date); compound index bỏ qua `expireAfterSeconds`; `_id` không hỗ trợ TTL.\n"
					"2) Tác vụ nền chạy mỗi 60 giây, chạy một luồng; mỗi lượt dừng ở 50000 document hoặc 1 giây cho mỗi index. Xoá luôn có thể trễ, nhất là khi tồn đọng lớn.\n"
					"3) Chỉ primary xoá, secondary chép lại thao tác xoá. `expireAfterSeconds: 0` kèm field `expiresAt` cho hết hạn đúng một thời điểm.\n"
					"4) Đổi `expireAfterSeconds` bằng `collMod`, không dùng `createIndex`."
				),
				"code": (
					"db.sessions.createIndex({ expiresAt: 1 }, { expireAfterSeconds: 0 })\n"
					"db.runCommand({ collMod: 'sessions', index: { keyPattern: { expiresAt: 1 }, expireAfterSeconds: 3600 } })"
				),
				"takeaway": "TTL là dọn rác nền, không phải bộ đếm giờ chính xác; vẫn lọc `expiresAt > now` khi đọc.",
			},
			{
				"tag": "Nâng cao",
				"heading": "Capped vs TTL vs Time Series",
				"body": (
					"Capped: kích thước cố định, ghi đè bản cũ nhất theo thứ tự chèn; ghi bị tuần tự hoá, không shard được, không ghi trong transaction. Tài liệu khuyên cân nhắc TTL trước.\n"
					"Time Series (5.0+): bucket tự động; `expireAfterSeconds` đặt ở mức collection, một bucket bị xoá khi MỌI document trong bucket đã hết hạn nên có độ trễ; span của bucket phụ thuộc `granularity`.\n"
					"TTL thường: linh hoạt nhất cho collection thường có field Date."
				),
				"code": (
					"db.createCollection('metrics', {\n"
					"  timeseries: { timeField: 'ts', metaField: 'deviceId', granularity: 'minutes' },\n"
					"  expireAfterSeconds: 30 * 24 * 60 * 60\n"
					"})"
				),
				"takeaway": "Giữ theo tuổi dùng TTL hoặc Time Series; giữ theo dung lượng cố định mới nghĩ tới Capped.",
			},
			{
				"tag": "Thực tế",
				"heading": "Xoá hàng loạt theo lô và partition theo thời gian",
				"body": (
					"1) `deleteMany` một phát hàng trăm triệu document tạo oplog khổng lồ, ép cache và làm secondary tụt lại. Hãy xoá theo lô nhỏ theo khoảng `_id`, nghỉ giữa các lô và theo dõi replication lag.\n"
					"2) Dữ liệu cần xoá theo tháng: tách collection theo tháng rồi `drop()` cả collection, rẻ hơn nhiều so với xoá từng document.\n"
					"3) Archive trước khi xoá: sao chép sang kho lạnh, đếm lại, rồi mới xoá."
				),
				"code": (
					"let ids\n"
					"do {\n"
					"  ids = db.logs.find({ createdAt: { $lt: cutoff } }, { _id: 1 }).limit(1000).toArray().map(d => d._id)\n"
					"  if (ids.length) db.logs.deleteMany({ _id: { $in: ids } })\n"
					"} while (ids.length)"
				),
				"takeaway": "Xoá lô nhỏ có nghỉ, hoặc drop theo partition; đừng `deleteMany` khổng lồ giờ cao điểm.",
			},
		],
	},
	{
		"id": "mg_ops_runtime",
		"level": "adv",
		"title": "Ops: oplog, build index, profiler/killOp & backup",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "Kích thước oplog quyết định cửa sổ sống còn",
				"body": (
					"Oplog là capped collection; kích thước quyết định window. Ghi nhiều, bulk lớn hay xoá hàng loạt làm window co lại.\n"
					"Secondary hoặc change stream consumer tụt quá window thì không bắt kịp được (phải resync hoặc backfill).\n"
					"Chỉnh bằng `replSetResizeOplog` (kích thước tối thiểu 990MB, tuỳ chọn `minRetentionHours`); không dùng `collMod cappedSize` cho oplog."
				),
				"code": (
					"rs.printReplicationInfo()\n"
					"db.adminCommand({ replSetResizeOplog: 1, size: Double(20480), minRetentionHours: 24 })"
				),
				"takeaway": "Đo oplog window theo giờ cao điểm, không theo giờ rảnh.",
			},
			{
				"tag": "Nâng cao",
				"heading": "Build index trên collection đang chạy",
				"body": (
					"1) FCV 4.2 trở lên: build chỉ giữ khoá độc quyền ở đầu và cuối, phần giữa nhường cho đọc/ghi xen kẽ. Vẫn tốn CPU, I/O và cache nên làm giờ thấp điểm.\n"
					"2) Từ 4.4 index build chạy đồng thời trên mọi member mang dữ liệu; primary chỉ commit khi đủ `commitQuorum` (mặc định `votingMembers`).\n"
					"3) KHÔNG `killOp` một index build trong replica set; dừng bằng `dropIndexes` trên primary."
				),
				"code": "db.orders.createIndex({ tenantId: 1, createdAt: -1, total: 1 }, { commitQuorum: 'majority' })",
				"takeaway": "Build index là thao tác nặng có kế hoạch; muốn dừng thì `dropIndexes`, không `killOp`.",
			},
			{
				"tag": "Debug Prod",
				"heading": "Profiler, currentOp, killOp: thứ tự điều tra",
				"body": (
					"1) `db.setProfilingLevel(1, { slowms: 100 })` ghi thao tác chậm vào `system.profile` (mặc định ngưỡng 100ms).\n"
					"2) `$currentOp` lọc `secs_running` để thấy thao tác đang kẹt, xem `planSummary` (COLLSCAN?) và `ns`.\n"
					"3) `killOp` chỉ cho thao tác do client khởi tạo, tuyệt đối không cho tác vụ nội bộ.\n"
					"4) Phòng ngừa: đặt `maxTimeMS` cho truy vấn người dùng."
				),
				"code": (
					"db.getSiblingDB('admin').aggregate([\n"
					"  { $currentOp: { allUsers: true } },\n"
					"  { $match: { secs_running: { $gt: 5 } } }\n"
					"])\n"
					"db.adminCommand({ killOp: 1, op: 12345 })"
				),
				"takeaway": "Đo (profiler) -> tìm (currentOp) -> chặn (maxTimeMS) -> cuối cùng mới killOp.",
			},
			{
				"tag": "Thực tế",
				"heading": "collMod, compact và backup cơ bản",
				"body": (
					"1) `collMod` đổi `expireAfterSeconds`, validator, bật pre/post images, resize capped (`cappedSize`, `cappedMax`, từ 6.0).\n"
					"2) `compact` trả không gian về hệ điều hành cho collection phân mảnh nhưng nặng I/O: chưa xác minh chi tiết theo từng phiên bản, đọc tài liệu đúng phiên bản trước khi chạy và thử trên secondary.\n"
					"3) Backup: `mongodump --oplog` thu oplog trong lúc dump để restore về đúng khoảnh khắc dump xong (`mongorestore --oplogReplay`; không phải point-in-time tuỳ ý). Hoặc snapshot filesystem.\n"
					"4) Backup chưa thử restore thì coi như chưa có backup."
				),
				"takeaway": "Lịch restore thử định kỳ quan trọng hơn lịch backup.",
			},
		],
	},
	{
		"id": "mg_rw_causal",
		"level": "mid",
		"title": "Read/Write Concern & Causal Consistency",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "Ba câu hỏi: ghi bền chưa, đọc cái gì, đọc có mới không",
				"body": (
					"1) Write concern: bao nhiêu member xác nhận trước khi báo xong. Từ 5.0 mặc định ngầm là `w: majority` (trừ trường hợp replica set có arbiter mà số node mang dữ liệu không vượt đa số voting thì là `w: 1`).\n"
					"2) Read concern mặc định `local`: trả dữ liệu node đang có, có thể bị rollback. `majority` chỉ trả dữ liệu đã được đa số xác nhận.\n"
					"3) `majority` KHÔNG có nghĩa là mới nhất: nó có thể cũ hơn so với những gì primary vừa ghi."
				),
				"code": "db.payments.find({ orderId }).readConcern('majority')",
				"takeaway": "Bền (write) và thấy được (read) là hai trục độc lập; đọc lại chính mình cần cả hai đúng.",
			},
			{
				"tag": "Nâng cao",
				"heading": "Causal consistency: đọc thấy ghi của chính mình kể cả từ secondary",
				"body": (
					"Trong session có causal consistency: read-your-writes, monotonic reads, monotonic writes và writes-follow-reads, dựa trên cluster time và operation time.\n"
					"Đủ cả bốn đảm bảo CHỈ khi read dùng `majority` và write dùng `majority`. Với `w: 1` vẫn có thể causal nhưng ghi có thể bị rollback.\n"
					"Phải dùng chung một session (hoặc chuyển operationTime/clusterTime sang session khác); hai client không chung session thì không có đảm bảo."
				),
				"code": (
					"const s = db.getMongo().startSession({ causalConsistency: true })\n"
					"const o = s.getDatabase('shop').orders\n"
					"o.insertOne(order, { writeConcern: { w: 'majority' } })\n"
					"o.find({ _id: order._id }).readPref('secondary').readConcern('majority')"
				),
				"fact": "Trong `mongosh`, `startSession()` bật causal consistency mặc định; mức mặc định của từng driver khác nhau, chưa xác minh, hãy đặt tường minh.",
				"takeaway": "Cần đọc lại ghi từ secondary: session causal + `w: majority` + `readConcern: majority`.",
			},
			{
				"tag": "Retry",
				"heading": "Retryable writes không phải transaction",
				"body": (
					"1) Retryable writes: driver tự thử lại MỘT lần một thao tác ghi đơn lẻ khi gặp lỗi mạng tạm thời hoặc election, dùng transaction number để server không áp hai lần. Cần write concern có xác nhận (không phải `w: 0`).\n"
					"2) Không áp dụng cho `updateMany`/`deleteMany` trong bulk, và từng ghi BÊN TRONG transaction không tự retry lẻ.\n"
					"3) Nếu đặt `timeoutMS`, driver có thể thử nhiều lần cho tới khi hết hạn."
				),
				"takeaway": "Retryable writes bảo vệ từng ghi đơn; nhiều document cần nguyên tử thì dùng transaction.",
			},
		],
	},
	{
		"id": "mg_tx_retry",
		"level": "adv",
		"title": "Transaction: thời hạn, WriteConflict & vòng retry đúng",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "Transaction sống ngắn: giới hạn 60 giây và những kẻ chờ phía sau",
				"body": (
					"1) `transactionLifetimeLimitSeconds` mặc định 60 giây; transaction quá hạn bị abort bởi tiến trình dọn định kỳ.\n"
					"2) Mỗi entry oplog vẫn phải trong 16MB, nhưng tổng transaction không còn bị giới hạn 16MB vì được tách nhiều entry.\n"
					"3) DDL đang chờ sau một transaction sẽ chặn các transaction mới trên cùng collection; các transaction đó abort sau `maxTransactionLockRequestTimeoutMillis`."
				),
				"code": "db.adminCommand({ getParameter: 1, transactionLifetimeLimitSeconds: 1 })",
				"takeaway": "Transaction dài giữ snapshot và cache; thiết kế job dài theo lô nhỏ, không dựa vào việc nới giới hạn.",
			},
			{
				"tag": "Nâng cao",
				"heading": "WriteConflict và hai nhãn lỗi cần nhớ",
				"body": (
					"1) Một ghi NGOÀI transaction sửa document mà transaction sau đó cũng sửa: transaction abort vì WriteConflict. Ngược lại nếu transaction đã giữ lock, ghi bên ngoài chờ tới khi nó kết thúc.\n"
					"2) `TransientTransactionError`: thử lại TOÀN BỘ transaction.\n"
					"3) `UnknownTransactionCommitResult`: chỉ thử lại lệnh COMMIT (không chạy lại các thao tác), vì commit có thể đã thành công.\n"
					"Commit/abort được driver thử lại một lần ngay cả khi `retryWrites` là false."
				),
				"takeaway": "Nhãn lỗi quyết định cách thử lại: Transient thì cả transaction, Unknown commit thì chỉ commit.",
			},
			{
				"tag": "Thực tế",
				"heading": "Vòng retry đúng và callback phải idempotent",
				"body": (
					"1) `withTransaction` (callback API) tự thử lại cả hai loại nhãn. Core API (`startTransaction`/`commit`) thì ứng dụng tự viết.\n"
					"2) Callback có thể chạy nhiều lần: KHÔNG gửi email, gọi HTTP, ghi file bên trong. Việc đó đặt sau commit hoặc đi qua outbox.\n"
					"3) Chỉ retry theo nhãn, giới hạn số lần, có nghỉ ngẫu nhiên; lỗi nghiệp vụ (DuplicateKey, validation) ném thẳng lên."
				),
				"code": (
					"for (let i = 0; i < 5; i++) {\n"
					"  s.startTransaction()\n"
					"  try { work(); } catch (e) {\n"
					"    s.abortTransaction()\n"
					"    if (e.errorLabels?.includes('TransientTransactionError')) continue\n"
					"    throw e\n"
					"  }\n"
					"  return s.commitTransaction()\n"
					"}"
				),
				"takeaway": "Retry theo nhãn, có giới hạn, callback không có tác dụng phụ ngoài DB.",
			},
		],
	},
]

SHORTS = [
	{
		"id": "mgs14",
		"title": "Resume token: resumeAfter vs startAfter",
		"core": "Cả hai nhận nguyên `_id` của event; resumeAfter không dùng được sau invalidate, startAfter mở stream mới nên đi tiếp được.",
		"analogy": "Dấu trang trong sách: resumeAfter chỉ mở lại đúng cuốn còn nguyên; startAfter cho phép lấy cuốn mới rồi đọc tiếp từ dấu đó.",
		"one_liner": "Lưu cả `_id` của event và ưu tiên startAfter; token chỉ sống khi vị trí đó còn nằm trong oplog.",
	},
	{
		"id": "mgs15",
		"title": "Pre/Post Images (6.0+)",
		"core": "collMod changeStreamPreAndPostImages rồi watch với fullDocumentBeforeChange và fullDocument để nhận ảnh trước/sau đúng thời điểm.",
		"analogy": "Máy ảnh chụp trước và sau mỗi lần sửa nhà, khác với việc đến sau rồi mới chụp cảnh hiện tại (updateLookup).",
		"one_liner": "Cần diff hoặc ngữ cảnh khi delete thì bật pre/post images; chỉ cần trạng thái mới nhất thì updateLookup đủ.",
	},
	{
		"id": "mgs16",
		"title": "TTL backlog: xoá bằng một luồng",
		"core": "Tác vụ TTL chạy một luồng, mỗi lượt dừng ở 50000 document hoặc 1 giây cho mỗi index nên backlog lớn xoá lâu hơn dự đoán.",
		"analogy": "Một nhân viên dọn cả toà nhà, mỗi tầng chỉ dọn một giờ rồi sang tầng khác; tầng bẩn nhất phải chờ vòng sau.",
		"one_liner": "Bật TTL lần đầu trên collection tồn đọng khổng lồ có thể kéo I/O; hãy xoá lô nhỏ trước, theo dõi metrics.ttl.",
	},
	{
		"id": "mgs17",
		"title": "Retryable writes vs retry transaction",
		"core": "Retryable writes tự thử lại MỘT lần cho ghi đơn lẻ; ghi trong transaction không tự retry, phải retry cả transaction theo nhãn lỗi.",
		"analogy": "Gửi thư lỗi mạng thì bưu điện gửi lại một lần; còn cả gói hợp đồng nhiều trang bị hỏng thì phải làm lại cả gói.",
		"one_liner": "TransientTransactionError thử lại cả transaction; UnknownTransactionCommitResult chỉ thử lại lệnh commit.",
	},
	{
		"id": "mgs18",
		"title": "Causal consistency cần majority hai đầu",
		"core": "Đủ bốn đảm bảo (read-your-writes, monotonic reads/writes, writes-follow-reads) chỉ khi read dùng majority và write dùng majority.",
		"analogy": "Sổ ghi chung của nhóm: chỉ khi mọi người đều ký xác nhận (majority) thì ai đọc cũng thấy dòng bạn vừa ghi.",
		"one_liner": "Đọc secondary mà muốn thấy ghi của chính mình: cùng session causal, w majority, readConcern majority.",
	},
	{
		"id": "mgs19",
		"title": "Outbox: Change Stream + sweeper",
		"core": "Change stream trên outbox cho độ trễ thấp, job quét sentAt null định kỳ vớt các dòng bị sót do token hết hạn hay lỗi relay.",
		"analogy": "Chuông cửa báo ngay khi có khách (change stream), kèm lượt tuần tra định kỳ phòng chuông hỏng (sweeper).",
		"one_liner": "Publish trước, đánh dấu sentAt sau; consumer idempotent vì giao tin là at-least-once.",
	},
]

FACTS = [
	{
		"kind": "FACT",
		"title": "mongosh không tự resume change stream",
		"body": "Driver chính thức thử resume MỘT lần sau lỗi tạm thời; mongosh thì không tự resume nên vòng lặp tự viết phải bắt lỗi rồi mở lại bằng token.",
		"tip": "Script vận hành bằng mongosh cần tự lưu token và tự mở lại stream khi vòng lặp bị ngắt.",
	},
	{
		"kind": "TIP",
		"title": "Theo dõi TTL bằng serverStatus",
		"body": "db.serverStatus().metrics.ttl có passes và subPasses, cho biết tác vụ TTL đã chạy bao nhiêu lượt; thấy số lượt tăng mà document hết hạn vẫn còn thì nghi backlog lớn hoặc đĩa bận.",
		"tip": "Đặt cảnh báo khi số document quá hạn (đếm theo expiresAt) tăng liên tục thay vì chỉ tin vào index TTL.",
	},
]

QUIZZES = [
	{
		"id": "mgq_cs_token_expired",
		"topic": "Change Streams, Outbox & CDC",
		"q": "Consumer change stream ngừng 2 ngày trong khi oplog window của cluster chỉ vài giờ; mở lại bằng token đã lưu thì bị từ chối. Cách xử lý đúng là gì?",
		"options": [
			"Token không còn trong oplog nên không resume được; backfill bằng snapshot dữ liệu rồi mở stream mới từ thời điểm hiện tại",
			"Đổi `resumeAfter` thành `startAfter`, vì `startAfter` đọc được cả phần lịch sử đã bị oplog xoá khỏi cluster và bù lại cho bạn",
			"Thêm `fullDocument: 'updateLookup'` để server dựng lại các event cũ từ trạng thái hiện tại của từng document đã đổi",
			"Tăng `maxAwaitTimeMS` lên vài phút để server có đủ thời gian tìm lại vị trí token trong collection gốc của dữ liệu",
		],
		"answer": 0,
		"explain": "Token chỉ là con trỏ vào oplog; oplog đã quay vòng qua điểm đó thì không còn gì để đọc. `startAfter` chỉ khác `resumeAfter` ở khả năng đi tiếp sau invalidate, không tạo lại lịch sử. `updateLookup` chỉ điền thêm document hiện tại cho event có sẵn; `maxAwaitTimeMS` chỉ là thời gian server chờ event mới.",
	},
	{
		"id": "mgq_ttl_compound",
		"topic": "Ops, TTL & Data Lifecycle",
		"q": "Index `{ createdAt: 1, tenantId: 1 }` được tạo với `expireAfterSeconds: 3600` nhưng document cũ không bao giờ bị xoá. Nguyên nhân khả dĩ nhất là gì?",
		"options": [
			"Compound index không hỗ trợ TTL nên option `expireAfterSeconds` bị bỏ qua; cần một index đơn trên `createdAt`",
			"Tác vụ TTL chỉ chạy trên secondary nên primary không xoá được; phải bật `readPreference: secondary` khi tạo index để kích hoạt",
			"`expireAfterSeconds` phải lớn hơn chu kỳ 60 giây nhân số document cần xoá, nếu thấp hơn thì tác vụ nền tự tắt đi",
			"TTL chỉ nhận field là chuỗi ISO 8601; kiểu Date bị bỏ qua vì không thể so sánh trực tiếp với giờ của hệ điều hành",
		],
		"answer": 0,
		"explain": "TTL là index đơn trên field Date (hoặc mảng Date); compound index bỏ qua `expireAfterSeconds`. Tác vụ TTL xoá trên primary, không phải secondary. Giá trị `expireAfterSeconds` không liên quan đến số document, và field phải là Date chứ không phải chuỗi.",
	},
	{
		"id": "mgq_tx_unknown_commit",
		"topic": "Transaction & Consistency",
		"q": "Khi dùng core transaction API, lệnh commit trả lỗi mang nhãn `UnknownTransactionCommitResult`. Cách xử lý đúng là gì?",
		"options": [
			"Thử lại riêng lệnh commit, vì commit có thể đã thành công ở server và việc chạy lại các thao tác có nguy cơ áp hai lần",
			"Chạy lại toàn bộ transaction từ `startTransaction`, vì mọi lỗi mạng khi commit đều có nghĩa là thao tác chưa hề được áp dụng",
			"Gọi `abortTransaction` rồi báo thành công cho người dùng, vì sau lỗi commit server luôn tự huỷ transaction đang dang dở",
			"Đổi write concern sang `w: 1` rồi commit lại, vì `w: majority` mới là thứ gây ra kết quả không xác định này",
		],
		"answer": 0,
		"explain": "Nhãn Unknown nghĩa là không biết commit đã xong chưa, nên chỉ retry lệnh commit (nó idempotent). Chạy lại cả transaction là cách của nhãn `TransientTransactionError`. Abort sau commit không xác định có thể mâu thuẫn với kết quả thật, và hạ write concern làm giảm độ bền chứ không xoá được sự không chắc chắn.",
	},
	{
		"id": "mgq_causal_secondary",
		"topic": "Transaction & Consistency",
		"q": "API vừa ghi đơn xong rồi đọc lại từ secondary nhưng đôi khi không thấy đơn đó. Cấu hình nào cho đảm bảo đọc thấy ghi của chính mình mà vẫn bền?",
		"options": [
			"Cùng một session có causal consistency, ghi `w: majority` và đọc `readConcern: majority` kèm readPreference secondary",
			"Chỉ đặt `readPreference: secondaryPreferred` cho mọi truy vấn đọc, vì secondary đồng bộ gần như tức thời với primary",
			"Chỉ đặt `w: majority` khi ghi và đọc ở các client khác nhau không chung session; ghi bền là đủ để mọi nơi đều thấy ngay",
			"Tăng `wtimeout` lên vài chục giây để mọi lần ghi luôn chờ cho tới khi toàn bộ secondary đã chép xong dữ liệu",
		],
		"answer": 0,
		"explain": "Causal consistency dựa trên session và chỉ đủ bốn đảm bảo khi read và write cùng dùng majority. Secondary luôn có độ trễ sao chép. Ghi `majority` đơn lẻ không giúp một client khác đọc thấy ngay, và `wtimeout` chỉ giới hạn thời gian chờ ghi chứ không làm secondary đuổi kịp.",
	},
	{
		"id": "mgq_cs_updatelookup_delete",
		"topic": "Change Streams, Outbox & CDC",
		"q": "Event `update` đến với `fullDocument: null` dù bạn mở stream bằng `fullDocument: 'updateLookup'`. Lý do thường gặp nhất là gì?",
		"options": [
			"Document đã bị xoá trước khi server kịp tra cứu, vì updateLookup đọc bản hiện tại chứ không phải bản ngay sau update",
			"Stream đang chạy trên secondary nên server không đọc được document và luôn trả null cho mọi event update của collection",
			"Collection chưa bật `changeStreamPreAndPostImages` nên updateLookup tự động bị vô hiệu và trả null thay cho document",
			"Trường `updateDescription` đã chứa đủ dữ liệu nên server chủ động bỏ qua việc tra cứu để tiết kiệm một lần đọc",
		],
		"answer": 0,
		"explain": "`updateLookup` tra cứu bản majority-committed hiện tại, nên có thể null nếu document đã bị xoá hoặc là bản mới hơn so với event. Nó không cần pre/post images (đó là tính năng riêng từ 6.0) và không phụ thuộc secondary hay `updateDescription`. Muốn ảnh đúng thời điểm thì dùng post-image.",
	},
	{
		"id": "mgq_ops_kill_index_build",
		"topic": "Ops, TTL & Data Lifecycle",
		"q": "Một lệnh `createIndex` lớn đang làm cluster chậm trong giờ cao điểm trên replica set. Cách dừng được khuyến nghị là gì?",
		"options": [
			"Chạy `dropIndexes` cho index đang build trên primary; không dùng `killOp` với index build trong replica set",
			"Lấy opid từ `$currentOp` rồi `killOp` trên từng secondary, vì mỗi node build độc lập nên phải dừng từng node một",
			"Restart toàn bộ mongod bằng `kill -9` để tiến trình build bị huỷ ngay, sau đó khởi động lại với cờ tắt build index",
			"Đặt `maxTimeMS` thấp cho lệnh đang chạy bằng `setParameter` để server tự cắt build khi quá hạn mà không cần dọn",
		],
		"answer": 0,
		"explain": "Tài liệu nêu rõ không `killOp` index build trong replica set hoặc sharded cluster; dùng `dropIndexes` trên primary. Dừng từng secondary làm lệch quá trình commit chung, `kill -9` gây khởi động lại phục hồi nặng nề, và `maxTimeMS` không áp dụng được ngược lên lệnh đã chạy.",
	},
]

TWISTS = [
	{
		"id": "tw_cs_updatelookup_null",
		"topic": "Change Streams, Outbox & CDC",
		"scenario": "Consumer đồng bộ MongoDB sang Elasticsearch dùng `fullDocument: 'updateLookup'`. Thỉnh thoảng nó crash với lỗi null khi đọc `ev.fullDocument.title` ở event update, dù không có bug rõ ràng trong code.",
		"options": [
			"Document bị xoá ngay sau lần update nên tra cứu trả null; xử lý null (bỏ qua, event delete sẽ đến) hoặc dùng post-image từ 6.0",
			"Change stream đôi khi bỏ sót event update nên field `fullDocument` không được điền; cần mở thêm một stream song song rồi gộp hai nguồn để bù",
			"Elasticsearch trả null cho các field chưa được ánh xạ nên lỗi nằm ở phía index mới chứ không phải ở event của MongoDB",
			"Resume token đã quá cũ nên server không điền `fullDocument` nữa; hãy làm mới token bằng `startAtOperationTime` mỗi giờ",
		],
		"answer": 0,
		"why": "`updateLookup` đọc bản hiện tại; cập nhật rồi xoá nhanh thì tra cứu ra null. Event delete sẽ đến sau, nên bỏ qua event update thiếu document là an toàn. Change stream không bỏ sót event, và độ cũ của token không ảnh hưởng đến `fullDocument`.",
		"interview_say": "updateLookup trả bản majority-committed hiện tại, có thể là null hoặc mới hơn event; cần ảnh đúng thời điểm thì bật post-image bằng changeStreamPreAndPostImages.",
	},
	{
		"id": "tw_ttl_backlog",
		"topic": "Ops, TTL & Data Lifecycle",
		"scenario": "Sau khi import lại 300 triệu document đã quá hạn vào collection có TTL index, CPU và I/O tăng kéo dài, document hết hạn vẫn còn nhiều giờ sau đó, và secondary tụt lại phía sau.",
		"options": [
			"TTL xoá bằng một luồng với giới hạn mỗi lượt, nên backlog lớn xoá lâu và sinh nhiều oplog; hãy xoá lô có kiểm soát trước",
			"TTL index bị hỏng sau import nên không còn tác dụng; cần drop rồi tạo lại index, khi đó toàn bộ backlog biến mất ngay lập tức",
			"Secondary chặn việc xoá của primary vì tác vụ TTL phải chờ mọi member xác nhận từng document trước khi chuyển sang document kế tiếp",
			"Giá trị `expireAfterSeconds` quá nhỏ làm index tự vô hiệu; đặt lớn hơn 60 giây thì tác vụ nền sẽ xoá nhanh hơn rõ rệt",
		],
		"answer": 0,
		"why": "TTL là tác vụ nền một luồng, giới hạn mỗi lượt theo số document và thời gian, rồi sang index tiếp theo. Backlog khổng lồ vừa xoá chậm vừa sinh oplog làm secondary tụt. Xoá lô nhỏ thủ công trước hoặc tách partition. Drop-tạo lại index không xoá được gì, và primary không chờ từng document được xác nhận.",
		"interview_say": "TTL không phải bộ đếm giờ chính xác; backlog lớn phải xoá có kiểm soát và theo dõi replication lag, oplog window.",
	},
	{
		"id": "tw_tx_callback_email",
		"topic": "Transaction & Consistency",
		"scenario": "Checkout dùng `withTransaction`. Trong callback sau khi ghi đơn có gọi `sendConfirmationEmail()`. Giờ cao điểm một số khách nhận 2-3 email xác nhận cho cùng một đơn.",
		"options": [
			"Callback chạy lại khi gặp TransientTransactionError nên email gửi nhiều lần; chuyển việc gửi sang sau commit hoặc qua outbox",
			"Driver gửi trùng lệnh commit nhiều lần do retryWrites và mỗi lần commit đều kích hoạt lại hàm gửi mail trong callback",
			"Khách bấm đặt hàng nhiều lần vì transaction giữ khoá quá lâu; hãy giảm `transactionLifetimeLimitSeconds` xuống để chặn lại",
			"Email provider có hàng đợi riêng nên tự lặp lại thư; không liên quan tới transaction và không cần đổi gì ở phía ứng dụng",
		],
		"answer": 0,
		"why": "Callback API có thể gọi callback nhiều lần khi retry; tác dụng phụ ngoài DB (email, HTTP) bị lặp theo. Đặt các việc đó sau khi commit thành công hoặc ghi vào outbox trong cùng transaction rồi relay lo. Retry commit của driver không chạy lại callback.",
		"interview_say": "Callback của withTransaction phải thuần DB và idempotent; side effect đi qua outbox sau commit.",
	},
]

WHYNOTS = [
	{
		"id": "wn_cs_updatelookup_all",
		"topic": "Change Streams, Outbox & CDC",
		"tag": "Change Stream",
		"q": "Tại sao không dùng `fullDocument: 'updateLookup'` cho mọi consumer cho tiện, thay vì bật pre/post images?",
		"physics": "1) `updateLookup` tốn thêm một lần đọc cho mỗi event và trả bản majority-committed HIỆN TẠI, không phải bản ngay sau lần update đó; document bị xoá thì ra null.\n2) Tài liệu cảnh báo khi xoá nhanh hoặc lưu lượng tăng đột biến, dùng updateLookup cùng $match có thể gặp lỗi không tìm thấy resume token.",
		"senior": "Từ 6.0 dùng changeStreamPreAndPostImages với `fullDocument: 'whenAvailable'` cho ảnh đúng thời điểm; đặt `expireAfterSeconds` lớn hơn lag tối đa của consumer.",
		"exception": "Cụm cũ hơn 6.0 hoặc consumer chỉ cần bản mới nhất để làm mới cache thì updateLookup là đủ và rẻ hơn.",
	},
	{
		"id": "wn_cs_many_streams",
		"topic": "Change Streams, Outbox & CDC",
		"tag": "Change Stream",
		"q": "Tại sao không mở N change stream giống nhau để scale consumer như consumer group của Kafka?",
		"physics": "1) Mỗi change stream nhận ĐỦ mọi event, không chia việc; N stream nghĩa là N lần xử lý cùng một event.\n2) Mỗi stream giữ một kết nối chờ getMore; số stream vượt connection pool gây độ trễ thông báo.",
		"senior": "Một reader đẩy vào queue phân vùng theo documentKey để chia việc mà giữ thứ tự trong cùng key; hoặc mỗi worker mở stream với `$match` theo tenant riêng.",
		"exception": "Nhiều consumer độc lập với mục đích khác nhau (đồng bộ search, audit, cache) mỗi cái một stream riêng là đúng.",
	},
	{
		"id": "wn_ops_capped_log",
		"topic": "Ops, TTL & Data Lifecycle",
		"tag": "Lifecycle",
		"q": "Tại sao không dùng capped collection thay TTL index để giữ log cho gọn?",
		"physics": "1) Capped giữ theo DUNG LƯỢNG chứ không theo tuổi: ghi tăng đột biến thì log mới đẩy mất log cũ còn cần.\n2) Capped tuần tự hoá thao tác ghi nên đồng thời kém hơn, không shard được và không ghi được trong transaction.",
		"senior": "Dùng TTL index (hoặc time series collection với expireAfterSeconds) để giữ theo tuổi, kèm index cho truy vấn đọc.",
		"exception": "Bộ đệm vòng kích thước cố định, ít ghi đồng thời, cần đọc theo thứ tự chèn hoặc tail liên tục thì capped phù hợp.",
	},
	{
		"id": "wn_tx_raise_limit",
		"topic": "Transaction & Consistency",
		"tag": "Transaction",
		"q": "Tại sao không tăng `transactionLifetimeLimitSeconds` để các transaction dài chạy cho xong?",
		"physics": "1) Giới hạn mặc định 60 giây là phanh an toàn: transaction giữ snapshot và dữ liệu trong WiredTiger cache, càng lâu càng gây áp lực cache.\n2) Transaction dài tăng xác suất WriteConflict và chặn DDL: DDL đang chờ sau nó làm các transaction mới trên cùng collection abort.",
		"senior": "Chia công việc thành lô nhỏ, mỗi lô một transaction ngắn kèm checkpoint idempotent để chạy lại được.",
		"exception": "Job bảo trì một lần, chạy ngoài giờ cao điểm trên cụm có kiểm soát có thể nới tạm thời, rồi đặt lại giá trị cũ.",
	},
]

INTERVIEWS = [
	{
		"id": "iv_cs_search_sync",
		"topic": "Change Streams, Outbox & CDC",
		"q": "Thiết kế đồng bộ MongoDB sang Elasticsearch bằng change stream sao cho không mất event, chịu được giao trùng và hồi phục được khi consumer chết nhiều giờ. Bạn trình bày thế nào?",
		"rubric": [
			("Lưu resume token làm checkpoint và mở lại bằng token", ["resume token", "resumeafter", "startafter", "checkpoint", "lưu token"]),
			("Giao at-least-once nên hiệu ứng phải idempotent", ["at-least-once", "idempotent", "upsert", "version", "dedupe", "khoá idempotency"]),
			("Oplog window: quá hạn thì backfill lại", ["oplog window", "replsetresizeoplog", "backfill", "printreplicationinfo", "snapshot", "resync"]),
			("Chọn nguồn document: updateLookup hay pre/post images", ["updatelookup", "pre-image", "post-image", "changestreampreandpostimages", "fulldocumentbeforechange", "whenavailable"]),
			("Thứ tự lưu token sau hiệu ứng hoặc nguyên tử với hiệu ứng", ["nguyên tử", "atomic", "transaction", "sau khi xử lý", "at-most-once", "lưu sau"]),
		],
		"model_answer": "Tôi mở change stream trên collection nguồn và lưu resume token (`_id` của event) vào một collection checkpoint, chỉ lưu SAU khi đã ghi xong sang Elasticsearch để thành at-least-once; thứ tự ngược lại là at-most-once và sẽ mất event khi crash. Vì có thể giao trùng nên hiệu ứng phải idempotent: index theo `documentKey._id` kèm version để áp event cũ hơn không ghi đè bản mới. Khi restart tôi mở lại bằng `startAfter` với token, cùng pipeline và options như cũ. Nếu consumer chết lâu hơn oplog window thì token mất: tôi backfill lại bằng snapshot rồi mở stream mới từ thời điểm hiện tại, đồng thời đặt cảnh báo lag và tăng oplog bằng `replSetResizeOplog`. Về nội dung event, `updateLookup` chỉ cho bản hiện tại nên tôi dùng pre/post images từ 6.0 khi cần ảnh đúng thời điểm.",
	},
	{
		"id": "iv_ttl_scale_90d",
		"topic": "Ops, TTL & Data Lifecycle",
		"q": "Collection events có khoảng 2 tỷ document, cần giữ 90 ngày. TTL index đang chạy làm I/O tăng và secondary bị lag. Bạn điều tra và đổi thiết kế thế nào?",
		"rubric": [
			("Hiểu cơ chế TTL: một luồng, chu kỳ 60 giây, giới hạn mỗi lượt", ["một luồng", "60 giây", "single-thread", "50000", "metrics.ttl", "subpasses"]),
			("Đo tác động lên replication", ["replication lag", "oplog window", "currentop", "serverstatus", "printreplicationinfo", "profiler"]),
			("Xoá theo lô có kiểm soát", ["theo lô", "batch", "deletemany", "maxtimems", "nghỉ giữa", "throttle"]),
			("Đổi thiết kế: partition hoặc time series", ["time series", "timeseries", "drop collection", "partition", "bucket", "expireafterseconds"]),
			("Archive trước khi xoá", ["archive", "$merge", "kho lạnh", "cold storage", "mongodump", "backup"]),
		],
		"model_answer": "Trước hết tôi xác nhận TTL là thủ phạm: TTL chạy một luồng nền mỗi 60 giây, mỗi lượt xoá tối đa vài chục nghìn document rồi sang index khác, và mỗi lần xoá sinh oplog nên secondary lag. Tôi xem replication lag, oplog window bằng `rs.printReplicationInfo()` và `metrics.ttl` trong `serverStatus`. Với backlog sẵn có, tôi xoá thủ công theo lô nhỏ theo khoảng `_id`, nghỉ giữa các lô và dừng khi lag vượt ngưỡng. Về lâu dài, tôi đổi sang time series collection có `expireAfterSeconds` hoặc partition theo tháng rồi `drop` collection cũ, vì drop rẻ hơn xoá từng document. Trước khi xoá, tôi archive sang kho lạnh và đếm lại để đối chiếu.",
	},
	{
		"id": "iv_tx_transfer_retry",
		"topic": "Transaction & Consistency",
		"q": "API chuyển tiền giữa hai ví thỉnh thoảng gặp WriteConflict và có lần khách bị trừ tiền hai lần khi bấm lại. Bạn thiết kế retry và idempotency thế nào?",
		"rubric": [
			("Retry theo nhãn lỗi, ưu tiên withTransaction", ["transienttransactionerror", "unknowntransactioncommitresult", "errorlabels", "withtransaction", "nhãn lỗi"]),
			("Idempotency key với unique index", ["idempotency", "unique index", "duplicate key", "e11000", "requestid", "khoá idempotency"]),
			("Giảm xung đột: thứ tự cố định và transaction ngắn", ["sắp xếp id", "thứ tự cố định", "deterministic", "tăng dần", "writeconflict", "transaction ngắn"]),
			("Độ bền và cô lập: majority và snapshot", ["w: majority", "writeconcern", "snapshot", "readconcern", "majority"]),
			("Tác dụng phụ ngoài DB không đặt trong callback", ["outbox", "sau khi commit", "callback", "tác dụng phụ", "idempotent"]),
		],
		"model_answer": "Tôi bọc chuyển tiền trong `withTransaction` để driver tự thử lại toàn bộ transaction khi gặp `TransientTransactionError` (như WriteConflict) và thử lại riêng commit khi gặp `UnknownTransactionCommitResult`; lỗi nghiệp vụ thì ném thẳng. Để chống trừ tiền hai lần tôi bắt client gửi idempotency key, lưu trong một collection có unique index và ghi cùng transaction với việc trừ tiền: lần bấm lại sẽ dính duplicate key và trả kết quả cũ. Giảm WriteConflict bằng cách sắp xếp id hai ví theo thứ tự cố định trước khi cập nhật và giữ transaction ngắn. Tôi dùng `readConcern: snapshot` với `w: majority`. Gửi thông báo hay gọi dịch vụ ngoài thì đi qua outbox sau commit, vì callback có thể chạy lại.",
	},
]

DRILLS = [
	{
		"id": "drill_cs_resume_images",
		"topic": "Change Streams, Outbox & CDC",
		"title": "Change Stream: resume, token & pre/post images",
		"summary": "Đọc code và log để tìm lỗi: resumeAfter sau invalidate, pre-image chưa bật, token hết hạn, thứ tự lưu checkpoint, đổi pipeline khi resume.",
		"questions": [
			{
				"id": "mgd_cs_1",
				"q": "Collection `orders` vừa bị rename, stream đóng bằng event invalidate. Đoạn mở lại dưới đây bị từ chối. Sửa thế nào?",
				"code": "const cs = db.orders.watch([], { resumeAfter: invalidateToken })",
				"options": [
					"Đổi sang `startAfter: invalidateToken` để mở một stream mới, vì `resumeAfter` không dùng được sau invalidate",
					"Thêm `fullDocument: 'updateLookup'` vào options để server bỏ qua trạng thái invalidate của stream cũ khi mở lại",
					"Truyền thêm `startAtOperationTime` cùng lúc với `resumeAfter` để server tự chọn tham số hợp lệ trong hai giá trị",
					"Đặt `showExpandedEvents: true` để event invalidate không còn đóng stream và `resumeAfter` hoạt động bình thường",
				],
				"answer": 0,
				"explain": "`resumeAfter` không thể resume sau invalidate; `startAfter` nhận cùng loại token nhưng tạo stream mới nên đi tiếp được. Ba tham số `resumeAfter`, `startAfter`, `startAtOperationTime` loại trừ nhau nên không thể truyền chung. `fullDocument` và `showExpandedEvents` không liên quan đến việc resume.",
			},
			{
				"id": "mgd_cs_2",
				"q": "Collection `orders` CHƯA bật `changeStreamPreAndPostImages`. Chuyện gì xảy ra với lệnh dưới đây khi có update, và hướng sửa nào đúng?",
				"code": "db.orders.watch([], { fullDocumentBeforeChange: 'required' })",
				"options": [
					"Stream báo lỗi vì không có pre-image; bật `collMod` cho collection hoặc đổi sang `whenAvailable` nếu chấp nhận null",
					"Server tự bật pre-image cho collection ngay ở lần update đầu tiên nên chỉ event đầu tiên bị trễ rồi stream chạy bình thường",
					"Server bỏ qua option vì tính năng chưa bật và trả event giống như `fullDocumentBeforeChange: 'off'` mà không báo gì",
					"Stream âm thầm chuyển sang `updateLookup` để lấy bản hiện tại và nhét vào field `fullDocumentBeforeChange` thay cho ảnh trước",
				],
				"answer": 0,
				"explain": "`required` báo lỗi khi ảnh không có; `whenAvailable` trả null. Pre/post images phải được bật bằng `collMod` (hoặc lúc tạo collection) trước các thao tác cần chụp; server không tự bật, không bỏ qua option, và `updateLookup` là cơ chế khác (bản hiện tại, không phải ảnh trước).",
			},
			{
				"id": "mgd_cs_3",
				"q": "Log của worker cdc dưới đây lặp lại vô hạn. Chẩn đoán và việc cần làm đúng nhất?",
				"code": "2026-12-06 02:10 worker start, checkpoint=orders (saved 2026-12-04 09:00)\n2026-12-06 02:10 ERROR Resume of change stream was not possible, as the resume point may no longer be in the oplog.\n2026-12-06 02:10 exit 1, restart in 5s\n// rs.printReplicationInfo(): log length start to end: 21600secs (6hrs)",
				"options": [
					"Worker chết khoảng 41 giờ, vượt oplog window 6 giờ nên token mất; backfill bằng snapshot rồi mở stream mới, và tăng oplog",
					"Supervisor restart quá nhanh nên server chưa kịp nạp token; tăng thời gian chờ giữa các lần khởi động lên 60 giây là hết lỗi",
					"Checkpoint đang lưu sai kiểu dữ liệu; hãy lưu `operationTime` của event thay cho `_id` rồi dùng `startAtOperationTime`",
					"Cần mở stream trên secondary vì secondary giữ oplog lâu hơn primary; đổi `readPreference` là token tự hợp lệ trở lại",
				],
				"answer": 0,
				"explain": "Thời gian chết (từ 2026-12-04 09:00 đến 2026-12-06 02:10, khoảng 41 giờ) lớn hơn oplog window 6 giờ, nên vị trí token đã bị oplog quay vòng. Backoff, đổi kiểu checkpoint hay đổi readPreference không tạo lại lịch sử đã mất. Bài học: cảnh báo lag consumer và cân nhắc `replSetResizeOplog` với `minRetentionHours`.",
			},
			{
				"id": "mgd_cs_4",
				"q": "Worker bị kill đúng lúc `pushToSearch(ev)` đang chạy. Điều gì xảy ra ở lần khởi động lại, và nên sửa ra sao?",
				"code": "for await (const ev of cs) {\n  await checkpoints.updateOne({ _id: 'orders' }, { $set: { token: ev._id } }, { upsert: true })\n  await pushToSearch(ev)\n}",
				"options": [
					"Event đó bị mất vì token đã lưu trước khi xử lý (at-most-once); đảo thứ tự: xử lý idempotent rồi mới lưu token",
					"Event được giao lại và search nhận trùng hai lần, nên chỉ cần thêm bước dedupe ở phía Elasticsearch để xử lý xong vấn đề",
					"Server báo lỗi vì token mới hơn event chưa xử lý; cần lưu token của event liền trước thay vì event hiện tại để an toàn",
					"Không có vấn đề vì change stream tự thử lại event cho tới khi `pushToSearch` chạy xong thành công, kể cả khi worker đã chết",
				],
				"answer": 0,
				"explain": "Lưu token trước khi xử lý nghĩa là mọi crash ở giữa làm event bị bỏ qua khi resume (at-most-once, mất dữ liệu). Đảo lại thành 'xử lý rồi lưu token' cho at-least-once; hiệu ứng idempotent để chịu giao trùng. Change stream không tự retry thay cho worker đã chết.",
			},
			{
				"id": "mgd_cs_5",
				"q": "Dev muốn nhận thêm event update nên đổi pipeline ở lần resume như dưới đây. Rủi ro chính là gì?",
				"code": "// lần đầu tạo token\ndb.orders.watch([{ $match: { operationType: 'insert' } }])\n// lần resume\ndb.orders.watch(\n  [{ $match: { operationType: { $in: ['insert', 'update'] } } }],\n  { resumeAfter: token }\n)",
				"options": [
					"Tài liệu yêu cầu resume bằng cùng pipeline và options với lúc sinh token; đổi sẽ gây hành vi khó lường, nên mở stream riêng và backfill",
					"Không có rủi ro vì pipeline chỉ lọc ở phía client sau khi event đã được giao, nên đổi `$match` lúc nào cũng an toàn",
					"Server sẽ tự phát lại các event update cũ từ đầu oplog để bù phần đã bị lọc, gây trùng lặp nhưng không bao giờ mất event",
					"Token chỉ hợp lệ với `$match` theo `operationType`, nên đổi sang `$in` sẽ báo lỗi cú pháp ngay lập tức ở lần khởi động",
				],
				"answer": 0,
				"explain": "Khuyến cáo rõ ràng: resume với token phải dùng cùng pipeline và options, nếu không hành vi không lường trước, ảnh hưởng nhất quán hoặc không resume được. `$match` được áp ở server chứ không phải client, và server không tự phát lại lịch sử đã lọc. Muốn đổi phạm vi event: tạo stream mới và backfill.",
			},
		],
	},
	{
		"id": "drill_ttl_lifecycle_ops",
		"topic": "Ops, TTL & Data Lifecycle",
		"title": "TTL, Time Series & vận hành dọn dữ liệu",
		"summary": "Đọc cấu hình và output vận hành: kiểu field TTL, vị trí expireAfterSeconds của time series, currentOp, xoá lô, oplog window.",
		"questions": [
			{
				"id": "mgd_ttl_1",
				"q": "Document dưới đây không bao giờ bị TTL xoá sau 30 phút. Lỗi nằm ở đâu?",
				"code": "db.sessions.createIndex({ lastSeen: 1 }, { expireAfterSeconds: 1800 })\ndb.sessions.insertOne({ userId: 7, lastSeen: '2026-12-01T10:00:00Z' })",
				"options": [
					"`lastSeen` được ghi là chuỗi chứ không phải kiểu Date nên TTL không áp dụng; phải ghi bằng `new Date()` hoặc ISODate",
					"`expireAfterSeconds: 1800` ngắn hơn chu kỳ quét 60 giây nhân với số document nên tác vụ nền tự bỏ qua index này",
					"TTL không hoạt động với collection có field số như `userId`; cần chuyển `userId` sang chuỗi trước khi tạo index",
					"Thiếu tuỳ chọn `background: true` khi tạo index nên tác vụ TTL chưa được đăng ký với bộ lập lịch của mongod",
				],
				"answer": 0,
				"explain": "TTL chỉ xét field kiểu Date (hoặc mảng chứa Date). Chuỗi ISO nhìn giống ngày nhưng bị bỏ qua. Các giải thích còn lại không có thật: không có quan hệ giữa `expireAfterSeconds` và chu kỳ 60 giây theo cách đó, `userId` không ảnh hưởng, và `background` không đăng ký gì cho TTL.",
			},
			{
				"id": "mgd_ttl_2",
				"q": "Muốn dữ liệu cảm biến tự xoá sau 30 ngày. Cấu hình time series dưới đây sai ở đâu?",
				"code": "db.createCollection('metrics', {\n  timeseries: { timeField: 'ts', metaField: 'deviceId', expireAfterSeconds: 2592000 }\n})",
				"options": [
					"`expireAfterSeconds` là option mức collection, đặt ngang hàng với `timeseries` chứ không nằm trong object `timeseries`",
					"`metaField` không được khai báo cùng lúc với thời hạn xoá, vì TTL cần các document không có siêu dữ liệu để gom bucket",
					"`timeField` phải là `_id` thì mới có thể xoá theo tuổi, còn field ngày tuỳ ý chỉ dùng được cho truy vấn khoảng thời gian",
					"Khi đã đặt `expireAfterSeconds` thì `granularity` bắt buộc phải là 'hours', các giá trị khác sẽ bị server từ chối",
				],
				"answer": 0,
				"explain": "Trong `db.createCollection`, `expireAfterSeconds` nằm cùng cấp với `timeseries`. `metaField` và `timeField` tuỳ ý (timeField phải là Date, không phải `_id`), và `granularity` không bị ràng buộc bởi TTL. Lưu ý bucket chỉ bị xoá khi mọi document trong bucket đã hết hạn.",
			},
			{
				"id": "mgd_ttl_3",
				"q": "Output `$currentOp` dưới đây cho thấy một truy vấn chạy 95 giây trong giờ cao điểm. Hướng xử lý đúng theo thứ tự?",
				"code": "{ opid: 5120, active: true, secs_running: 95,\n  ns: 'app.events', planSummary: 'COLLSCAN',\n  command: { find: 'events', filter: { userId: 9 } } }",
				"options": [
					"Đây là thao tác client nên `killOp` được; sau đó tạo index theo `userId` và đặt `maxTimeMS` cho truy vấn của ứng dụng",
					"Chỉ cần tăng `slowms` của profiler lên cao hơn 95 giây để thao tác này không còn bị ghi nhận là chậm trong hệ thống",
					"Restart mongod ngay lập tức để giải phóng toàn bộ thao tác đang chạy, rồi tạo index trong lúc cluster đang khởi động lại",
					"`killOp` mọi opid có `secs_running` lớn, kể cả tác vụ nền nội bộ, để chắc chắn không còn thao tác nặng nào trên node",
				],
				"answer": 0,
				"explain": "Plan COLLSCAN trên `find` của client là thủ phạm: dừng nó bằng `killOp`, sửa gốc bằng index khớp filter, và đặt `maxTimeMS` làm hàng rào. `killOp` chỉ dành cho thao tác do client khởi tạo, không dùng cho tác vụ nội bộ. Tăng `slowms` chỉ giấu triệu chứng, restart làm gián đoạn vô ích.",
			},
			{
				"id": "mgd_ttl_4",
				"q": "Job dọn log chạy đúng giờ cao điểm trên bảng 300 triệu document cũ; sau đó secondary lag và cache nặng. Cách sửa nào đúng?",
				"code": "db.logs.deleteMany({ createdAt: { $lt: ISODate('2026-06-01') } })",
				"options": [
					"Xoá theo lô nhỏ theo khoảng `_id` có nghỉ giữa các lô, chạy ngoài giờ cao điểm và dừng khi replication lag vượt ngưỡng",
					"Thêm `writeConcern: { w: 0 }` để lệnh không chờ xác nhận, vì lag của secondary do client chờ thay vì do khối lượng oplog",
					"Bọc cả lệnh trong một transaction để có thể rollback ngay khi phát hiện secondary tụt lại phía sau primary",
					"Thêm `hint` ép index trên `createdAt` để deleteMany được thực hiện như một thao tác nguyên tử duy nhất không sinh oplog",
				],
				"answer": 0,
				"explain": "Xoá khổng lồ một lệnh tạo vô số entry oplog và ép cache, nên secondary tụt. Chia lô nhỏ, nghỉ giữa các lô và theo dõi lag là cách kiểm soát. `w: 0` không giảm oplog, transaction 60 giây không chứa nổi cỡ này, và `hint` chỉ chọn index chứ không làm xoá bớt oplog.",
			},
			{
				"id": "mgd_ttl_5",
				"q": "Mỗi đêm có bulk job nặng và secondary thường xuyên phải resync. Output dưới đây gợi ý điều gì?",
				"code": "rs.printReplicationInfo()\nconfigured oplog size:   990MB\nlog length start to end: 4100secs (1.14hrs)",
				"options": [
					"Oplog window chỉ khoảng 1,1 giờ, quá ngắn so với bulk đêm; tăng bằng `replSetResizeOplog` và đặt `minRetentionHours`",
					"Cache WiredTiger quá nhỏ nên secondary đọc oplog chậm; tăng `wiredTigerCacheSizeGB` là đủ để tránh phải resync",
					"Hạ write concern từ `majority` xuống `1` cho job đêm vì majority làm secondary phải giữ thêm oplog lâu hơn mức cần",
					"Dùng `collMod` với `cappedSize` trên `local.oplog.rs` để co giãn oplog, vì oplog là capped collection như mọi collection khác",
				],
				"answer": 0,
				"explain": "Window ngắn hơn khoảng thời gian secondary tụt lại thì secondary không bắt kịp. Đúng công cụ là `replSetResizeOplog` (không dùng `collMod cappedSize` cho oplog). Cache không quyết định oplog window, và hạ write concern không làm oplog tồn tại lâu hơn.",
			},
		],
	},
	{
		"id": "drill_tx_consistency_retry",
		"topic": "Transaction & Consistency",
		"title": "Transaction: retry, WriteConflict & causal consistency",
		"summary": "Đọc code, log và cấu hình: vòng retry sai, callback có tác dụng phụ, WriteConflict, causal sai concern, transaction quá 60 giây.",
		"questions": [
			{
				"id": "mgd_txr_1",
				"q": "Vòng lặp dưới đây thỉnh thoảng làm API treo vô hạn khi người dùng gửi dữ liệu trùng. Lỗi chính?",
				"code": "while (true) {\n  try { await runTx(session); break }\n  catch (e) { continue }\n}",
				"options": [
					"Thử lại mọi lỗi, kể cả lỗi nghiệp vụ như duplicate key; chỉ nên retry khi có nhãn `TransientTransactionError` và giới hạn số lần",
					"Thiếu `session.endSession()` trong khối catch nên session cũ giữ khoá mãi mãi và làm các lần thử sau bị chặn",
					"`break` đặt sai chỗ vì phải nằm trong khối catch; đặt trong try sẽ khiến vòng lặp tiếp tục chạy khi thành công",
					"Phải thay `while (true)` bằng `setInterval` để event loop của Node không bị chặn trong lúc retry transaction",
				],
				"answer": 0,
				"explain": "Lỗi nghiệp vụ như duplicate key sẽ lặp lại vô hạn nếu bị retry mù quáng. Retry đúng: chỉ khi `errorLabels` chứa `TransientTransactionError`, có giới hạn số lần và nghỉ ngẫu nhiên. `break` trong try là đúng, và `await` không chặn event loop.",
			},
			{
				"id": "mgd_txr_2",
				"q": "Thỉnh thoảng khách bị charge hai lần cho một đơn. Rủi ro nằm ở đâu trong đoạn code này?",
				"code": "await session.withTransaction(async () => {\n  await orders.insertOne(order, { session })\n  await fetch('https://pay.example/charge', { method: 'POST', body: JSON.stringify(order) })\n})",
				"options": [
					"Callback có thể chạy lại khi gặp lỗi tạm thời nên lệnh charge lặp; đưa việc gọi ngoài ra sau commit hoặc qua outbox",
					"`insertOne` trong transaction bị driver gửi hai lần vì retryWrites bật, và mỗi lần gửi lại kích hoạt thêm lệnh fetch",
					"`fetch` chạy song song với insert nên server thanh toán nhận yêu cầu trước khi đơn được ghi, gây lặp ở phía họ",
					"Chưa đặt `writeConcern: majority` cho transaction nên callback tự chạy lại để chờ đa số node xác nhận ghi",
				],
				"answer": 0,
				"explain": "Callback API chạy lại toàn bộ callback khi `TransientTransactionError`, nên mọi tác dụng phụ ngoài DB bị lặp. Gọi cổng thanh toán sau commit kèm idempotency key, hoặc ghi outbox rồi relay. Retryable writes không áp dụng cho từng ghi bên trong transaction, và write concern không làm callback chạy lại.",
			},
			{
				"id": "mgd_txr_3",
				"q": "Log dưới đây xuất hiện thường xuyên giờ cao điểm khi hai request chuyển tiền cùng ví. Đánh giá đúng?",
				"code": "MongoServerError: WriteConflict error: this operation conflicted with another operation.\n  Please retry your operation or multi-document transaction.\n  errorLabels: [ 'TransientTransactionError' ]\n  at transfer (wallet.js:42)",
				"options": [
					"Đây là xung đột dự kiến của snapshot isolation; retry cả transaction, giảm bằng thứ tự ví cố định và transaction ngắn",
					"Cơ sở dữ liệu có dấu hiệu bị hỏng file và cần chạy repair trên node đang báo lỗi trước khi cho nhận lại lưu lượng ghi của ứng dụng",
					"Nên tăng `transactionLifetimeLimitSeconds` lên cao, vì xung đột chỉ xảy ra khi transaction bị giới hạn thời gian quá chặt",
					"Chuyển writeConcern xuống `w: 1` vì chính `w: majority` là nguyên nhân khiến hai transaction va chạm lên cùng một ví",
				],
				"answer": 0,
				"explain": "WriteConflict mang nhãn `TransientTransactionError` là hành vi bình thường khi hai transaction sửa cùng document. Retry cả transaction (withTransaction làm sẵn) và giảm bằng cách sắp xếp id ví cố định, giữ transaction ngắn. Nó không báo hiệu hỏng dữ liệu, và write concern hay giới hạn thời gian không quyết định chuyện va chạm.",
			},
			{
				"id": "mgd_txr_4",
				"q": "Sau một đợt failover, đơn vừa ghi đôi khi biến mất khi đọc lại từ secondary dù đã dùng session causal. Cấu hình sửa đúng?",
				"code": "const s = client.startSession({ causalConsistency: true })\nawait orders.insertOne(o, { session: s, writeConcern: { w: 1 } })\nawait orders.findOne({ _id: o._id }, { session: s, readPreference: 'secondary', readConcern: { level: 'local' } })",
				"options": [
					"Causal đầy đủ cần read majority và write majority; `w: 1` có thể bị rollback khi failover, nên ghi và đọc đều đặt majority",
					"Tăng thời gian sống của session để operationTime không bị xoá, vì session hết hạn là lý do đơn biến mất sau failover",
					"Bỏ `causalConsistency` và dùng `readPreference: nearest` để luôn đọc từ node có độ trễ mạng thấp nhất tới ứng dụng",
					"Chuyển `readConcern` sang `available` để secondary trả về dữ liệu nhanh hơn trước khi kịp áp dụng oplog từ primary",
				],
				"answer": 0,
				"explain": "Đảm bảo causal đầy đủ chỉ có khi cả read và write dùng majority; với `w: 1` ghi có thể bị rollback khi failover nên mất đơn. Thời gian sống session không liên quan, `nearest` không thêm đảm bảo nào, và `available` còn yếu hơn `local`.",
			},
			{
				"id": "mgd_txr_5",
				"q": "Job lưu trữ chạy một transaction cập nhật hai triệu document, sau khoảng một phút thì bị huỷ giữa chừng. Nguyên nhân và cách sửa?",
				"code": "await session.withTransaction(async () => {\n  await orders.updateMany({ status: 'OLD' }, { $set: { status: 'ARCHIVED' } }, { session })\n})",
				"options": [
					"Vượt `transactionLifetimeLimitSeconds` mặc định 60 giây nên bị abort; chia lô nhỏ idempotent, mỗi lô một transaction",
					"`updateMany` bị cấm trong transaction nên server tự huỷ sau một phút; đổi sang vòng lặp `updateOne` cho từng document",
					"Transaction chỉ được chạm tối đa 1000 document nên phải chia ra, đó là giới hạn cứng không thể đổi ở bất kỳ phiên bản nào",
					"Thiếu `maxTimeMS` nên server tự đặt giới hạn một phút cho lệnh dài; đặt `maxTimeMS` lớn hơn là transaction chạy xong",
				],
				"answer": 0,
				"explain": "Transaction bị abort khi vượt giới hạn thời gian (mặc định 60 giây). Cách đúng là chia lô nhỏ, mỗi lô một transaction ngắn và idempotent để chạy lại được. `updateMany` hợp lệ trong transaction, không có giới hạn cứng 1000 document, và `maxTimeMS` không nới được giới hạn vòng đời transaction.",
			},
		],
	},
]

DEEPS = [
	{
		"id": "cs_mg_search_sync_drift",
		"topic": "Change Streams, Outbox & CDC",
		"level": "adv",
		"title": "Đồng bộ search bằng Change Stream: dữ liệu lệch, fullDocument null và scale-out trùng",
		"sections": [
			("1. Triệu chứng", """Service catalog ghi collection `products` trong MongoDB; một worker đồng bộ sang cụm search bằng change stream với `fullDocument: 'updateLookup'`. Sau đợt flash sale (số liệu là ví dụ minh hoạ):
- Vài nghìn sản phẩm trên search hiện giá hoặc tồn kho cũ dù MongoDB đã đúng.
- Worker thỉnh thoảng crash khi đọc `ev.fullDocument.price` vì `fullDocument` là null ở một số event update.
- Để chạy nhanh hơn, đội triển khai 3 pod, mỗi pod mở một change stream: tải ghi lên cụm search tăng gấp ba và xuất hiện lỗi xung đột version khi ghi.
- Sau một lần restart, vài sản phẩm vừa bị xoá lại xuất hiện trên trang tìm kiếm."""),
			("2. Chẩn đoán", """Đi từ dữ liệu sai ngược về dòng sự kiện.
- Lấy một sản phẩm lệch, so `version` hoặc `updatedAt` trong MongoDB với bản trên search, rồi lọc log worker theo `documentKey._id` để thấy những event nào đã được áp.
- Mở thử một stream chỉ đọc với cùng pipeline, in `operationType`, `documentKey`, `clusterTime` và xem `fullDocument` có null không; null xuất hiện ở các sản phẩm bị sửa rồi xoá nhanh.
- Đếm số change stream đang mở bằng `$currentOp` (lọc các cursor có `$changeStream`): thấy 3 cursor giống hệt nhau, tức mỗi event bị xử lý ba lần.
- Đọc code thứ tự lưu checkpoint: token được lưu TRƯỚC khi gọi search. Crash giữa hai bước làm lần resume sau bỏ qua event đó; nếu là event delete thì bản ghi 'ma' còn lại.
- Kiểm tra phiên bản server và collection đã bật `changeStreamPreAndPostImages` chưa (tính năng cần MongoDB 6.0 trở lên)."""),
			("3. Nguyên nhân gốc", """Bốn nguyên nhân độc lập cùng tạo ra triệu chứng.
1) `updateLookup` trả bản majority-committed HIỆN TẠI tại lúc tra cứu, không phải bản ngay sau update của event. Hai event của cùng sản phẩm được hai pod xử lý song song sẽ tra cứu ở hai thời điểm khác nhau; bản cũ hơn đến sau có thể đè bản mới trên search.
2) Document bị xoá ngay sau update thì tra cứu trả null; code không xử lý null nên crash.
3) Nhân bản stream không chia việc: mỗi change stream nhận ĐỦ mọi event, nên 3 pod nghĩa là 3 lần xử lý và 3 lần ghi xung đột. Mỗi stream còn giữ một kết nối chờ `getMore`.
4) Lưu checkpoint trước hiệu ứng là at-most-once: crash giữa chừng thì event bị mất; với event delete, hậu quả là document ma."""),
			("4. Phương án A, B, C", """A. Giữ `updateLookup`, chỉ thêm xử lý null và version guard khi ghi. Rẻ nhất, nhưng vẫn là 'bản hiện tại', không có ảnh trước cho audit, và hai pod vẫn xử lý trùng.
B. Pre/post images (6.0+): bật `changeStreamPreAndPostImages` cho `products`, mở stream với `fullDocument: 'whenAvailable'` và `fullDocumentBeforeChange: 'whenAvailable'`. Có ảnh đúng thời điểm sự kiện. Đổi lại: mỗi update/delete tốn thêm việc lưu pre-image trong `config.system.preimages`, phải đặt `expireAfterSeconds` lớn hơn lag của consumer.
C. Outbox mang payload đầy đủ trong cùng transaction với thay đổi sản phẩm. Nhất quán nhất nhưng phải sửa mọi đường ghi và tốn thêm ghi.
Về scale: (1) một reader duy nhất đẩy vào các hàng đợi chia theo hash của `documentKey`, mỗi hàng một worker; hoặc (2) mỗi worker một stream riêng với `$match` theo tenant hay khoảng key. Cách (2) vẫn tốn một cursor cho mỗi stream."""),
			("5. Cách làm được chọn và vì sao", """Chọn B kết hợp một reader phân vùng theo key, ghi có điều kiện version và checkpoint sau hiệu ứng.
- Bật pre/post images riêng cho `products` (không bật cho mọi collection), đặt cluster parameter `changeStreamOptions.preAndPostImages.expireAfterSeconds` lớn hơn lag xấu nhất đã đo cộng đệm.
- Dùng `whenAvailable`: nếu ảnh vẫn null (ví dụ đã hết hạn), worker tra cứu bản hiện tại và dựa vào version guard để không ghi lùi.
- Một reader giữ stream duy nhất; event của cùng `documentKey` luôn vào cùng một hàng đợi nên giữ đúng thứ tự trong từng sản phẩm. Thứ tự giữa các sản phẩm khác nhau không cần thiết cho search.
- Ghi vào search có điều kiện: chỉ áp khi `version` của event lớn hơn version đang có. Với delete ghi tombstone có version để event update đến muộn không làm bản ghi sống lại.
- Lưu token SAU khi cả lô đã áp xong, theo lô (không từng event) để giảm tải ghi checkpoint; chấp nhận giao trùng vì ghi đã idempotent."""),
			("6. Rollout, rollback và đo lại", """1) Bật images trước, chưa đổi code; theo dõi kích thước `config.system.preimages` bằng `db.system.preimages.totalSize()` trong database `config`.
2) Chạy worker mới ở chế độ bóng, ghi vào một index search phụ; so sánh với index hiện tại bằng job đối soát theo version.
3) Chuyển alias sang index mới trong một lần, giữ index cũ một thời gian. Rollback chỉ là trỏ alias lại.
4) Chỉ số theo dõi: lag của consumer so với oplog window (cảnh báo khi vượt một phần ba window), số event có ảnh null, số bản ghi lệch trong đối soát, kích thước pre-image, độ trễ ghi search.
5) Diễn tập: dừng reader 30 phút rồi bật lại, kiểm tra không mất và không lệch; diễn tập token hết hạn để chắc đường backfill chạy."""),
			("7. Bài học và bẫy khi phỏng vấn", """- Bẫy: 'updateLookup trả ảnh tại thời điểm event'. Sai: nó là bản hiện tại, có thể mới hơn hoặc null.
- Bẫy: 'thêm pod là thêm tốc độ'. Mỗi change stream nhận mọi event; muốn chia việc phải phân vùng theo key.
- Bẫy: 'lưu token trước cho nhanh'. Đó là at-most-once, mất event delete sinh ra document ma.
- Với sharded cluster, change stream có tổng thứ tự nhờ global logical clock, nhưng shard ít hoạt động làm tăng độ trễ vì mongos phải hỏi từng shard; có thể giảm bằng `periodicNoopIntervalSecs`.
- Câu trả lời Staff: nêu chuỗi bảo đảm (at-least-once, idempotent, version guard), chi phí của pre/post images, cách chia việc theo key, và đối soát định kỳ như lưới an toàn cuối."""),
		],
		"diagram": """MongoDB products (images bật)
   |  change stream (1 reader)
   v
 [token] chỉ lưu SAU khi lô đã áp xong
   |
   +--hash(documentKey)--> queue 0 --> worker 0 --+
   +--hash(documentKey)--> queue 1 --> worker 1 --+--> search
   +--hash(documentKey)--> queue 2 --> worker 2 --+   (ghi nếu
                                                      version mới hơn)
 đối soát định kỳ theo version (lưới an toàn)""",
		"code": """db.runCommand({ collMod: 'products', changeStreamPreAndPostImages: { enabled: true } })
db.adminCommand({ setClusterParameter: { changeStreamOptions: { preAndPostImages: { expireAfterSeconds: 3600 } } } })

const applyToSearch = (ev) => { /* ghi có điều kiện version vào search */ }
const cp = db.cdc_checkpoints.findOne({ _id: 'search' })
const opts = { fullDocument: 'whenAvailable', fullDocumentBeforeChange: 'whenAvailable' }
if (cp) opts.startAfter = cp.token

const cs = db.products.watch(
  [{ $match: { operationType: { $in: ['insert', 'update', 'replace', 'delete'] } } }],
  opts
)
let batch = []
while (!cs.isClosed()) {
  const ev = cs.tryNext()
  if (ev) batch.push(ev)
  if (batch.length >= 100 || (!ev && batch.length)) {
    batch.forEach(applyToSearch)
    db.cdc_checkpoints.updateOne(
      { _id: 'search' },
      { $set: { token: batch[batch.length - 1]._id } },
      { upsert: true }
    )
    batch = []
  }
}""",
		"qa_q": "Interviewer hỏi: nếu worker crash sau khi áp lô vào search nhưng trước khi lưu token thì chuyện gì xảy ra, và sao bạn chấp nhận được điều đó?",
		"qa_a": "Lần khởi động sau resume từ token cũ nên cả lô được giao lại và áp lại một lần nữa. Tôi chấp nhận vì mỗi lần ghi vào search có điều kiện version: event đã áp có version không lớn hơn bản hiện có nên bị bỏ qua, kết quả cuối không đổi (idempotent). Đây là at-least-once cố ý; ngược lại lưu token trước sẽ mất event khi crash. Nếu sink là MongoDB thì tôi đặt hiệu ứng và token vào cùng một transaction để loại luôn việc giao lại.",
	},
	{
		"id": "cs_mg_oplog_lag_batch_delete",
		"topic": "Ops, TTL & Data Lifecycle",
		"level": "adv",
		"title": "Sự cố đêm: xoá lô khổng lồ và build index làm secondary tụt khỏi oplog",
		"sections": [
			("1. Bối cảnh và triệu chứng", """Replica set 3 node (1 primary, 2 secondary), ghi với `w: majority`. Lúc 01:00 job archive chạy một lệnh `deleteMany` xoá khoảng 120 triệu document log cũ (số liệu là ví dụ minh hoạ). Lúc 01:10 một DBA tạo thêm một index lớn trên collection khác. Diễn biến:
- 01:40: p99 ghi tăng mạnh, replication lag của secondary B tăng từ vài giây lên hàng chục phút.
- 02:30: B báo không bắt kịp primary vì vị trí đồng bộ đã rơi khỏi oplog; B phải đồng bộ lại từ đầu (initial sync).
- Trong lúc đó các API đọc từ secondary trả dữ liệu cũ, và ghi `w: majority` chậm vì chỉ còn một secondary có thể xác nhận."""),
			("2. Chẩn đoán", """Mục tiêu: xác định cái gì ép oplog quay vòng nhanh và ai đang chiếm I/O.
- `rs.printSecondaryReplicationInfo()` cho độ trễ từng secondary; `rs.printReplicationInfo()` cho oplog window. Ví dụ ở giờ cao điểm window chỉ còn khoảng 1,5 giờ trong khi ban ngày là 24 giờ.
- `$currentOp` (lọc `secs_running`) thấy hai thao tác nặng cùng chạy: `deleteMany` của job archive và `createIndexes`.
- Xem tốc độ phát sinh oplog: mỗi document bị xoá sinh một entry delete, nên 120 triệu document là 120 triệu entry.
- Trên secondary B, xem áp lực cache và I/O đĩa: B vừa áp các delete vừa build index đồng thời.
- Kiểm tra backup gần nhất và quy trình restore trước khi quyết định cách đưa B trở lại."""),
			("3. Nguyên nhân gốc", """1) Xoá một lệnh nhưng nhân bản từng document: mỗi document bị xoá là một entry trong oplog, secondary phải áp tuần tự từng entry. Khối lượng oplog khổng lồ vừa làm secondary xử lý không kịp, vừa đẩy các entry cũ ra khỏi oplog.
2) Oplog quá nhỏ so với khối lượng ghi cực đại: window trong giờ thường dài nhưng co lại còn rất ngắn lúc có bulk job; khi lag của secondary vượt window thì mất điểm chung và buộc phải đồng bộ lại.
3) Hai thao tác nặng chồng giờ: từ 4.4 index build chạy đồng thời trên mọi member mang dữ liệu, nên secondary B phải gánh cả áp delete lẫn build index trên cùng một đĩa.
4) Không có phanh theo lag: job archive không biết secondary đang tụt nên cứ xoá tiếp."""),
			("4. Phương án A, B, C", """A. Chỉ tăng oplog (`replSetResizeOplog`, kèm `minRetentionHours`). Rẻ, cho thêm biên an toàn, nhưng không giảm tải thật sự lên secondary.
B. Xoá theo lô nhỏ có phanh theo lag: mỗi lô vài nghìn document theo index `createdAt`, nghỉ giữa các lô, tạm dừng khi lag vượt ngưỡng. Chậm hơn nhưng không làm oplog bùng nổ.
C. Đổi thiết kế: chia collection theo tháng rồi `drop()` cả collection cũ, hoặc dùng TTL/time series để dữ liệu tự rời đi đều đặn. Thao tác drop rẻ hơn xoá từng document.
D. Quản trị lịch chạy: không cho job archive trùng giờ với thay đổi schema hay build index, đặt `maxTimeMS` cho thao tác người vận hành."""),
			("5. Cách làm được chọn và vì sao", """Chọn A làm biên an toàn ngay, B cho job hiện tại, C làm đích dài hạn, D như quy trình.
Hành động khẩn cấp ngay trong đêm:
- Dừng thao tác xoá còn chạy bằng `killOp` (đây là thao tác do client khởi tạo nên được phép); KHÔNG `killOp` index build, nếu cần dừng build thì `dropIndexes` trên primary.
- Tăng oplog bằng `replSetResizeOplog` với `minRetentionHours` để lần sau có biên.
- Đưa secondary B quay lại: nếu đã rơi khỏi oplog thì đồng bộ lại từ đầu (hoặc dựng lại từ bản backup đã kiểm chứng); chi tiết thời gian phụ thuộc kích thước dữ liệu, chưa xác minh với cluster cụ thể.
Dài hạn: viết lại job xoá theo lô có phanh lag, rồi chuyển sang partition theo tháng hoặc TTL để loại bỏ hẳn xoá khổng lồ."""),
			("6. Rollout, rollback và đo lại", """1) Thử job xoá mới trên môi trường staging với khối lượng tương đương, đo số entry oplog sinh ra mỗi giây và lag.
2) Chạy production với kích thước lô nhỏ trước, tăng dần khi lag còn thấp; có công tắc dừng khẩn cấp (cờ cấu hình).
3) Đặt cảnh báo: lag secondary vượt ngưỡng, oplog window nhỏ hơn hai lần thời gian chạy bulk job dài nhất, và kích thước oplog so với tốc độ ghi cao điểm.
4) Diễn tập restore từ backup: backup chưa từng restore thì chưa chắc dùng được.
5) Sau thay đổi, đo lại window ở giờ cao điểm, p99 ghi và thời gian hoàn thành job."""),
			("7. Bài học và bẫy khi phỏng vấn", """- Bẫy: 'xoá thì rẻ hơn ghi'. Mỗi document xoá sinh oplog, gỡ khỏi mọi index và nhân bản như một ghi.
- Bẫy: hạ xuống `w: 1` cho job để đỡ chậm. Nó chỉ che triệu chứng và khiến lag không còn được phản ánh vào latency của người gọi.
- Bẫy: đo oplog window ngoài giờ cao điểm. Phải đo ở lúc ghi nhiều nhất.
- Bẫy: `killOp` index build trong replica set; khuyến cáo là `dropIndexes` trên primary.
- Câu trả lời Staff: nêu chuỗi nhân quả (xoá lô, oplog, secondary tụt, rơi khỏi window), biện pháp tức thời và dài hạn, và các cảnh báo đo được thay vì chỉ 'chạy lại job'."""),
		],
		"diagram": """deleteMany 120M doc          createIndex (cùng đêm)
        |                            |
        v                            v
  oplog: 120M entry          build trên mọi member
        |                            |
        +---------> secondary B <----+   (CPU + I/O + cache)
                        |
                lag > oplog window ?
                        |
          có -> mất điểm chung -> initial sync

 phanh: lô nhỏ + kiểm lag trước mỗi lô""",
		"code": """db.adminCommand({ replSetResizeOplog: 1, size: Double(51200), minRetentionHours: 24 })

function maxLagSecs() {
  const s = rs.status()
  const p = s.members.find(m => m.stateStr === 'PRIMARY')
  const lags = s.members.filter(m => m.stateStr === 'SECONDARY').map(m => (p.optimeDate - m.optimeDate) / 1000)
  return lags.length ? Math.max(...lags) : 0
}

const cutoff = ISODate('2026-06-01')
db.logs.createIndex({ createdAt: 1 })
let n
do {
  while (maxLagSecs() > 10) sleep(2000)
  const ids = db.logs.find({ createdAt: { $lt: cutoff } }, { _id: 1 })
    .sort({ createdAt: 1 }).limit(1000).toArray().map(d => d._id)
  n = ids.length
  if (n) db.logs.deleteMany({ _id: { $in: ids } })
  sleep(200)
} while (n)""",
		"qa_q": "Sếp hỏi: tại sao không đơn giản tăng oplog thật lớn rồi cứ chạy deleteMany một phát như cũ?",
		"qa_a": "Tăng oplog chỉ mua thêm thời gian cho secondary bắt kịp, nó không giảm khối lượng việc: 120 triệu entry delete vẫn phải được áp tuần tự trên mỗi secondary, vẫn ép cache và I/O, nên latency của ứng dụng (đặc biệt với `w: majority`) vẫn tệ và secondary vẫn có thể lag lâu. Tôi dùng oplog lớn như biên an toàn, nhưng sửa gốc bằng xoá lô nhỏ có phanh theo lag, rồi chuyển sang partition theo tháng hoặc TTL để loại bỏ thao tác xoá khổng lồ.",
	},
]

_QX = "['\"]?"

LABS = [
	{
		"id": "lb_mg_ch_cs_dedupe",
		"topic": "Change Streams, Outbox & CDC",
		"level": "mid",
		"title": "Chaos: consumer change stream chịu giao trùng theo eventId",
		"task": "Consumer nhận event {id, amount} từ change stream và cộng `amount` vào key 'total'. Sau khi resume hoặc mất ack, cùng một event có thể được giao lại. Với e1 (30) rồi e2 (20), cuối cùng total phải là 50 dù có giao trùng. Sửa handle(ev, db).",
		"starter": "def handle(ev, db):\n    db.add('total', ev['amount'])\n",
		"hints": [
			"Cần nhớ event nào đã áp dụng: một key riêng theo ev['id'], giống unique index trên eventId.",
			"db.put_if_absent('seen:' + ev['id'], True) trả False nếu đã có; chỉ cộng total khi trả True.",
		],
		"solution": "def handle(ev, db):\n    if db.put_if_absent('seen:' + ev['id'], True):\n        db.add('total', ev['amount'])\n",
		"explain": "Resume token cho at-least-once nên event có thể đến lần hai; dedupe theo eventId (unique index hoặc put_if_absent) làm hiệu ứng thành đúng một lần. Lab này chỉ bơm lỗi giao trùng. Bản này còn hở nếu process chết GIỮA hai dòng: hai lab kế tiếp bơm thêm crash để bạn thấy.",
		"chaos": {
			"entry": "handle",
			"faults": ["duplicate"],
			"db": {},
			"messages": [{"id": "e1", "amount": 30}, {"id": "e2", "amount": 20}],
			"expect": {"total": 50},
		},
	},
	{
		"id": "lb_mg_ch_cs_checkpoint",
		"topic": "Change Streams, Outbox & CDC",
		"level": "adv",
		"title": "Chaos: consumer change stream, checkpoint nguyên tử với hiệu ứng",
		"task": "Mỗi event {id, token, amount}: token tăng dần là resume token đã được số hoá. Consumer phải cộng `amount` vào key 'total' và lưu 'checkpoint' = token; sau crash hoặc khi ack bị mất, event cũ có thể được giao lại. Với e1 (30) rồi e2 (20) cuối cùng total = 50 và checkpoint = 2, mọi kịch bản. Sửa handle(ev, db).",
		"starter": "def handle(ev, db):\n    if ev['token'] > db.get('checkpoint', 0):\n        db.add('total', ev['amount'])\n        db.put('checkpoint', ev['token'])\n",
		"hints": [
			"Starter qua được giao trùng nhờ so token, nhưng chạy chaos sẽ thấy kịch bản CRASH: crash sau db.add và trước db.put làm event được cộng hai lần ở lần giao lại.",
			"Hiệu ứng (cộng total) và checkpoint phải cùng một đơn vị nguyên tử: gói cả kiểm tra token, add và put trong with db.tx().",
		],
		"solution": "def handle(ev, db):\n    with db.tx():\n        if ev['token'] > db.get('checkpoint', 0):\n            db.add('total', ev['amount'])\n            db.put('checkpoint', ev['token'])\n",
		"explain": "Checkpoint và hiệu ứng tách rời thì crash ở giữa tạo ra trạng thái 'đã làm nhưng chưa đánh dấu': lần giao lại làm việc đó lần hai. Đặt cả hai vào một transaction (hoặc một lần ghi trên cùng một document) thì chúng cùng commit hoặc cùng huỷ. Bản starter đã chặn trùng bằng so token nên chỉ hở đúng một chỗ: tính nguyên tử.",
		"chaos": {
			"entry": "handle",
			"reorder": False,
			"db": {},
			"messages": [{"id": "e1", "token": 1, "amount": 30}, {"id": "e2", "token": 2, "amount": 20}],
			"expect": {"total": 50, "checkpoint": 2},
		},
	},
	{
		"id": "lb_mg_ch_outbox_consumer",
		"topic": "Change Streams, Outbox & CDC",
		"level": "adv",
		"title": "Chaos: consumer outbox idempotent bằng một lần ghi duy nhất",
		"task": "Relay giao event outbox {id, amount} at-least-once tới consumer này. Consumer lưu doanh thu trong MỘT document key 'rev' = {'total': số, 'applied': [danh sách id đã áp]}. Với m1 (30) rồi m2 (20) cuối cùng rev = {'total': 50, 'applied': ['m1', 'm2']} dù giao trùng hay crash. Sửa handle(msg, db).",
		"starter": "def handle(msg, db):\n    r = db.get('rev', {'total': 0, 'applied': []})\n    if msg['id'] in r['applied']:\n        return\n    r['applied'].append(msg['id'])\n    db.put('rev', r)\n    r['total'] += msg['amount']\n    db.put('rev', r)\n",
		"hints": [
			"Hai lệnh db.put cho cùng một document là hai ghi riêng: crash ở giữa để lại applied có id nhưng total chưa cộng, lần giao lại bị bỏ qua.",
			"Một lần ghi trên một document luôn nguyên tử. Tính xong cả applied lẫn total trong bộ nhớ, rồi db.put đúng một lần.",
		],
		"solution": "def handle(msg, db):\n    r = db.get('rev', {'total': 0, 'applied': []})\n    if msg['id'] not in r['applied']:\n        r['applied'].append(msg['id'])\n        r['total'] += msg['amount']\n        db.put('rev', r)\n",
		"explain": "Trong MongoDB một document được cập nhật nguyên tử, nên dấu 'đã áp dụng' và hiệu ứng nằm chung một document chỉ cần một lệnh ghi, không cần multi-document transaction (như updateOne với $push và $inc, filter applied: {$ne: id}). Starter tách thành hai lần ghi: crash giữa chúng làm mất vĩnh viễn một lần cộng.",
		"chaos": {
			"entry": "handle",
			"reorder": False,
			"db": {},
			"messages": [{"id": "m1", "amount": 30}, {"id": "m2", "amount": 20}],
			"expect": {"rev": {"total": 50, "applied": ["m1", "m2"]}},
		},
	},
	{
		"id": "lb_mg_cs_startafter_images",
		"topic": "Change Streams, Outbox & CDC",
		"level": "adv",
		"title": "Change stream: startAfter và pre/post images",
		"task": "Collection orders đã bật changeStreamPreAndPostImages. Mở change stream chỉ nhận event update, kèm ảnh trước và ảnh sau (nếu thiếu ảnh thì trả null, không báo lỗi), và tiếp tục từ resume token trong biến token bằng tham số cho phép mở stream mới ngay cả sau khi stream cũ bị invalidate.",
		"starter": "const cs = db.orders.watch(\n  [{ $match: { operationType: 'update' } }],\n  { resumeAfter: token, fullDocument: 'updateLookup' }\n)",
		"hints": [
			"Hai tham số bắt đầu từ token là resumeAfter và startAfter; chỉ một trong hai cho phép đi tiếp sau invalidate.",
			"Ảnh đúng thời điểm (6.0+): fullDocument và fullDocumentBeforeChange, mỗi cái nhận 'whenAvailable' (null nếu thiếu) hoặc 'required' (lỗi nếu thiếu).",
		],
		"solution": "const cs = db.orders.watch(\n  [{ $match: { operationType: 'update' } }],\n  { startAfter: token, fullDocument: 'whenAvailable', fullDocumentBeforeChange: 'whenAvailable' }\n)",
		"explain": "startAfter mở stream mới từ token nên sống sót qua invalidate (rename, drop), còn resumeAfter thì không. fullDocument 'whenAvailable' cùng fullDocumentBeforeChange 'whenAvailable' cho ảnh sau và ảnh trước đúng thời điểm khi collection đã bật pre/post images, thiếu ảnh thì null. updateLookup chỉ là bản hiện tại lúc tra cứu, không phải ảnh tại thời điểm event.",
		"checks": {
			"must": [
				[r"\.watch\s*\(", "mở change stream bằng watch"],
				[r"operationType\s*:\s*" + _QX + r"update" + _QX, "lọc operationType update"],
				[r"startAfter\s*:\s*token", "startAfter: token"],
				[r"fullDocument\s*:\s*['\"]whenAvailable['\"]", "fullDocument: 'whenAvailable' (ảnh sau)"],
				[r"fullDocumentBeforeChange\s*:\s*['\"]whenAvailable['\"]", "fullDocumentBeforeChange: 'whenAvailable' (ảnh trước)"],
			],
			"forbid": [
				[r"resumeAfter", "resumeAfter không dùng được sau invalidate, dùng startAfter"],
				[r"updateLookup", "updateLookup chỉ là bản hiện tại, hãy dùng post-image"],
				[r"['\"]required['\"]", "yêu cầu là trả null khi thiếu ảnh, không báo lỗi"],
			],
		},
	},
	{
		"id": "lb_mg_ttl_expires_at",
		"topic": "Ops, TTL & Data Lifecycle",
		"level": "mid",
		"title": "TTL theo từng document và đọc an toàn khi xoá trễ",
		"task": "Collection sessions có field expiresAt (Date) khác nhau theo từng phiên (đăng xuất thì đặt sớm hơn). Tạo TTL index để mỗi document bị xoá khi đến expiresAt, rồi viết truy vấn findOne tìm phiên theo token mà KHÔNG trả phiên đã quá hạn (tác vụ TTL chạy khoảng 60 giây một lần và có thể xoá trễ hơn).",
		"starter": "db.sessions.createIndex({ userId: 1, expiresAt: 1 }, { expireAfterSeconds: 0 })\ndb.sessions.findOne({ token })",
		"hints": [
			"TTL chỉ có tác dụng trên index một field; với compound index option expireAfterSeconds bị bỏ qua.",
			"expireAfterSeconds: 0 nghĩa là hết hạn đúng tại giá trị của field. Ở truy vấn đọc thêm điều kiện expiresAt: { $gt: new Date() }.",
		],
		"solution": "db.sessions.createIndex({ expiresAt: 1 }, { expireAfterSeconds: 0 })\ndb.sessions.findOne({ token, expiresAt: { $gt: new Date() } })",
		"explain": "TTL là index đơn trên field Date; compound index âm thầm bỏ qua expireAfterSeconds nên starter không xoá gì. expireAfterSeconds: 0 kết hợp field expiresAt cho hết hạn đúng thời điểm tuỳ document. Vì tác vụ nền chạy ~60 giây một lần và có thể trễ thêm khi tải cao, phiên quá hạn vẫn còn tồn tại một lúc, nên truy vấn đọc phải tự lọc expiresAt > now.",
		"checks": {
			"must": [
				[r"createIndex\(\s*\{\s*" + _QX + r"expiresAt" + _QX + r"\s*:\s*1\s*\}\s*,\s*\{\s*expireAfterSeconds\s*:\s*0\s*\}", "index đơn { expiresAt: 1 } với expireAfterSeconds: 0"],
				[r"findOne\s*\(\s*\{[^)]*expiresAt\s*:\s*\{\s*\$gt\s*:\s*(new\s+Date\s*\(|now\b|ISODate)", "truy vấn lọc expiresAt $gt thời điểm hiện tại"],
			],
			"forbid": [
				[r"createIndex\(\s*\{[^}]*,[^}]*\}\s*,\s*\{[^}]*expireAfterSeconds", "TTL phải là index một field, không compound"],
			],
		},
	},
	{
		"id": "lb_mg_timeseries_retention",
		"topic": "Ops, TTL & Data Lifecycle",
		"level": "mid",
		"title": "Time series collection giữ 30 ngày",
		"task": "Thu số liệu cảm biến: ts (Date), deviceId (nhãn thiết bị), value. Mỗi thiết bị gửi khoảng mỗi phút và cần tự xoá dữ liệu sau 30 ngày. Tạo collection metrics bằng một lệnh createCollection phù hợp, không dùng capped collection.",
		"starter": "db.createCollection('metrics', { capped: true, size: 536870912 })",
		"hints": [
			"Time series khai báo bằng option timeseries: { timeField, metaField, granularity }.",
			"expireAfterSeconds đặt ở mức collection (ngang hàng với timeseries), 30 ngày = 30 * 24 * 60 * 60 giây. granularity chọn theo khoảng cách giữa các điểm: 'minutes'.",
		],
		"solution": "db.createCollection('metrics', {\n  timeseries: { timeField: 'ts', metaField: 'deviceId', granularity: 'minutes' },\n  expireAfterSeconds: 30 * 24 * 60 * 60\n})",
		"explain": "Time series gom các điểm gần nhau theo metaField vào bucket nén sẵn, và expireAfterSeconds xoá theo bucket (một bucket bị xoá khi mọi document trong đó đã quá hạn, tác vụ chạy khoảng 60 giây một lần). Starter dùng capped collection: giữ theo dung lượng chứ không theo tuổi, ghi bị tuần tự hoá, không shard được, nên cảm biến tăng tốc độ gửi thì dữ liệu cũ biến mất sớm hơn 30 ngày.",
		"checks": {
			"must": [
				[r"createCollection\s*\(\s*['\"]metrics['\"]", "createCollection('metrics', ...)"],
				[r"timeseries\s*:\s*\{[^}]*timeField\s*:\s*['\"]ts['\"]", "timeseries.timeField: 'ts'"],
				[r"metaField\s*:\s*['\"]deviceId['\"]", "metaField: 'deviceId'"],
				[r"granularity\s*:\s*['\"]minutes['\"]", "granularity: 'minutes'"],
				[r"timeseries\s*:\s*\{[^}]*\}\s*,\s*expireAfterSeconds\s*:\s*(2592000|30\s*\*\s*24\s*\*\s*60\s*\*\s*60|60\s*\*\s*60\s*\*\s*24\s*\*\s*30|86400\s*\*\s*30|30\s*\*\s*86400)", "expireAfterSeconds 30 ngày đặt ngoài object timeseries"],
			],
			"forbid": [
				[r"capped\s*:\s*true", "không dùng capped: giữ theo dung lượng chứ không theo tuổi"],
			],
		},
	},
	{
		"id": "lb_mg_tx_core_retry",
		"topic": "Transaction & Consistency",
		"level": "adv",
		"title": "Vòng retry core API: chỉ thử lại lỗi tạm thời",
		"task": "Hàm runTx(session, work) chạy work() trong transaction bằng core API. Sửa để: lỗi có nhãn TransientTransactionError thì abort rồi thử lại toàn bộ transaction (tối đa 5 lần); mọi lỗi khác thì abort và ném tiếp lỗi đó. Không được nuốt lỗi nghiệp vụ, không dùng while(true).",
		"starter": "function runTx(session, work) {\n  session.startTransaction()\n  try {\n    work()\n    session.commitTransaction()\n  } catch (e) {\n    session.abortTransaction()\n  }\n}",
		"hints": [
			"Starter nuốt mọi lỗi và không thử lại: WriteConflict làm mất thao tác mà không ai biết.",
			"Bọc trong for (let i = 0; i < 5; i++). Trong catch: abortTransaction, nếu e.errorLabels?.includes('TransientTransactionError') thì continue, ngược lại throw e.",
		],
		"solution": "function runTx(session, work) {\n  for (let i = 0; i < 5; i++) {\n    session.startTransaction()\n    try { work() } catch (e) {\n      session.abortTransaction()\n      if (e.errorLabels?.includes('TransientTransactionError')) continue\n      throw e\n    }\n    return session.commitTransaction()\n  }\n  throw new Error('RETRY_EXHAUSTED')\n}",
		"explain": "Core API không tự retry: ứng dụng phải đọc errorLabels. TransientTransactionError nghĩa là cả transaction có thể chạy lại; lỗi khác (duplicate key, validation) thử lại cũng vô ích nên phải ném lên. Giới hạn số lần tránh vòng lặp vô hạn. Bản này chưa xử lý UnknownTransactionCommitResult (chỉ retry lệnh commit); withTransaction làm cả hai việc sẵn.",
		"checks": {
			"must": [
				[r"for\s*\(", "vòng lặp giới hạn số lần"],
				[r"startTransaction\s*\(", "startTransaction trong mỗi lần thử"],
				[r"abortTransaction\s*\(", "abortTransaction khi lỗi"],
				[r"errorLabels[\s\S]*TransientTransactionError|hasErrorLabel\s*\(\s*['\"]TransientTransactionError", "kiểm tra nhãn TransientTransactionError"],
				[r"throw\s+e\b", "ném tiếp lỗi không phải tạm thời"],
			],
			"forbid": [
				[r"while\s*\(\s*true\s*\)", "không retry vô hạn, hãy giới hạn số lần"],
			],
		},
	},
	{
		"id": "lb_mg_causal_read_secondary",
		"topic": "Transaction & Consistency",
		"level": "mid",
		"title": "Đọc thấy ghi của chính mình từ secondary",
		"task": "Sau khi tạo đơn, API đọc lại đúng đơn đó từ secondary cho nhẹ primary nhưng thỉnh thoảng không thấy. Viết lại: một session có causal consistency, ghi order vào collection orders của database shop với w majority, rồi đọc theo _id từ secondary với readConcern majority trong CÙNG session (biến order có sẵn).",
		"starter": "db.orders.insertOne(order, { writeConcern: { w: 1 } })\ndb.orders.find({ _id: order._id }).readPref('secondary').toArray()",
		"hints": [
			"Causal consistency gắn với session: const s = db.getMongo().startSession({ causalConsistency: true }), rồi dùng s.getDatabase('shop').orders.",
			"Đủ đảm bảo khi ghi dùng w: 'majority' và đọc dùng .readConcern('majority'); thêm .readPref('secondary').",
		],
		"solution": "const s = db.getMongo().startSession({ causalConsistency: true })\nconst o = s.getDatabase('shop').orders\no.insertOne(order, { writeConcern: { w: 'majority' } })\no.find({ _id: order._id }).readPref('secondary').readConcern('majority').toArray()",
		"explain": "Trong session có causal consistency, lần đọc sau theo sát operationTime của lần ghi trước nên secondary phải đợi tới khi áp được ghi đó. Đủ bốn đảm bảo chỉ khi cả ghi lẫn đọc dùng majority. Starter ghi w: 1 (có thể rollback) và đọc secondary không session nên không có đảm bảo thứ tự nào.",
		"checks": {
			"must": [
				[r"startSession\s*\(\s*\{\s*causalConsistency\s*:\s*true", "startSession({ causalConsistency: true })"],
				[r"getDatabase\s*\(\s*['\"]shop['\"]\s*\)", "dùng database qua session (session.getDatabase)"],
				[r"writeConcern\s*:\s*\{\s*w\s*:\s*['\"]majority['\"]", "ghi với w: 'majority'"],
				[r"readPref\s*\(\s*['\"]secondary['\"]", "đọc từ secondary"],
				[r"readConcern\s*\(\s*['\"]majority['\"]", "đọc với readConcern majority"],
			],
			"forbid": [
				[r"\bw\s*:\s*[01]\b", "không dùng w:0 hoặc w:1 cho ghi cần đọc lại"],
			],
		},
	},
]
