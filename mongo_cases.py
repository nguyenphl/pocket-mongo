"""Bài dài (case study) bổ sung — nối vào SPEC["deeps"]. Schema: pocket-techkit/CONTENT_SCHEMA.md

Quy ước file: văn bản thuần, số liệu chỉ là ví dụ minh hoạ khi có ghi chú. Code mongosh dùng nháy đơn.
"""

DEEPS = [
	# ------------------------------------------------------------------
	{
		"id": "cs_mg_bucket_unbounded",
		"topic": "Schema Design & Modeling",
		"level": "adv",
		"title": "Mảng nhúng phình mãi: telemetry và Bucket Pattern",
		"sections": [
			("1. Triệu chứng", """Hệ thống IoT lưu mỗi thiết bị một document trong `devices`, có mảng `readings` nhúng. Cứ 10 giây thiết bị gửi một số đo và app gọi `$push` vào mảng. Sau vài tuần (ví dụ minh hoạ):
- p99 của update tăng dần, đầu tiên ở vài thiết bị gửi dày.
- Cache WiredTiger luôn đầy, eviction chạy liên tục.
- Có thiết bị bắt đầu lỗi BSONObjectTooLarge (document vượt 16MB) và mất số đo.
- Màn hình chi tiết thiết bị đọc `readings` chậm dù chỉ cần 50 số đo cuối."""),
			("2. Chẩn đoán", """Bước 1: tìm document lớn nhất, đo bằng $bsonSize (4.4+).
db.devices.aggregate([{ $project: { n: { $size: '$readings' }, bytes: { $bsonSize: '$$ROOT' } } }, { $sort: { bytes: -1 } }, { $limit: 5 }])
Nếu vài thiết bị chiếm gần hết dung lượng và phần còn lại nhỏ, đây là phân phối đuôi dài (outlier), không phải lỗi chung.
Bước 2: bật profiler cho update chậm: db.setProfilingLevel(1, { slowms: 100 }) rồi db.system.profile.find({ op: 'update' }).sort({ millis: -1 }).limit(5). Xem docsExamined, keysExamined và millis.
Bước 3: db.devices.stats() cho avgObjSize và indexSizes. Nếu có multikey index trên `readings.t`, mỗi $push thêm một khoá index, kích thước index tăng theo số phần tử.
Bước 4: db.serverStatus().wiredTiger.cache cho thấy dirty bytes và eviction: cache bị lấp bởi vài document khổng lồ."""),
			("3. Nguyên nhân gốc", """Mảng không giới hạn vi phạm giả định cốt lõi của embedding: phần nhúng phải có cận trên nhỏ và biết trước.
- WiredTiger dùng MVCC, update tạo bản ghi mới; khi reconcile, page chứa document lớn bị ghi lại cả khối. Document càng lớn, mỗi $push càng tốn cache và I/O dù payload chỉ vài chục byte.
- Đọc 50 số đo cuối bằng $slice vẫn phải nạp và deserialize cả document từ storage.
- Multikey index trên mảng lớn làm index phình theo tổng số phần tử.
- Cận cứng 16MB: không có cách nào ghi thêm khi chạm trần.
Bản chất: chiều "thời gian" của dữ liệu là quan hệ 1-N không giới hạn, mà ta lại nhúng nó như 1-vài."""),
			("4. Phương án", """A. Bucket Pattern: gom N số đo (hoặc một khoảng thời gian cố định) vào một document `bucket`. Giảm số document và số khoá index đi cỡ N lần, đọc theo khoảng thời gian chỉ nạp vài bucket. Đánh đổi: query phức tạp hơn ($unwind khi cần), cần logic mở bucket mới.
B. Referencing: mỗi số đo một document. Đơn giản, linh hoạt, nhưng mỗi document tốn thêm _id, tên field lặp lại và một khoá index riêng; số document lớn gấp N lần.
C. Time-series collection (5.0+): MongoDB tự bucket nội bộ và nén. Hợp với dữ liệu append-only; có hạn chế về update/delete và loại index tuỳ phiên bản, cần tra tài liệu bản đang dùng.
D. Outlier Pattern: giữ thiết kế nhúng cho 99% thiết bị bình thường, chỉ thiết bị vượt ngưỡng bị gắn cờ `overflow: true` và chuyển phần dư sang collection phụ. Rẻ, nhưng code đọc phải hiểu hai nhánh."""),
			("5. Cách chọn", """Chọn A cho case này vì cần update theo thiết bị, cần tính sẵn min/max/sum cho dashboard, và đang chạy bản cũ không muốn đổi engine. Quy ước bucket theo giờ: bucketStart = đầu giờ của số đo. Với chu kỳ 10 giây, mỗi bucket tối đa 360 số đo, nên kích thước bị chặn bởi thiết kế chứ không cần đếm.
Bucket tính sẵn: count, sum, min, max (Computed Pattern). Dashboard chỉ đọc các trường này.
Unique index { deviceId: 1, bucketStart: 1 } làm hai writer đồng thời cùng upsert không tạo bucket trùng: kẻ thua nhận lỗi duplicate key E11000 và retry một lần là đi vào bucket đã có.
Nếu chu kỳ gửi không cố định, dùng cap cứng: filter có count < 200 và upsert, chấp nhận bucketStart không duy nhất, bỏ unique index và dùng thêm field `seq`."""),
			("6. Rollout, rollback, đo lại", """Rollout theo expand/contract, không dừng hệ thống:
1) Tạo collection `readings_b` và unique index. Ghi kép: app ghi vào cả mảng cũ lẫn bucket mới, sau cờ cấu hình.
2) Backfill bằng aggregation theo lô thiết bị: $match deviceId trong lô, $unwind readings, $group theo { deviceId, $dateTrunc giờ (5.0+) }, $merge vào readings_b với whenMatched: 'replace'. Chạy lại bao nhiêu lần cũng cho kết quả như nhau (idempotent).
3) So sánh count và sum giữa hai nguồn cho mẫu thiết bị ngẫu nhiên.
4) Chuyển đọc sang bucket bằng cờ. Rollback chỉ là tắt cờ, vì mảng cũ vẫn còn.
5) Sau khi ổn định vài tuần mới $unset mảng cũ theo lô nhỏ.
Đo lại: p99 update, avgObjSize, indexSizes, dirty cache. Kỳ vọng document nhỏ, ổn định, không còn đuôi dài về kích thước."""),
			("7. Bài học và bẫy phỏng vấn", """Câu trả lời yếu: "mảng dài thì thêm index" hoặc "dùng $slice cho nhẹ". Cả hai không đụng tới gốc.
Câu trả lời Staff: nói về cận trên của quan hệ, cách đo (bsonSize, profiler), ba hướng (bucket, per-document, time-series) với trade-off, và kế hoạch di chuyển có rollback.
Bẫy: chọn kích thước bucket quá lớn thì lại tạo document to; quá nhỏ thì mất lợi ích. Chọn theo kiểu truy vấn phổ biến nhất (thường là một giờ hoặc một ngày) và đo bằng dữ liệu thật."""),
		],
		"diagram": """Trước: 1 doc / thiết bị
+--------------------------------+
| device: d1                     |
| readings: [r1,r2,...rN ->16MB] |
+--------------------------------+
  $push mỗi 10s -> doc ngày một to

Sau: bucket theo giờ
+----------------+ +----------------+
| d1  10:00      | | d1  11:00      |
| count: 360     | | count: 120     |
| min/max/sum    | | min/max/sum    |
| readings[360]  | | readings[120]  |
+----------------+ +----------------+
 unique { deviceId, bucketStart }""",
		"code": """// ghi 1 số đo vào bucket giờ hiện tại
const t = new Date();
const bucketStart = new Date(Math.floor(t / 3600000) * 3600000);
db.readings_b.updateOne(
  { deviceId: 'd1', bucketStart },
  {
    $push: { readings: { t, v: 21.5 } },
    $inc: { count: 1, sum: 21.5 },
    $min: { min: 21.5 },
    $max: { max: 21.5 }
  },
  { upsert: true }
);
db.readings_b.createIndex({ deviceId: 1, bucketStart: 1 }, { unique: true });""",
		"qa_q": "Bucket theo giờ, nhưng một thiết bị lỗi gửi 100 lần/giây thì bucket vẫn phình. Bạn xử lý thế nào, và làm sao biết sớm?",
		"qa_a": "Bucket chặn theo thời gian không chặn theo số lượng, nên cần cả hai: filter thêm count < N để khi đầy thì upsert mở bucket mới (bỏ unique theo bucketStart, thêm seq). Phát hiện sớm bằng job định kỳ đo $bsonSize và $size, cảnh báo khi bucket vượt ngưỡng, hoặc chặn ở ingress bằng rate limit theo deviceId. Thiết bị thật sự bất thường coi là outlier: gắn cờ và đưa vào collection riêng để không ảnh hưởng nhóm bình thường.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_mg_hot_shard_key",
		"topic": "Replication & Sharding",
		"level": "adv",
		"title": "Hot shard: chọn lại shard key cho collection chat",
		"sections": [
			("1. Triệu chứng", """Cụm sharded 3 shard, collection `messages` shard key { createdAt: 1 }. Ví dụ minh hoạ về triệu chứng:
- Một shard CPU và IOPS gần trần, hai shard kia gần như nhàn rỗi.
- Thêm shard thứ tư không cải thiện gì cả.
- sh.status() cho thấy số chunk khá đều giữa các shard, nên dashboard "cân bằng" nhìn vẫn xanh.
- Một số truy vấn lịch sử theo phòng chat chạy chậm vì phải hỏi mọi shard."""),
			("2. Chẩn đoán", """Số chunk đều không có nghĩa tải đều. Cần nhìn tải thật:
- db.messages.getShardDistribution() cho dung lượng và số document từng shard.
- mongostat --host từng shard (hoặc db.serverStatus().opcounters chụp hai lần cách nhau) để so insert/s giữa shard.
- Với $collStats, chạy qua mongos: db.messages.aggregate([{ $collStats: { storageStats: {} } }]) trả một dòng mỗi shard, có field `shard`.
- sh.status() để tìm chunk đánh dấu jumbo. db.adminCommand({ balancerCollectionStatus: 'app.messages' }) (4.4+) cho biết balancer có đang cân hay không.
- explain('executionStats') của truy vấn theo phòng: nếu thấy SHARD_MERGE chạm mọi shard thì đó là scatter-gather.
Dấu hiệu chốt: toàn bộ insert đổ vào shard đang giữ chunk cao nhất (maxKey)."""),
			("3. Nguyên nhân gốc", """createdAt đơn điệu tăng. Mọi insert mới có khoá lớn hơn mọi khoá cũ nên luôn rơi vào chunk cuối cùng, nằm trên một shard duy nhất. Chunk bị tách (split) liên tục nhưng chunk mới nhất vẫn là chunk nóng. Balancer chỉ di chuyển chunk cũ (đã nguội) sang shard khác để đều số lượng, không giải quyết nơi ghi.
Tiêu chí chọn shard key cần cân nhắc: cardinality cao, frequency phân phối đều, không đơn điệu, và xuất hiện trong filter phổ biến để truy vấn được định tuyến đến ít shard (targeted)."""),
			("4. Phương án", """A. { _id: 'hashed' }: băm ObjectId, insert phân tán đều nhất, dễ vận hành. Đánh đổi: truy vấn theo khoảng hoặc theo phòng trở thành scatter-gather.
B. { roomId: 1, createdAt: 1 } (ranged compound): truy vấn theo phòng và thời gian được định tuyến chính xác. Đánh đổi: một phòng cực đông (kênh công cộng) dồn vào cùng chunk, chunk không chia nhỏ được nữa (jumbo vì cùng giá trị roomId), tải vẫn tập trung.
C. { roomId: 1, _id: 'hashed' } (compound có một trường hashed, 4.4+): roomId giữ khả năng targeting theo tiền tố, băm _id rải tin nhắn của cùng phòng ra nhiều chunk. Đánh đổi: phòng lớn có thể nằm trên nhiều shard nên sort theo thời gian cần merge ở mongos; cần thêm index thường { roomId: 1, createdAt: -1 } phục vụ đọc.
D. Thêm hậu tố ngẫu nhiên có giới hạn (slot 0..N-1): kiểm soát được số shard mỗi phòng, nhưng phải tự quản lý slot ở ứng dụng."""),
			("5. Cách chọn", """Chọn C vì workload là ghi nhiều và đọc theo phòng. Phòng nhỏ (đa số) gần như luôn nằm một shard nên truy vấn targeted. Phòng lớn được trải đều nên không tạo jumbo chunk. Index thường { roomId: 1, createdAt: -1 } phục vụ phân trang: mỗi shard trả đã sort, mongos chỉ merge.
Không chọn A vì phần lớn truy vấn có roomId nên bỏ phí khả năng targeting. Không chọn B vì tồn tại phòng khổng lồ, và shard key phải chịu tải kỳ vọng xấu nhất chứ không chỉ trung bình.
Cách đổi: từ MongoDB 5.0 có reshardCollection online; trước 5.0 chỉ có refineCollectionShardKey (4.4+, chỉ thêm hậu tố, không đổi tiền tố) hoặc dựng collection mới rồi di chuyển dữ liệu."""),
			("6. Rollout, rollback, đo lại", """1) Kiểm tra điều kiện: dung lượng trống đủ rộng trên mọi shard (resharding giữ bản sao dữ liệu tạm), chọn giờ thấp tải, cảnh báo trước vì giai đoạn commit có khoảng chặn ghi ngắn.
2) Tạo sẵn index thường cần thiết. Chạy sh.reshardCollection('app.messages', { roomId: 1, _id: 'hashed' }). Theo dõi bằng currentOp và log của config server.
3) Rollback: trước khi commit có thể dừng bằng sh.abortReshardCollection('app.messages'). Sau khi commit, đường lui là reshard ngược về key cũ (tốn một vòng nữa).
4) Đo lại: getShardDistribution, insert/s mỗi shard trong cùng cửa sổ giờ cao điểm, tỷ lệ truy vấn targeted so với scatter-gather, p99 insert.
Kỳ vọng: opcounters giữa các shard xấp xỉ nhau; không còn một shard chạm trần."""),
			("7. Bài học và bẫy phỏng vấn", """Bẫy: "hashed shard key giải quyết hết" - sai, nó mất range query và sort theo khoá. Bẫy khác: đánh giá cân bằng bằng số chunk thay vì tải thực.
Staff nói được: shard key là quyết định khó đảo ngược (reshard tốn tài nguyên), phải thiết kế theo query chính và tải kỳ vọng xấu nhất, thử bằng dữ liệu mô phỏng có phân phối lệch trước khi chốt."""),
		],
		"diagram": """Shard key = createdAt (đơn điệu)
 insert ->  [A: chunk cũ] [B: chunk cũ] [C: chunk MỚI]
              nhàn          nhàn          NÓNG 100%

Shard key = { roomId:1, _id:'hashed' }
 room nhỏ : chunk (r12, h..) -> 1 shard  (targeted)
 room lớn : r99,h1 | r99,h2 | r99,h3
             |         |        |
          shard A   shard B  shard C
 index thường {roomId:1, createdAt:-1} cho phân trang""",
		"code": """// quan sát tải và phân phối
db.messages.getShardDistribution();
db.messages.aggregate([{ $collStats: { storageStats: {} } }]);
db.adminCommand({ balancerCollectionStatus: 'app.messages' });

// index thường phục vụ đọc theo phòng
db.messages.createIndex({ roomId: 1, createdAt: -1 });

// đổi shard key online (5.0+)
sh.reshardCollection('app.messages', { roomId: 1, _id: 'hashed' });

// huỷ nếu chưa commit
sh.abortReshardCollection('app.messages');""",
		"qa_q": "Tại sao sau khi chuyển sang hashed shard key, query theo phòng lại chậm hơn trước, và bạn cứu bằng cách nào mà không đổi lại?",
		"qa_a": "Hashed trên _id thuần túy làm filter roomId không còn tiền tố của shard key, mongos phải hỏi mọi shard rồi merge. Cứu bằng cách đưa roomId làm tiền tố của shard key (compound shard key chứa 1 trường băm, hỗ trợ từ MongoDB 4.4) để truy vấn có roomId được targeted, giữ phần băm ở hậu tố để rải tin của phòng lớn, và thêm index thường { roomId: 1, createdAt: -1 } cho phân trang. Đo bằng tỷ lệ SHARD_MERGE trong explain trước và sau.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_mg_lookup_dashboard",
		"topic": "Aggregation & Search",
		"level": "adv",
		"title": "Dashboard doanh thu 30 giây: $lookup, thứ tự stage và Computed Pattern",
		"sections": [
			("1. Triệu chứng", """Trang dashboard doanh thu theo khu vực gọi một pipeline trên `orders`: $lookup sang `customers` để lấy region, $lookup sang `products` để lấy danh mục, rồi $match theo ngày và status, cuối cùng $group theo region. Ví dụ minh hoạ: chạy vài chục giây, CPU primary cao, và đôi khi lỗi vượt giới hạn bộ nhớ của stage $group (100MB nếu không cho phép dùng đĩa)."""),
			("2. Chẩn đoán", """Chạy db.orders.explain('executionStats').aggregate([...]) và đọc theo thứ tự:
- Stage đầu ($cursor hoặc COLLSCAN/IXSCAN): totalDocsExamined so với nReturned. Nếu quét cả collection rồi mới lọc theo ngày, $match đang đứng sau $lookup hoặc thiếu index.
- Stage $lookup: xem số lần quét collection (collectionScans), indexesUsed, totalDocsExamined. Nếu foreignField không có index thì mỗi document gốc kích hoạt một lần quét collection ngoài: độ phức tạp tích n x m.
- Thời gian từng stage ở executionTimeMillisEstimate.
Profiler (db.setProfilingLevel(1, { slowms: 500 })) và db.system.profile cho planSummary, keysExamined, docsExamined. Dùng db.currentOp({ secs_running: { $gt: 10 } }) để thấy pipeline đang chạy lâu."""),
			("3. Nguyên nhân gốc", """Ba vấn đề cộng hưởng:
1) $match theo createdAt và status đứng sau hai $lookup. Optimizer chỉ có thể đẩy $match lên trước khi điều kiện chỉ dùng field của document gốc; điều kiện liên quan field đã nối thì không đẩy được. Kết quả: nối hàng triệu document rồi mới loại phần lớn.
2) foreignField của một $lookup không có index, hoặc $lookup kéo cả document `products` lớn trong khi chỉ cần category.
3) Dữ liệu region là thông tin ít đổi nhưng được tính lại bằng join cho mỗi lần xem, trên toàn bộ lịch sử. Bản chất là bài toán đọc-nhiều nhưng tính toán nằm ở thời điểm đọc."""),
			("4. Phương án", """A. Tối ưu pipeline: $match và $project lên đầu, index { status: 1, createdAt: 1 }, $lookup chỉ cho phần dữ liệu cần, index trên foreignField, dùng $lookup dạng pipeline với $project nhỏ. Rẻ, không đổi schema; nhưng vẫn tỷ lệ với số đơn trong kỳ.
B. Extended Reference / denormalize: lúc tạo đơn, ghi sẵn region và categoryId vào order. Bỏ hẳn $lookup khi báo cáo. Đánh đổi: dữ liệu có thể lệch khi khách đổi region (thường chấp nhận vì báo cáo cần giá trị tại thời điểm đặt).
C. Computed Pattern: collection `daily_revenue` lưu tổng theo (ngày, region), cập nhật bằng $inc khi ghi hoặc job $merge định kỳ. Dashboard đọc vài chục document.
D. Chuyển truy vấn phân tích sang secondary gắn tag hoặc node analytics để tách tải. Không giảm chi phí, chỉ cô lập."""),
			("5. Cách chọn", """Chọn B + C và giữ A cho truy vấn ad-hoc. B cắt $lookup khỏi đường nóng. C biến phép tính O(số đơn) thành O(số ngày x region).
Job cập nhật: mỗi 5 phút, $match các đơn có updatedAt trong cửa sổ, xác định tập ngày bị ảnh hưởng, rồi tính lại trọn các ngày đó: $group theo ngày và region, $merge vào daily_revenue với whenMatched: 'replace'. Vì thay thế toàn bộ tổng của ngày từ dữ liệu gốc, job idempotent, chạy lại không cộng trùng. Cách $inc khi ghi nhanh hơn nhưng khó sửa khi có hoàn tiền hoặc huỷ đơn.
Hoàn tiền xử lý bằng cách tính lại ngày đó từ dữ liệu gốc: đúng đắn trước, nhanh sau."""),
			("6. Rollout, rollback, đo lại", """1) Thêm index và sửa thứ tự stage (rủi ro thấp) rồi đo lại executionStats.
2) Thêm field region vào order cho đơn mới. Backfill đơn cũ bằng aggregation: $lookup lấy region từ customers rồi $merge vào chính collection orders (whenMatched: 'merge'; cho phép từ 4.4), chạy theo lô khoảng ngày để không dồn tải.
3) Chạy song song bản mới (đọc daily_revenue) và bản cũ ở chế độ bóng, so sánh tổng theo ngày, ghi chênh lệch vào log.
4) Chuyển dashboard bằng feature flag; rollback là bật lại đường cũ.
Đo lại: executionTimeMillis, totalDocsExamined, p95 của endpoint, CPU primary."""),
			("7. Bài học và bẫy phỏng vấn", """Bẫy 1: "$lookup là JOIN nên dùng thoải mái" - nó là join trong bộ nhớ, chi phí tỷ lệ với số document nối.
Bẫy 2: thêm allowDiskUse cho nhẹ lỗi bộ nhớ rồi dừng; nên coi đó là triệu chứng.
Bẫy 3: tối ưu truy vấn khi vấn đề là mô hình dữ liệu.
Câu Staff: tách đường ghi/đường đọc, chọn thời điểm tính (lúc ghi, lúc nền, lúc đọc), đo từng stage bằng explain, và có kế hoạch đối chiếu kết quả trước khi chuyển."""),
		],
		"diagram": """Trước (chậm):
 orders --> $lookup customers --> $lookup products
        --> $match(ngày,status) --> $group(region)
        ^ nối hàng triệu rồi mới lọc

Sau:
 job 5 phút                      dashboard
 orders -$match(cửa sổ)          +--------------+
   -$group(ngày,region)  -----> | daily_revenue|
   -$merge(replace)             | (ngày,region)|
                                +--------------+
 order có sẵn region (Extended Reference)""",
		"code": """db.orders.createIndex({ status: 1, createdAt: 1 });

// tính lại trọn ngày hôm nay từ dữ liệu gốc (idempotent)
const day = new Date(); day.setUTCHours(0, 0, 0, 0);
db.orders.aggregate([
  { $match: { status: 'PAID', createdAt: { $gte: day } } },
  { $group: {
      _id: { day: { $dateTrunc: { date: '$createdAt', unit: 'day' } }, region: '$region' },
      revenue: { $sum: '$total' },
      orders: { $sum: 1 }
  } },
  { $merge: { into: 'daily_revenue', on: '_id', whenMatched: 'replace', whenNotMatched: 'insert' } }
]);
db.daily_revenue.find({ '_id.day': { $gte: ISODate('2026-12-01') } });""",
		"qa_q": "Job $merge chỉ gộp đơn trong cửa sổ 2 giờ rồi replace tổng ngày. Vì sao đó là bug, và sửa thế nào?",
		"qa_a": "Nếu ngày đó có đơn nằm ngoài cửa sổ, kết quả group chỉ phản ánh một phần ngày nhưng whenMatched: 'replace' ghi đè tổng đầy đủ bằng tổng thiếu. Sửa bằng cách xác định tập ngày bị ảnh hưởng trong cửa sổ rồi tính lại toàn bộ các ngày đó (match theo createdAt của cả ngày), hoặc dùng whenMatched với pipeline cộng dồn có khoá chống đếm trùng. Chọn cách tính lại cả ngày vì đúng và idempotent, chi phí chỉ tỷ lệ với vài ngày.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_mg_flashsale_idempotent_payment",
		"topic": "Atomic Update & Concurrency",
		"level": "adv",
		"title": "Flash sale: oversell, thanh toán trùng và bão WriteConflict",
		"sections": [
			("1. Triệu chứng", """Đợt flash sale một SKU có 500 tồn kho. Sau 3 phút (ví dụ minh hoạ):
- inventory.stock có giá trị âm: bán quá số có.
- Một số khách bị trừ tiền hai lần vì app mobile retry khi mạng chập chờn.
- Sau khi bọc logic trong transaction, lỗi WriteConflict và TransientTransactionError xuất hiện hàng loạt, p99 checkout tăng, throughput thấp hơn trước."""),
			("2. Chẩn đoán", """Phát hiện oversell: db.inventory.find({ stock: { $lt: 0 } }). Phát hiện thanh toán trùng:
db.payments.aggregate([{ $group: { _id: '$orderId', n: { $sum: 1 } } }, { $match: { n: { $gt: 1 } } }])
Với transaction: db.serverStatus().transactions cho totalStarted, totalCommitted, totalAborted, currentOpen; tỷ lệ abort cao là dấu hiệu xung đột. db.currentOp({ 'transaction': { $exists: true } }) liệt kê transaction đang mở. Log mongod ghi WriteConflict. Nhớ transactionLifetimeLimitSeconds mặc định 60 giây: transaction dài bị huỷ.
Dùng explain trên filter của điều kiện stock để chắc chắn nó truy cập bằng index { sku: 1 } chứ không quét."""),
			("3. Nguyên nhân gốc", """Ba lỗi khác nhau bị trộn thành một triệu chứng.
1) Read-then-write: app đọc stock, kiểm tra trong code, rồi ghi. Hai request cùng đọc stock = 1 và cùng ghi. Gốc của oversell là kiểm tra điều kiện tách rời khỏi ghi.
2) Không có idempotency key: retry của client là request mới với server; transaction hay retryable writes không giúp vì chỉ dedup trong cùng session và txnNumber, không giữa hai lần submit khác nhau của người dùng.
3) Một document nóng (một SKU) trong transaction: khi hai transaction cùng sửa một document, transaction đến sau gặp WriteConflict và abort ngay thay vì chờ. Với 1 SKU và hàng nghìn request, phần lớn bị abort và retry, tạo bão."""),
			("4. Phương án", """A. Atomic single-document: updateOne({ sku, stock: { $gte: qty } }, { $inc: { stock: -qty } }). Một document luôn atomic, không cần transaction, nên không có abort kiểu transaction (các thao tác ghi cùng document xếp hàng tuần tự). Đánh đổi: bước còn lại (tạo order, ghi thanh toán) là thao tác khác, cần bù trừ (saga) khi lỗi.
B. Multi-document transaction gói cả trừ kho, tạo order, ghi sổ. Đúng ngữ nghĩa all-or-nothing nhưng hot document gây abort, cần withTransaction để tự retry, tốn thêm snapshot và oplog.
C. Reservation: bước 1 giữ chỗ bằng A kèm bản ghi `reservations` có expiresAt; bước 2 thanh toán idempotent; bước 3 xác nhận bằng chuyển trạng thái. Hết hạn thì job hoàn kho.
D. Chia nhỏ tồn kho thành N bộ đếm (stock sharding) để giảm tranh chấp cho SKU cực nóng, đánh đổi là phức tạp khi tổng còn ít."""),
			("5. Cách chọn", """Chọn C, dùng A làm lõi.
- Giữ chỗ: updateOne với điều kiện stock >= qty trong filter. matchedCount = 0 nghĩa là hết hàng, trả lỗi sớm, không tốn transaction.
- Idempotency: unique index { idempotencyKey: 1 } trên `orders` (client sinh key theo phiên checkout). insertOne bị E11000 thì đọc lại order đã có và trả đúng kết quả cũ.
- Thanh toán: gọi cổng thanh toán với chính idempotency key đó. Khi nhận webhook, chuyển PENDING sang PAID bằng filter có status: 'PENDING' (optimistic): chỉ một lần thắng.
- Cần all-or-nothing nhỏ (ghi sổ cái + đổi trạng thái order): dùng withTransaction ngắn, hai document ít tranh chấp, writeConcern majority.
Transaction nhỏ và ngắn, tránh đặt document nóng bên trong."""),
			("6. Rollout, rollback, đo lại", """1) Thêm unique index trên idempotencyKey bằng build ngoài giờ cao điểm; kiểm tra không có trùng sẵn.
2) Viết test đồng thời: 2.000 request song song cho 500 tồn kho, invariant cần giữ: stock >= 0, số order PAID <= 500, mỗi key đúng một order.
3) Rollout bằng cờ theo phần trăm lưu lượng; rollback là tắt cờ vì schema chỉ thêm field.
4) Đo: tỷ lệ abort trong serverStatus().transactions, p99 checkout, số E11000 (kỳ vọng > 0 vì retry), job đối soát stock với tổng reservation.
Cần job hoàn kho cho reservation quá hạn và đối soát định kỳ."""),
			("7. Bài học và bẫy phỏng vấn", """Bẫy 1: "dùng transaction là đủ" - transaction không thay cho idempotency và còn làm xấu hot document.
Bẫy 2: không xử lý UnknownTransactionCommitResult: khi commit không rõ kết quả phải retry commit chứ không chạy lại cả logic.
Bẫy 3: tin wtimeout nghĩa là ghi thất bại; nó chỉ nghĩa chưa đủ xác nhận trong thời hạn.
Staff: tách ba vấn đề (điều kiện nguyên tử, idempotency, tranh chấp), mỗi cái dùng đúng công cụ nhỏ nhất, và chứng minh bằng test đồng thời có invariant."""),
		],
		"diagram": """Client --key=K--> API
  1) inventory.updateOne({sku, stock>=q},{$inc:-q})
        matched=0 -> hết hàng (trả sớm)
  2) orders.insert({idemKey:K, status:PENDING})
        E11000 -> đọc order cũ, trả lại
  3) cổng thanh toán (key=K)
  4) webhook: orders.updateOne({_id, status:PENDING},
        {$set:{status:PAID}})  <- chỉ 1 lần thắng
  5) job: reservation hết hạn -> $inc stock +q""",
		"code": """db.orders.createIndex({ idempotencyKey: 1 }, { unique: true });

const r = db.inventory.updateOne(
  { sku: 'A1', stock: { $gte: 2 } },
  { $inc: { stock: -2 } }
);
if (r.matchedCount === 0) throw new Error('SOLD_OUT');

try {
  db.orders.insertOne({ idempotencyKey: 'K-123', sku: 'A1', qty: 2,
                        status: 'PENDING', createdAt: new Date() });
} catch (e) {
  if (e.code !== 11000) throw e;   // trùng key: trả order cũ
}

const s = db.getMongo().startSession();
s.withTransaction(() => {
  const o = s.getDatabase('shop');
  o.orders.updateOne({ idempotencyKey: 'K-123', status: 'PENDING' }, { $set: { status: 'PAID' } });
  o.ledger.insertOne({ ref: 'K-123', amount: 200 });
}, { readConcern: { level: 'snapshot' }, writeConcern: { w: 'majority' } });""",
		"qa_q": "Khách nhấn thanh toán, request time-out ở client nhưng server đã commit. Khách bấm lại. Bảo đảm exactly-once ở đâu trong thiết kế này?",
		"qa_a": "Không có exactly-once thuần ở mạng, ta đạt tác dụng một lần bằng at-least-once cộng idempotency. Mỗi lần submit mang cùng idempotencyKey. Unique index làm lần chèn thứ hai thất bại E11000 và server trả kết quả của lần đầu. Cổng thanh toán nhận cùng key để không trừ tiền hai lần. Chuyển trạng thái PENDING sang PAID dùng filter theo status nên chạy lại là no-op. Với commit không rõ kết quả trong transaction thì retry commit theo nhãn UnknownTransactionCommitResult.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_mg_changestream_outbox_kafka",
		"topic": "Change Streams, Outbox & CDC",
		"level": "adv",
		"title": "Change Streams đẩy Outbox sang Kafka: resume token và oplog window",
		"sections": [
			("1. Triệu chứng", """Service `orders` ghi order và một document `outbox` cùng transaction. Một worker mở change stream trên `outbox` và produce sang Kafka. Sau một đợt bảo trì worker dừng 6 giờ, khi bật lại (ví dụ minh hoạ):
- Worker crash ngay với lỗi ChangeStreamHistoryLost (mã 286): resume token trỏ vào đoạn oplog đã bị ghi đè.
- Đội tạm thời khởi động lại bằng cách bỏ token và chỉ nghe sự kiện mới, mất các sự kiện trong 6 giờ, đối soát thấy đơn không có event.
- Thỉnh thoảng Kafka nhận trùng event sau khi worker restart."""),
			("2. Chẩn đoán", """Oplog là hàng đợi vòng có kích thước cố định; change stream chỉ đọc lùi được trong phạm vi nó còn giữ.
- rs.printReplicationInfo() cho configured oplog size và log length start to end: đó là cửa sổ oplog hiện tại (tính bằng giờ). So với thời gian tối đa worker có thể ngừng.
- Xem entry cũ nhất: db.getSiblingDB('local').oplog.rs.find().sort({ $natural: 1 }).limit(1) lấy ts đầu cửa sổ. So với mốc thời gian của token đã lưu: cần lưu kèm một timestamp đọc được, vì phần _data của token là chuỗi mã hoá.
- Độ trễ consumer: lưu checkpoint { token, eventTime, savedAt } và đo hiệu số.
- Kiểm tra cursor đang mở: db.currentOp({ 'command.aggregate': { $exists: true }, 'originatingCommand.pipeline.0.$changeStream': { $exists: true } }) (hoặc $currentOp) để biết worker thực sự có đang chạy không.
- Kafka: kiểm tra offset và key trùng để định lượng mức nhân đôi."""),
			("3. Nguyên nhân gốc", """Hai nguyên nhân khác loại.
1) Cửa sổ oplog ngắn hơn thời gian nghỉ tối đa của consumer. Token chỉ tiếp tục được nếu vị trí còn trong oplog; khi đã bị ghi đè thì mất lịch sử không thể khôi phục từ change stream.
2) Ngữ nghĩa giao: worker produce rồi mới lưu token. Crash giữa hai bước nghĩa là lần sau resume từ token cũ và produce lại cùng event: at-least-once. Ngược lại, lưu token trước rồi mới produce thì crash làm mất event (at-most-once). Không có lựa chọn nào cho exactly-once ở tầng này.
Ngoài ra fullDocument: 'updateLookup' trả trạng thái hiện tại của document, không phải trạng thái tại thời điểm sự kiện, nên không dùng để tái dựng lịch sử."""),
			("4. Phương án", """A. Polling outbox: worker query { status: 'NEW' } sort _id, gửi Kafka, đánh dấu SENT. Không phụ thuộc oplog nên không bao giờ mất; đánh đổi là tải query định kỳ, cần partial index { status: 1, _id: 1 } với partialFilterExpression status NEW, và cần xử lý nhiều worker (claim bằng findOneAndUpdate).
B. Change stream tự viết: độ trễ thấp, đẩy thay vì kéo. Phải tự quản lý token, resume, oplog window và giám sát.
C. Connector có sẵn (MongoDB Kafka source connector, Debezium): quản lý offset, schema, cơ chế resume; thêm một thành phần vận hành và cấu hình.
D. Lai: change stream cho đường nhanh và job quét outbox NEW cũ hơn X phút để vá lỗ hổng khi lịch sử mất. Chi phí hai đường nhưng an toàn nhất."""),
			("5. Cách chọn", """Chọn D với B làm đường chính.
- Lưu checkpoint sau khi Kafka xác nhận (acks=all), trong cùng một collection `cdc_checkpoints` kèm eventTime. Chấp nhận at-least-once.
- Mỗi outbox có eventId duy nhất (UUID) và aggregateId. Key Kafka = aggregateId để giữ thứ tự theo aggregate trong một partition. Consumer idempotent: bảng đã xử lý theo eventId hoặc thao tác tự nhiên idempotent.
- Pipeline change stream chỉ $match operationType: 'insert' trên `outbox`, nên xoá hàng loạt (TTL dọn outbox đã gửi) không phát event thừa.
- Cứu hộ: nếu resume lỗi 286, vào chế độ quét: gửi mọi outbox có status NEW rồi mở stream mới từ hiện tại bằng startAtOperationTime lấy ngay trước khi quét để không hở.
- Tăng cửa sổ oplog: replSetResizeOplog với size (MB) và, từ 4.4, minRetentionHours; đặt theo kịch bản dừng tệ nhất cộng biên an toàn."""),
			("6. Rollout, rollback, đo lại", """1) Bắt đầu bằng chạy đường quét (A) làm chuẩn, đo độ trễ và tải. Thêm đường change stream ở chế độ bóng, so sánh event gửi ra.
2) Diễn tập: dừng worker 30 phút, bật lại và kiểm tra không mất event, đếm số trùng; sau đó diễn tập mất lịch sử bằng token cũ trên môi trường thử để xác nhận đường cứu hộ.
3) Rollback: tắt đường change stream, giữ đường quét. Vì cả hai chia sẻ eventId và consumer idempotent nên chuyển qua lại an toàn.
4) Giám sát: log length của oplog, độ trễ checkpoint (eventTime so với bây giờ), số outbox NEW cũ hơn 5 phút, lỗi 286, tỷ lệ trùng ở Kafka.
Cảnh báo khi độ trễ vượt một phần ba cửa sổ oplog."""),
			("7. Bài học và bẫy phỏng vấn", """Bẫy 1: "change stream đảm bảo không mất" - chỉ trong cửa sổ oplog.
Bẫy 2: nói exactly-once; thực tế là at-least-once cộng idempotency.
Bẫy 3: ghi vào outbox ngoài transaction với order, tạo dual write và lệch nhau khi lỗi giữa hai bước.
Bẫy 4: updateLookup tưởng trả bản cũ. Từ 6.0 có pre/post image bằng collMod changeStreamPreAndPostImages và fullDocumentBeforeChange khi thật sự cần.
Staff: nêu rõ chuỗi bảo đảm, kích thước cửa sổ theo kịch bản xấu nhất, đường cứu hộ khi mất lịch sử, và đo bằng số liệu cảnh báo."""),
		],
		"diagram": """app --tx--> orders + outbox(eventId, aggregateId)
                          |
                    oplog (cửa sổ N giờ)
                          |
        +-----------------+-----------------+
        | worker: $changeStream(insert)     |
        |   1) produce Kafka (key=aggId)    |
        |   2) lưu token + eventTime        |
        +-----------------+-----------------+
                          v
                 Kafka -> consumer idempotent
 job quét: outbox NEW > 5 phút -> gửi bù (vá lỗ hổng)""",
		"code": """const cp = db.cdc_checkpoints.findOne({ _id: 'outbox' });
const opts = cp ? { resumeAfter: cp.token } : {};
const cs = db.outbox.watch([{ $match: { operationType: 'insert' } }], opts);

while (!cs.isClosed()) {
  const ev = cs.tryNext();
  if (!ev) continue;
  // await kafka.send({ key: ev.fullDocument.aggregateId, value: ev.fullDocument })
  db.cdc_checkpoints.updateOne(
    { _id: 'outbox' },
    { $set: { token: ev._id, eventTime: ev.clusterTime, savedAt: new Date() } },
    { upsert: true }
  );
}
// tăng cửa sổ oplog: db.adminCommand({ replSetResizeOplog: 1, size: 16384 })""",
		"qa_q": "Worker nhận ChangeStreamHistoryLost. Bạn khôi phục thế nào để không mất event và không hở khoảng giữa lúc quét và lúc nghe mới?",
		"qa_a": "Lấy mốc thời gian T bằng operationTime hiện tại trước khi quét. Mở stream mới với startAtOperationTime = T để mọi thay đổi sau T được nghe. Rồi quét các outbox NEW (hoặc mọi outbox sau checkpoint cuối) và gửi bù; trùng giữa phần quét và phần stream được xoá bằng eventId idempotent ở consumer. Làm theo thứ tự này (mốc, mở stream, quét) mới không hở. Sau đó tăng cửa sổ oplog và đặt cảnh báo độ trễ.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_mg_failover_w1_rollback",
		"topic": "Transaction & Consistency",
		"level": "adv",
		"title": "Failover làm mất đơn: w:1, rollback và majority",
		"sections": [
			("1. Triệu chứng", """Sau một đêm mạng chập chờn, replica set 3 node bầu primary mới. Sáng hôm sau (ví dụ minh hoạ):
- Vài đơn app đã báo thành công và khách nhận email xác nhận, nhưng không tìm thấy trong database.
- Log của node cũ có dòng nói về rollback khi nó quay lại làm secondary.
- Không có lỗi nào trong log ứng dụng; mọi lệnh ghi đều trả ok."""),
			("2. Chẩn đoán", """Mục tiêu: chứng minh dữ liệu mất do rollback, và xác định cấu hình ghi.
- rs.status(): trạng thái từng member, optimeDate, lastHeartbeat; xem có election gần đây (electionTime), ai là primary hiện tại.
- rs.printSecondaryReplicationInfo() cho độ trễ replication của từng secondary: lag lớn tại thời điểm failover làm tăng lượng ghi chưa lan ra.
- Thư mục rollback trong dbpath của node cũ chứa file BSON theo namespace và thời gian: các document đã bị rollback. Đọc bằng bsondump, không xoá trước khi đối soát.
- Cấu hình ghi: xem connection string (w=1?), writeConcern trong code, và db.adminCommand({ getDefaultRWConcern: 1 }) (4.4+). Từ 5.0, default write concern ngầm định là majority, nhưng cụm có arbiter có thể vẫn là 1.
- Đối chiếu event: các order id trong email xác nhận nhưng thiếu trong collection."""),
			("3. Nguyên nhân gốc", """Với w:1, primary báo thành công ngay khi nó ghi xong cục bộ. Nếu primary mất liên lạc trước khi secondary nhận được oplog entry đó, một secondary khác (chưa có entry) thắng election. Khi node cũ trở lại, các thao tác chỉ có ở nó không nằm trong lịch sử đa số, nên bị rollback: loại khỏi dữ liệu và lưu sang file rollback. Với ứng dụng, đó là dữ liệu đã xác nhận rồi biến mất.
Hai yếu tố khác làm nặng thêm: đọc readConcern 'local' (mặc định) có thể thấy dữ liệu chưa được đa số xác nhận và sau đó biến mất, và không bật retryable writes nên lỗi tạm thời trong lúc election bị coi là thất bại hoặc bị lặp thủ công."""),
			("4. Phương án", """A. w: 'majority' cho mọi ghi quan trọng. Ghi chỉ được xác nhận khi đa số node có (và với journal mặc định, đã bền). Không bị rollback vì đã nằm trong lịch sử đa số. Đánh đổi: thêm một vòng mạng tới secondary, độ trễ ghi tăng; nếu mất đa số, ghi bị chặn (đó là đúng ý khi ưu tiên nhất quán).
B. Chia theo mức quan trọng: majority cho đơn hàng và tiền, w:1 cho log, telemetry chấp nhận mất. Cân bằng chi phí, nhưng phải kỷ luật theo collection.
C. Thêm readConcern 'majority' (và causal consistency trong session) cho đọc dùng để quyết định. Tránh quyết định dựa trên dữ liệu có thể bị rollback.
D. Retryable writes (mặc định bật ở driver hiện đại): tự retry đúng một lần khi gặp lỗi mạng hoặc election, ghi thực hiện nhiều nhất một lần. Không thay thế cho majority.
Lưu ý kiến trúc PSA (hai data node và một arbiter): khi một data node ngừng, majority commit point có thể không tiến, tạo áp lực cache; ưu tiên 3 data node."""),
			("5. Cách chọn", """Chọn B với A cho đường tiền, kèm C và D.
- Connection string: w=majority, retryWrites=true; đặt wtimeoutMS hoặc timeout phía driver để không treo vô hạn.
- Hiểu đúng timeout: hết thời hạn majority không có nghĩa ghi thất bại, chỉ là chưa đủ xác nhận. App phải coi kết quả là không rõ và dựa vào idempotency key khi thử lại.
- Đọc quan trọng dùng readConcern: 'majority' (hoặc 'linearizable' cho truy vấn một document khi thật cần, đi kèm maxTimeMS vì tốn kém).
- Chạy mọi xử lý hậu ghi (email, event) sau khi majority xác nhận, hoặc qua outbox cùng transaction."""),
			("6. Rollout, rollback, đo lại", """1) Đo baseline latency ghi p50/p99 với w:1 để biết chi phí. Đổi cấu hình theo từng service, canary trước.
2) Diễn tập hỗn loạn trên môi trường thử: tải ghi liên tục có đếm (mỗi ghi một số tuần tự), gọi rs.stepDown(60) hoặc chặn mạng primary giữa chừng, kết thúc so sánh số được xác nhận với số tồn tại. Với w:1 kỳ vọng thấy thiếu; với majority kỳ vọng không thiếu.
3) Rollback cấu hình đơn giản là đổi lại tham số, nhưng chấp nhận lại rủi ro.
4) Giám sát: độ trễ replication, số election, rollback đếm trong log, p99 ghi.
5) Khôi phục dữ liệu đã rollback: đọc file BSON, so với dữ liệu hiện tại, chèn bù có chủ ý (thường có tương tác nghiệp vụ)."""),
			("7. Bài học và bẫy phỏng vấn", """Bẫy 1: "replica set nên không mất dữ liệu" - chỉ với majority.
Bẫy 2: "journal: true thì an toàn" - j chỉ nói ghi đã vào journal của primary, không nói đã nhân bản.
Bẫy 3: nhầm majority write với majority read: hai bảo đảm khác nhau.
Staff: biết phân biệt ghi/đọc, biết đo chi phí, có test hỗn loạn chứng minh, và nói được chuyện không rõ kết quả sau timeout."""),
		],
		"diagram": """t0  P ghi order#9 (w:1) -> ok -> email xác nhận
t1  P mất mạng, S1,S2 chưa nhận order#9
t2  S1 thắng election (lịch sử không có #9)
t3  P cũ quay lại -> ROLLBACK #9 -> file rollback/
    => khách thấy xác nhận, DB không có đơn

với w:'majority':
 P ghi #9 -> chờ S1 hoặc S2 có #9 -> mới ok
 election sau đó luôn giữ #9""",
		"code": """// ghi quan trọng
db.orders.insertOne(
  { _id: ObjectId(), userId: 'u1', total: 250, idempotencyKey: 'K-9' },
  { writeConcern: { w: 'majority', wtimeout: 5000 } }
);

// đọc dùng để quyết định
db.orders.find({ userId: 'u1' }).readConcern('majority');

// chẩn đoán
rs.status();
rs.printSecondaryReplicationInfo();
db.adminCommand({ getDefaultRWConcern: 1 });

// diễn tập trên môi trường thử: ép primary nhường
rs.stepDown(60);""",
		"qa_q": "Ghi với w:'majority' nhưng gặp lỗi time-out ở wtimeout. Bạn có thử lại không, và làm sao không tạo đơn trùng?",
		"qa_a": "Time-out majority nghĩa là chưa đủ xác nhận trong thời hạn chứ không nghĩa ghi thất bại: document có thể đã nằm trên primary và sẽ được nhân bản sau, hoặc bị rollback nếu primary đổi. Vì vậy thử lại phải idempotent: chèn kèm idempotencyKey có unique index, hoặc upsert theo khoá tự nhiên. Sau retry đọc lại với readConcern majority để biết trạng thái cuối. Không bao giờ thử lại bằng insert mới không khoá.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_mg_index_explosion_esr",
		"topic": "Index, ESR & Explain",
		"level": "adv",
		"title": "Collection 14 index: ghi chậm, RAM đầy và dọn bằng ESR + hideIndex",
		"sections": [
			("1. Triệu chứng", """Collection `orders` qua nhiều năm được thêm index mỗi khi có truy vấn chậm. Hiện có 14 index. Ví dụ minh hoạ:
- Insert và update chậm dần, p99 ghi tăng.
- Dung lượng index lớn hơn dữ liệu; working set không còn vừa RAM, cache miss nhiều.
- Truy vấn chính vẫn đôi khi chậm và dính lỗi sort vượt 100MB.
- Mỗi lần build index mới là một sự kiện lớn."""),
			("2. Chẩn đoán", """Tách ba việc: index nào không dùng, index nào trùng, và truy vấn chính chạy đúng index chưa.
1) Dùng $indexStats: db.orders.aggregate([{ $indexStats: {} }]). Mỗi index có accesses.ops và accesses.since (số lần dùng kể từ khi khởi động hoặc tạo). Index có ops thấp trong thời gian đủ dài là ứng viên bỏ. Cẩn thận: bộ đếm reset khi restart và không nhìn thấy tác vụ định kỳ như báo cáo cuối tháng.
2) Kích thước: db.orders.stats().indexSizes hoặc $collStats storageStats.indexSizes. So với tổng.
3) Trùng: index { a: 1 } là tiền tố của { a: 1, b: 1 } nên thường thừa.
4) Truy vấn chính: db.orders.find({ tenantId: 't1', status: { $in: ['PAID', 'SHIPPED'] }, createdAt: { $gte: d } }).sort({ createdAt: -1 }).explain('executionStats'). Đọc winningPlan có stage SORT không, so totalKeysExamined, totalDocsExamined với nReturned, và rejectedPlans để thấy index nào thua."""),
			("3. Nguyên nhân gốc", """Mỗi index là một cấu trúc phải cập nhật trên mọi insert và delete, và trên update chạm field được đánh index. 14 index nghĩa là mỗi insert sinh 14 lần ghi index cộng một ghi dữ liệu. Index không dùng vẫn tốn RAM và I/O.
Index mọc vì chữa từng truy vấn riêng lẻ, không theo quy tắc ESR (Equality, Sort, Range): có index đặt Range trước Sort nên engine phải sort trong bộ nhớ; có index đặt field ít chọn lọc trước. Truy vấn chính không có index đúng thứ tự nên vẫn SORT và bị giới hạn 100MB.
Lỗi quy trình: không có bước dọn, và không đo lại sau khi thêm."""),
			("4. Phương án", """A. Dọn: bỏ index thừa và không dùng; giữ tập nhỏ phục vụ đúng truy vấn đã biết.
B. Thiết kế lại theo ESR: với truy vấn trên, equality tenantId, rồi sort createdAt, rồi range/lọc còn lại. Index { tenantId: 1, createdAt: -1, status: 1 }. Với $in nhiều giá trị trên status đứng trước sort, engine có thể phải gộp nhiều nhánh; đưa status sau createdAt giữ thứ tự sort, status được lọc ngay trong index mà không cần fetch.
C. Partial index: nếu 90% truy vấn chỉ quan tâm đơn còn mở, { createdAt: 1 } với partialFilterExpression { status: 'OPEN' } nhỏ hơn rất nhiều. Điều kiện: truy vấn phải bao hàm điều kiện của filter.
D. Giữ nguyên, tăng RAM. Không giải quyết, chỉ trì hoãn."""),
			("5. Cách chọn", """Chọn A + B (+ C ở nơi hợp lý). Nguyên tắc: không xoá ngay, ẩn trước.
- db.orders.hideIndex('idx_name') (4.4+): index vẫn được cập nhật nhưng planner không dùng, nên bật lại tức thì và không phải build lại. Đây là thử nghiệm xoá an toàn.
- Quan sát qua đủ chu kỳ nghiệp vụ (kể cả cuối tháng, báo cáo định kỳ) rồi mới dropIndex.
- Build index mới ngoài giờ cao điểm. Từ 4.4, build dùng commit quorum trên các member; theo dõi bằng currentOp (trường progress của createIndexes).
- Quy tắc ESR có ngoại lệ: nếu range rất chọn lọc, có thể đặt range trước để thu hẹp mạnh, rồi chấp nhận sort; quyết định bằng explain trên dữ liệu thật, không theo giáo điều."""),
			("6. Rollout, rollback, đo lại", """1) Chụp baseline: explain của 5 truy vấn chính, p99 ghi, indexSizes, tỷ lệ cache hit.
2) Tạo index ESR mới. Chạy lại explain với hint để so với index cũ: kỳ vọng không còn SORT, keysExamined gần nReturned.
3) hideIndex cho từng index nghi ngờ, từng cái một, theo dõi p99 đọc và slow query log.
4) Rollback: unhideIndex là tức thì. Chỉ dropIndex sau thời gian quan sát; trước khi xoá, lưu định nghĩa bằng db.orders.getIndexes() để tạo lại.
5) Đo lại: số index, tổng indexSizes, p99 ghi, tỷ lệ truy vấn có SORT stage."""),
			("7. Bài học và bẫy phỏng vấn", """Bẫy 1: "thêm index không hại" - mỗi index là thuế trên mọi lần ghi và RAM.
Bẫy 2: xoá index theo $indexStats trong một tuần mà bỏ lỡ job cuối tháng.
Bẫy 3: IXSCAN không đồng nghĩa nhanh; xem tỷ lệ keysExamined / nReturned.
Staff: có quy trình vòng đời index (đề xuất, đo, ẩn, xoá), dùng explain làm bằng chứng, nêu được ngoại lệ của ESR và chi phí ghi."""),
		],
		"diagram": """14 index -> mỗi insert = 1 ghi data + 14 ghi index

Trước (SORT trong RAM):
 IXSCAN {tenantId,status,createdAt}
   -> FETCH -> SORT(createdAt) -> LIMIT   [blocking]

Sau (ESR):
 index {tenantId:1, createdAt:-1, status:1}
   E = tenantId   S = createdAt   R/lọc = status
 IXSCAN -> FETCH -> LIMIT                 [đã sort sẵn]

 quy trình: $indexStats -> hideIndex -> quan sát -> drop""",
		"code": """db.orders.aggregate([{ $indexStats: {} }, { $sort: { 'accesses.ops': 1 } }]);

db.orders.createIndex({ tenantId: 1, createdAt: -1, status: 1 });

db.orders.find({ tenantId: 't1', status: { $in: ['PAID', 'SHIPPED'] }, createdAt: { $gte: ISODate('2026-11-01') } })
  .sort({ createdAt: -1 }).limit(50).explain('executionStats');

db.orders.hideIndex('tenantId_1_status_1_createdAt_1');
// quan sát đủ chu kỳ; cần lui lại:
db.orders.unhideIndex('tenantId_1_status_1_createdAt_1');
// chắc chắn rồi mới:
db.orders.dropIndex('tenantId_1_status_1_createdAt_1');""",
		"qa_q": "explain cho thấy index mới đúng ESR nhưng planner vẫn chọn index cũ. Bạn điều tra và xử lý thế nào?",
		"qa_a": "Xem rejectedPlans và trialPeriod: planner chạy thử các plan và chọn plan trả kết quả nhanh nhất trong lượt thử, nên với giá trị tham số lệch (một tenant rất lớn) plan cũ có thể thắng. Kiểm tra phân phối giá trị bằng explain với vài tenant khác nhau, xem plan cache (db.orders.getPlanCache().list()) và xoá plan cache cho query shape đó. Kiểm tra index mới có bị hidden hoặc chưa build xong. Khi cần thì hideIndex index cũ để buộc dùng index mới, hoặc dùng hint tạm thời rồi sửa thiết kế nếu planner đúng.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_mg_timeseries_ttl_lifecycle",
		"topic": "Ops, TTL & Data Lifecycle",
		"level": "adv",
		"title": "Dữ liệu sự kiện 2 tỉ document: TTL, time-series và vòng đời dữ liệu",
		"sections": [
			("1. Triệu chứng", """Collection `events` (log hành vi) có TTL index trên `ts` giữ 90 ngày. Ví dụ minh hoạ:
- Mỗi sáng (khi lượng hết hạn dồn lại) I/O delete tăng, p99 đọc ghi trên cùng cụm tăng và replication lag nhích lên.
- Dung lượng đĩa không giảm dù đã xoá hàng triệu document.
- Index { ts: 1 } cùng các index phụ lớn gần bằng dữ liệu.
- Đội muốn giữ dữ liệu 1 năm cho phân tích nhưng chi phí đĩa tăng."""),
			("2. Chẩn đoán", """- db.serverStatus().metrics.ttl cho passes và deletedDocuments của TTL monitor; so tốc độ xoá với tốc độ ghi, xem delete có đuổi kịp không.
- db.events.aggregate([{ $collStats: { storageStats: {} } }]): storageSize, freeStorageSize (dung lượng tái sử dụng trong file), indexSizes, avgObjSize. File không co lại sau xoá vì WiredTiger giữ khoảng trống để tái dùng; compact mới trả về hệ điều hành và cần cân nhắc vận hành.
- Replication lag lúc cao điểm xoá: rs.printSecondaryReplicationInfo().
- Mỗi delete là một thao tác oplog; xem tốc độ oplog bằng log length và dung lượng.
- Đọc db.events.getIndexes() để thấy index nào là gánh nặng cho cả insert lẫn delete (mỗi document bị xoá phải gỡ khỏi mọi index)."""),
			("3. Nguyên nhân gốc", """TTL index xoá từng document theo lô trong một thread nền chạy theo chu kỳ (khoảng mỗi 60 giây). Mỗi document xoá là một thao tác ghi đầy đủ: gỡ khỏi mọi index, ghi oplog, nhân bản sang secondary. Khi dữ liệu có tốc độ ghi đều, việc xoá cũng đều, nhưng chi phí xoá tương đương chi phí ghi và tranh tài nguyên với tải chính. Khi có đợt nhập lớn cùng lúc, 90 ngày sau lại có một cơn bão xoá.
Về bản chất: xoá từng document là cách đắt nhất để bỏ dữ liệu theo thời gian. Cách rẻ là bỏ cả khối dữ liệu cùng tuổi."""),
			("4. Phương án", """A. Giữ TTL, điều chỉnh: ít index hơn, jitter hạn (ngày hết hạn rải đều thay vì cùng thời điểm), theo dõi tốc độ. Ít thay đổi nhưng chi phí xoá vẫn có.
B. Time-series collection (5.0+): createCollection với timeseries { timeField, metaField, granularity } và expireAfterSeconds. Dữ liệu được gom vào bucket nội bộ, nén tốt hơn, index nhỏ hơn; hết hạn theo bucket (bucket bị xoá khi mọi document trong đó đã quá hạn) rẻ hơn xoá từng document. Đánh đổi: hạn chế về update/delete lẻ và loại index tuỳ phiên bản (kiểm tra tài liệu bản đang dùng); dữ liệu nên append-only.
C. Collection theo kỳ (events_2026_11...): hết hạn bằng drop() cả collection, thao tác metadata gần như tức thì. Đánh đổi: truy vấn xuyên kỳ phải nối nhiều collection (hoặc dùng $unionWith) và quản lý tạo/xoá kỳ.
D. Lưu trữ lạnh: xuất dữ liệu cũ sang object storage rồi xoá (Atlas có Online Archive; tự vận hành thì dùng job xuất rồi xoá theo lô). Chi phí vận hành và truy vấn dữ liệu lạnh chậm hơn."""),
			("5. Cách chọn", """Chọn B cho luồng sự kiện append-only, kèm D cho phần giữ lâu hơn 90 ngày.
- timeField: ts. metaField: nguồn phát (ví dụ deviceId hoặc service), chứa giá trị ít đổi để bucket tốt. granularity chọn theo tần suất (seconds, minutes, hours) khớp khoảng thời gian giữa các sự kiện của cùng nguồn.
- expireAfterSeconds đặt ngay lúc tạo hoặc đổi bằng collMod. 90 ngày là 7.776.000 giây.
- Truy vấn luôn có điều kiện khoảng thời gian trên ts và (nếu có) metaField để chỉ chạm ít bucket.
- Bản sao 1 năm cho phân tích: job hằng đêm tổng hợp theo ngày vào collection `events_daily` (Computed Pattern) giữ lâu hơn nhiều với dung lượng nhỏ.
Không chọn C vì truy vấn thường xuyên cắt ngang nhiều kỳ."""),
			("6. Rollout, rollback, đo lại", """1) Tạo `events_ts` theo thiết kế mới. Ghi kép từ ứng dụng (cờ cấu hình), để dữ liệu mới vào cả hai.
2) Chuyển dữ liệu lịch sử theo lô khoảng thời gian bằng insertMany (checkpoint theo ts để chạy lại được). $out sang time-series collection chỉ có từ 7.0, nên kiểm tra phiên bản trước khi dùng.
3) So sánh count và tổng theo ngày giữa hai nguồn.
4) Chuyển đọc, quan sát một chu kỳ. Rollback: tắt cờ, nguồn cũ vẫn còn đủ. Chỉ bỏ collection cũ sau khi hết hạn quan sát; bỏ cả collection là thao tác tức thì nên thực hiện có kiểm soát và đã có sao lưu.
5) Đo lại: storageSize và indexSizes (so trước/sau), metrics.ttl, replication lag, p99.
Ghi lại ngày hết hạn đầu tiên để theo dõi sự kiện đầu tiên của TTL mới."""),
			("7. Bài học và bẫy phỏng vấn", """Bẫy 1: "đã xoá thì dung lượng giảm ngay" - WiredTiger tái sử dụng chỗ trống, không trả hệ điều hành.
Bẫy 2: coi TTL là hẹn giờ chính xác: nó chạy theo chu kỳ, có thể trễ; truy vấn nghiệp vụ vẫn phải lọc theo thời gian.
Bẫy 3: chọn metaField có giá trị thay đổi liên tục làm bucket vô nghĩa.
Staff: nói về chi phí xoá từng document so với bỏ khối, hạn chế của time-series theo phiên bản, và vòng đời nhiều tầng nóng, ấm, lạnh có đo lường."""),
		],
		"diagram": """TTL thường: xoá từng document
 doc doc doc doc ... (mỗi cái: gỡ index + oplog + replicate)

Time-series: xoá theo bucket
 [bucket t1] [bucket t2] [bucket t3] [bucket t4]
   hết hạn     hết hạn     còn        còn
   -> bỏ cả bucket (rẻ hơn nhiều)

Vòng đời:
 nóng 0-90d  events_ts (TTL theo bucket)
 ấm   >90d   events_daily (tổng hợp theo ngày)
 lạnh >1y    export object storage""",
		"code": """db.createCollection('events_ts', {
  timeseries: { timeField: 'ts', metaField: 'source', granularity: 'minutes' },
  expireAfterSeconds: 7776000   // 90 ngày
});

db.events_ts.insertOne({ ts: new Date(), source: 'web', type: 'click', userId: 'u1' });

db.events_ts.aggregate([
  { $match: { source: 'web', ts: { $gte: ISODate('2026-12-01'), $lt: ISODate('2026-12-02') } } },
  { $group: { _id: { $dateTrunc: { date: '$ts', unit: 'hour' } }, n: { $sum: 1 } } },
  { $sort: { _id: 1 } }
]);

db.serverStatus().metrics.ttl;
db.runCommand({ collMod: 'events_ts', expireAfterSeconds: 15552000 });""",
		"qa_q": "Sếp hỏi vì sao đã xoá 40% dữ liệu mà dung lượng đĩa không giảm, và có nên chạy compact ngay không?",
		"qa_a": "WiredTiger giữ phần trống trong file để tái sử dụng cho ghi mới, nên storageSize không giảm dù dữ liệu logic giảm; kiểm tra freeStorageSize qua $collStats. Nếu dữ liệu tiếp tục tăng thì phần trống sẽ được dùng lại và không cần làm gì. Chỉ khi cần trả dung lượng cho hệ điều hành mới cân nhắc compact, thử trên một secondary trước, chạy ngoài giờ cao điểm, và biết rằng nó tốn I/O; hoặc dựng lại member bằng initial sync. Không chạy ngay vì sếp hỏi.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_mg_schema_migration_200m",
		"topic": "Schema Design & Modeling",
		"level": "adv",
		"title": "Migrate schemaVersion cho 200 triệu document không downtime",
		"sections": [
			("1. Triệu chứng", """Cần đổi `users`: tách `first`, `last` thành `fullName`, đổi `phone` thành mảng `phones`. Collection có khoảng 200 triệu document và dịch vụ chạy 24/7. Lần thử đầu, một lệnh updateMany chạy trên primary gây (ví dụ minh hoạ):
- Replication lag của secondary tăng, đọc từ secondary trả dữ liệu cũ.
- Cache dirty tăng, eviction chặn thread ứng dụng, p99 mọi API tăng.
- Cửa sổ oplog co lại rất nhanh vì mỗi document sửa là một entry.
- Cả lô đứt giữa chừng, không rõ đã sửa tới đâu."""),
			("2. Chẩn đoán", """Trước khi chạy, và trong khi chạy, đo:
- Phân bố phiên bản hiện tại: nếu có index { schemaVersion: 1 } thì db.users.aggregate([{ $group: { _id: '$schemaVersion', n: { $sum: 1 } } }]) dùng index; nếu không thì nó quét 200 triệu. Có thể $sample để ước lượng thay vì đếm hết.
- Khi chạy: db.currentOp({ op: 'update', secs_running: { $gt: 5 } }), rs.printSecondaryReplicationInfo() cho lag, rs.printReplicationInfo() cho cửa sổ oplog.
- Cache: db.serverStatus().wiredTiger.cache với tỷ lệ dirty so với tổng; khi dirty vượt ngưỡng eviction, thread ứng dụng bị kéo vào dọn cache (WiredTiger có ngưỡng dirty target và trigger).
- Tốc độ: số document sửa mỗi giây từ opcounters.update."""),
			("3. Nguyên nhân gốc", """Một lệnh nguyên khối biến thao tác dữ liệu thành tải đột biến: ghi liên tục tốc độ tối đa, tạo hàng trăm triệu entry oplog trong thời gian ngắn, dirty cache vượt ngưỡng. MongoDB không có transaction cho 200 triệu document và cũng không nên: một lỗi giữa chừng không có đường lui sạch.
Gốc rễ nằm ở thiết kế quy trình: coi migration là một sự kiện thay vì một quá trình. Ứng dụng đòi hỏi mọi document đã ở schema mới tại một thời điểm, trong khi hệ thống đang sống thì luôn có hai phiên bản cùng tồn tại."""),
			("4. Phương án", """A. Lazy migration (upgrade on read): code đọc nhận mọi phiên bản, nâng cấp trong bộ nhớ, ghi lại phiên bản mới khi document được sửa vì lý do khác. Không tải thêm, nhưng document ít dùng mãi không được nâng.
B. Background backfill theo lô có điều tiết: job lấy lô khoảng _id (ví dụ 1.000 document), sửa bằng bulkWrite ordered:false, nghỉ theo độ trễ replication, lưu checkpoint. Tải đều, tiến độ đo được.
C. Dựng collection mới và dual-write, rồi chuyển đổi. Sạch nhưng tốn gấp đôi dung lượng và phức tạp ở khâu đồng bộ.
D. Khoảng bảo trì (downtime) để chạy một lệnh. Đơn giản, bị loại vì yêu cầu 24/7.
Mọi phương án cần pha expand/contract: giai đoạn đọc cả hai, ghi mới, rồi mới dọn field cũ."""),
			("5. Cách chọn", """Chọn A + B, theo expand/contract.
1) Expand: triển khai code đọc được cả v1 và v2, và ghi mọi document mới là v2 (schemaVersion: 2). Mới ghi v2 mà chưa có ai đọc v2 là lỗi kinh điển; thứ tự triển khai là đọc trước, ghi sau.
2) Backfill: lấy lô bằng find({ _id: { $gt: lastId }, schemaVersion: { $lt: 2 } }).sort({ _id: 1 }).limit(1000). Duyệt theo _id (index có sẵn) thay vì lọc theo schemaVersion trên toàn collection. Với mỗi lô dùng updateMany dạng pipeline (4.2+) hoặc bulkWrite updateOne, filter có schemaVersion: 1 để idempotent và không ghi đè khi ứng dụng vừa sửa document.
3) Điều tiết: writeConcern majority cho mỗi lô tự tạo áp lực ngược; thêm sleep khi lag vượt ngưỡng. Lưu checkpoint { lastId } vào collection `migrations`.
4) Contract: khi count v1 = 0 mới $unset field cũ và bật validator."""),
			("6. Rollout, rollback, đo lại", """1) Canary: chạy backfill cho một nhóm tenant nhỏ, kiểm tra dữ liệu bằng truy vấn đối chiếu và để tuần lễ trôi qua.
2) Chạy job với tốc độ thấp ban đầu, tăng dần khi lag, cache dirty, p99 vẫn trong ngưỡng; tự dừng khi vượt ngưỡng.
3) Rollback: vì pha expand còn giữ field cũ, code cũ vẫn chạy được trên document đã nâng. Đây là lý do chưa $unset sớm. Nếu cần lui hẳn, job đảo chiều dùng cùng cơ chế.
4) Hoàn tất: xác nhận bằng count theo lô khoảng _id (tránh một truy vấn quét toàn bộ) rằng không còn v1. Sau đó mới collMod đặt validator $jsonSchema với validationLevel 'moderate' rồi 'strict'.
5) Đo lại: p99 API, lag, cửa sổ oplog trong suốt quá trình; thời gian ước tính hoàn tất từ tốc độ thực."""),
			("7. Bài học và bẫy phỏng vấn", """Bẫy 1: "updateMany một lần là xong" - thất bại về tải và về khả năng lui.
Bẫy 2: lọc theo schemaVersion không có index, mỗi lô quét lại từ đầu: độ phức tạp bình phương. Duyệt theo _id.
Bẫy 3: triển khai code ghi v2 trước khi mọi instance đọc được v2.
Bẫy 4: bỏ field cũ quá sớm, mất đường lui.
Staff: thiết kế migration như một quá trình có checkpoint, idempotent, có điều tiết theo chỉ số sức khoẻ, và có tiêu chí hoàn tất đo được."""),
		],
		"diagram": """Pha 1 expand : code đọc v1+v2, ghi mới = v2
Pha 2 backfill (job):
 +-----------------------------------------+
 | lô: _id > last, schemaVersion < 2, 1000 |
 |  -> bulkWrite(ordered:false, majority)  |
 |  -> lưu checkpoint(last)                |
 |  -> lag/dirty cao? nghỉ                 |
 +-----------------------------------------+
Pha 3 contract: v1 = 0 -> $unset field cũ -> validator
 rollback: giữ field cũ đến hết pha 2""",
		"code": """const BATCH = 1000;
let last = db.migrations.findOne({ _id: 'users_v2' })?.lastId ?? MinKey();
while (true) {
  const ids = db.users
    .find({ _id: { $gt: last }, schemaVersion: { $lt: 2 } }, { _id: 1 })
    .sort({ _id: 1 }).limit(BATCH).toArray().map(d => d._id);
  if (ids.length === 0) break;
  db.users.updateMany(
    { _id: { $in: ids }, schemaVersion: 1 },
    [
      { $set: { fullName: { $concat: ['$first', ' ', '$last'] },
                phones: { $cond: [{ $ifNull: ['$phone', false] }, ['$phone'], []] },
                schemaVersion: 2 } }
    ],
    { writeConcern: { w: 'majority' } }
  );
  last = ids[ids.length - 1];
  db.migrations.updateOne({ _id: 'users_v2' }, { $set: { lastId: last } }, { upsert: true });
  sleep(50);
}""",
		"qa_q": "Giữa lúc backfill, ứng dụng v1 cũ (chưa nâng cấp) ghi một document và lại đưa nó về dạng v1. Bạn bảo vệ tính đúng đắn thế nào?",
		"qa_a": "Nguyên tắc: không bao giờ để hai phiên bản code ghi khác dạng trong cùng thời điểm mà không có kiểm soát. Thứ tự triển khai là nâng cấp mọi instance sang bản đọc v1+v2 và ghi v2 trước khi chạy backfill; trong lúc đó chạy kiểm tra định kỳ đếm document v1 mới xuất hiện sau mốc triển khai. Filter của backfill có schemaVersion: 1 nên không ghi đè document đã v2, và sau khi chạy hết, job quét lại từ đầu (đặt lại checkpoint) cho đến khi không còn document v1, nên document bị lùi sẽ được nâng lại. Nếu còn instance cũ, hoãn contract cho đến khi chúng biến mất.",
	},
]
