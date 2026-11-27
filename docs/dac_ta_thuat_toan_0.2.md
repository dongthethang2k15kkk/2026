# Đặc tả thuật toán cảnh báo điểm mù, bản 0.2

Người soạn: Đồng Thế Thăng (cùng Claude) · 14/11/2026 · Bản để nhóm duyệt trước khi viết code

Tài liệu này ghép ba nguồn thành một bản đủ để lập trình:

- Bản 0.1: `Thuat_toan_canh_bao_diem_mu.docx` (03/11/2026). Mục nào không nhắc lại ở đây thì giữ nguyên như bản 0.1.
- Bốn thay đổi của bản 0.2 (học kích thước xe, độ phình của khung, dòng quang học, chấm theo thời gian nán lại).
- Các quyết định đã chốt trong lúc làm, ghi ở mục 9.

Chỗ nào ghi **[giả định]** là con số tạm, phải đo lại khi có camera và xe thật.

## 1. Luồng xử lý

| Bước | Chạy trên | Trạng thái |
|---|---|---|
| 1. Đọc camera, chỉnh méo fisheye sang ảnh trụ 640 điểm ngang (0.1 mục 3.1) | CPU | Chưa làm. Cần hiệu chuẩn bàn cờ với camera thật (giai đoạn 2) |
| 2. Nhận diện YOLO26s, giữ car, bus, truck | NPU | Xong, 19–26 khung/giây trên video 1080p |
| 3. Theo dõi, gán ID cho từng xe (mục 2) | CPU | Xong tạm (18/11/2026), thử lại trên video camera gắn xe ở bước 3d |
| 4. Đo vị trí theo mét, học kích thước xe (mục 3) | CPU | Chờ bước 1 và thông số camera |
| 5. Lọc Kalman vị trí, vận tốc tương đối (0.1 mục 3.5) | CPU | Chờ bước 4 |
| 6. Thời gian tới va chạm bằng độ phình của khung (mục 4) | CPU | Làm được ngay sau bước 3 |
| 7. Vùng mù, chấm mức 0–3, chốt trạng thái (mục 5, 6) | CPU | Làm tạm (28/11/2026) trên vị trí thử luồng, thêm kênh "hông" (xe lớn cao chạm mép ảnh). Xem `vision/README.md` |
| 8. Xuất LED, còi, OLED, ghi nhật ký (0.1 mục 3.9) | CPU, GPIO | Giai đoạn 4 |

Khi chưa có bước 1, chương trình đưa thẳng ảnh vào model. Các công thức mét ở mục 3 khi đó chỉ đúng gần đúng (coi ảnh như ảnh phẳng), chỉ dùng để thử luồng, không dùng để chỉnh ngưỡng.

## 2. Theo dõi xe (ByteTrack)

Mỗi xe một ID cố định. Mọi bước sau đều cần ID: học kích thước theo xe, chuỗi chiều cao khung để tính độ phình, đếm thời gian nán lại.

- Model trả cả khung điểm thấp (từ 0,1). Khung từ 0,4 trở lên là khung chắc, dưới 0,4 là khung yếu.
- Mỗi xe có một bộ lọc Kalman trên khung ảnh (tâm, tỉ lệ rộng/cao, chiều cao và vận tốc của chúng). Bước thời gian lấy theo thời điểm thật của khung hình, vì khi bỏ khung thì hai khung liên tiếp có thể cách nhau 66 ms thay vì 33 ms.
- Ghép ba lượt theo độ trùng khung (IoU):
  1. Khung chắc với các xe đang theo dõi và xe vừa mất dấu, IoU ≥ 0,2.
  2. Khung yếu với các xe đang theo dõi còn lại, IoU ≥ 0,5. Lượt này giữ được xe bị che một phần, lúc điểm tụt.
  3. Khung chắc còn lại với xe mới thấy ở khung trước, IoU ≥ 0,3.
- Xe mới cần điểm ≥ 0,5 và phải khớp ở hai khung liên tiếp mới được cấp ID. Việc này loại khung nhầm thoáng qua.
- Mất dấu quá 1 giây thì xoá (0.1 mục 3.3).
- **Xe mất dấu khi khung chạm mép ảnh** (camera quét nhanh khi xe máy ôm cua, đưa xe ra ngoài ảnh rồi đưa lại): bỏ ngoại suy vận tốc, giữ khung tại chỗ cũ cho tới khi xe hiện lại hoặc hết 1 giây. Nếu cứ ngoại suy theo vận tốc cũ thì khung dự đoán bay xa hướng quét và xe hiện lại bị cấp ID mới. Trên video Sài Gòn, chiếc SUV bên trái giữ nguyên một ID trong 8,6 giây dù bị văng khỏi mép hai lần. Chưa đo được rủi ro ghép nhầm xe mới vào mép với xe cũ.
- **Nhãn của xe được bỏ phiếu theo thời gian.** Mỗi khung khớp cộng điểm cho lớp của khung đó, điểm cũ giảm dần. Nhãn xe là lớp có tổng cao nhất, so `car` với nhóm xe lớn (`bus` + `truck`). Việc này sửa lỗi nhãn nhảy car/truck giữa các khung, đã thấy trên video thử (259 khung car, 63 khung truck cho cùng một xe).

## 3. Đo vị trí và học kích thước xe

Giữ nguyên công thức của bản 0.1 mục 3.4 (gốc ở chân camera, Z hướng trước, X sang phải, ảnh trụ tiêu cự f = 244,5 điểm ảnh, camera cao h = 0,85 m **[giả định]**). Ký hiệu: v_dưới, v_trên là hàng ảnh của cạnh dưới, cạnh trên khung; c_v là hàng của đường chân trời.

**3.1. Ba cách đo khoảng cách ρ, chọn theo tình huống**

| Kênh | Công thức | Dùng khi |
|---|---|---|
| Cạnh dưới (0.1) | ρ = h / tan(β_dưới + Δθ), tan β_dưới = (v_dưới − c_v) / f | Cạnh dưới không chạm mép ảnh, không bị che, ρ ≤ 15 m |
| Cạnh trên (thay đổi 1) | ρ = (H − h) / tan β_trên, tan β_trên = (c_v − v_trên) / f | Đã học được chiều cao H của xe này, cạnh trên không chạm mép ảnh. Đây là kênh chính khi xe ở gần |
| Chiều cao khung (0.1 mục 3.4c) | ρ = f · H / (v_dưới − v_trên) | Khi hai kênh trên không dùng được, H lấy theo xe này hoặc theo giá trị phổ biến |

Ví dụ kênh cạnh trên: H = 3,19 m, cạnh trên cao hơn chân trời 150 điểm ảnh, ρ = (3,19 − 0,85) / (150 / 244,5) = 3,8 m.

Cả ba kênh cùng đưa vào bộ lọc Kalman vị trí với độ nhiễu riêng, như bản 0.1 mục 3.5.

**3.2. Học chiều cao H của từng xe (thay đổi 1)**

- Chỉ học khi đo bằng cạnh dưới đáng tin: 5 m ≤ ρ ≤ 15 m, khung không chạm mép ảnh, xe máy nghiêng dưới 10°.
- Mỗi lần đo cho một giá trị H = ρ · (v_dưới − v_trên) / f. Lấy **trung vị** của ít nhất 5 lần đo, lưu theo ID.
- Chưa đủ 5 lần thì dùng H phổ biến: xe tải, xe buýt 3,2 m; ô tô con 1,5 m.

**3.3. Xe nào là xe lớn**

Gộp quyết định ngày 13/11 với bản 0.1 mục 3.2. Xét theo chiều cao đã học, không chỉ theo nhãn:

- H ≥ 2,3 m: **xe lớn**, dù nhãn là car (xe tải nhỏ, xe 16 chỗ bị gán nhầm).
- H < 2,3 m: **ô tô con**, dù nhãn là truck (xe bán tải).
- Chưa học được H: theo nhãn đã bỏ phiếu ở mục 2.

Ô tô con chỉ được xét vùng mù góc sau của chính nó (0.1 bảng mục 3.6) và không bao giờ lên quá mức 1. Đi phố đông, ô tô con ở khắp nơi; báo còi cho chúng thì người lái sẽ bỏ qua cảnh báo.

## 4. Thời gian tới va chạm bằng độ phình của khung (thay đổi 2)

τ = h_khung / (dh_khung / dt)

Ví dụ: khung cao 78 điểm ảnh, mỗi giây cao thêm 22, τ ≈ 3,6 giây là tới ngang đuôi xe. Phép chia không phụ thuộc độ cao camera, góc chúi hay dốc đường.

- h_khung lấy từ bộ lọc Kalman của bước theo dõi, không lấy khung thô, vì khung thô nhảy vài điểm ảnh mỗi khung hình. Tốc độ phình dh/dt ước lượng bằng hồi quy tuyến tính trên log(h_khung) trong cửa sổ 0,5 giây gần nhất.
- Chỉ hợp lệ khi thấy trọn chiều cao xe: cạnh trên và cạnh dưới đều không chạm mép ảnh, và khung đang phình (dh/dt > 0). Khi xe đã ở bên hông, khung chạm mép ảnh, chuyển sang chấm theo thời gian nán lại (mục 6).
- τ là thời gian tới **đuôi** xe lớn. Mép sau của vùng P nằm trước đuôi 3 m, nên thời gian vào vùng là t_vào ≈ τ − 3 / V_z, với V_z là vận tốc tiến lại lấy từ bộ lọc Kalman. Chưa có V_z thì dùng ngưỡng τ < 3 s **[giả định]**.

## 5. Vùng mù

**5.1. Cơ sở.** Giữ bảng vùng mù của bản 0.1 mục 3.6 (vùng P bên phải, T bên trái, S sau đuôi, góc sau của ô tô con) làm vùng cảnh báo chính, vì bảng này dựa trên khuyến cáo thực tế (CSGT TP.HCM, hướng dẫn "No-Zone").

**5.2. Đối chiếu QCVN 33:2024/BGTVT.** Quy chuẩn hiện hành là QCVN 33:2024/BGTVT (Thông tư 48/2024/TT-BGTVT, hiệu lực 01/01/2025), soạn dựa trên UNECE R46. Quy chuẩn quy định phạm vi người lái **phải nhìn thấy** qua gương:

| Gương | Phạm vi phải nhìn thấy (tính từ mắt người lái) |
|---|---|
| Loại II (chính, hai bên) | Dải rộng 5 m từ 30 m phía sau trở ra, thêm dải 1 m từ 4 m phía sau |
| Loại IV (góc rộng) | Dải rộng 15 m từ 10 m đến 25 m phía sau, thêm dải 4,5 m từ 1,5 m phía sau |
| Loại V (quan sát gần, bên phải) | Rộng 2 m sát hông, từ 1,75 m sau mắt tới 1 m trước mắt |
| Loại VI (phía trước) | 2 m trước đầu xe |

**Chưa đối chiếu nguyên văn.** Các con số trên lấy từ bản tóm tắt trên luatvietnam.vn, khớp với UNECE R46. Toàn văn phụ lục A nằm trên trang thu phí; nhóm cần lấy bản chính thức để kiểm tra lại.

Xe lắp đủ gương và chỉnh đúng thì phần ngoài các phạm vi trên rất nhỏ. Tai nạn vẫn xảy ra vì tài xế không nhìn cùng lúc sáu gương, gương bị chỉnh lệch, và nhiều xe cũ không có gương loại V, VI. Vì vậy quy chuẩn được dùng để xác định **vùng nguy hiểm nhất**, không dùng để thu nhỏ vùng cảnh báo.

**5.3. Vùng P0, cạnh cửa ca-bin bên phải.** Thêm một vùng con của vùng P: L − 3 m ≤ s ≤ L, khe hở 0 ≤ g ≤ 2 m. Đây là chỗ chỉ gương loại V nhìn được, và là chỗ bánh sau quét vào khi xe lớn rẽ phải. Xe máy ở P0 được cộng thêm một mức (mục 6).

**5.4. Số đo thật.** Mọi con số vùng mù chốt lại bằng phép đo lưới phấn trên xe tải và xe buýt thật (0.1 mục 3.6), rồi cập nhật bảng ở mục 8.

## 6. Mức cảnh báo (thay đổi 4)

Bản 0.1 lên mức 2 (có còi) ngay khi ở trong vùng mù 0,3 giây. Bản 0.2 đổi sang chấm theo **thời gian nán lại**: vượt qua dứt khoát chỉ nháy đèn, chạy kè mới kêu còi.

| Mức | Điều kiện | Xuất (0.1 mục 3.9) |
|---|---|---|
| 0 | Không có điều kiện nào dưới đây | Tắt |
| 1 | Sắp vào vùng mù của xe lớn: t_vào < 2 s. **Hoặc** đang trong vùng mù nhưng chưa quá 2 s. **Hoặc** trong vùng mù góc sau của ô tô con | LED nháy chậm, không còi |
| 2 | Ở trong vùng mù của **xe lớn** liên tục quá 2 s **[giả định]** | LED nháy nhanh, còi bíp |
| 3 | Đang ở mức 2 và có thêm ít nhất một dấu hiệu: xe máy ở vùng P0; xe lớn lấn về phía xe máy (V_x > 0,5 m/s); xi-nhan phía xe máy đang nháy; cách tâm ngã tư dưới 30 m (GPS và bản đồ offline); ở vùng S, thời gian tới va chạm đuôi xe dưới 1,5 s | LED sáng liên tục, còi kêu liên tục |

Giữ nguyên của bản 0.1: quy tắc dừng đèn đỏ (lên mức 2 khi đứng sát đuôi hoặc hông xe lớn đang đứng yên); chống nhấp nháy (lên mức phải đúng liên tục 0,3 s, xuống mức phải đúng liên tục 1 s); mỗi bên trái, phải lấy mức cao nhất trong các xe ở bên đó.

**Chốt trạng thái.** Camera nhìn trước không thấy xe nằm ngay ngang hông, nên lúc nguy hiểm nhất xe thường biến khỏi ảnh. Khi một xe lớn đang ở mức 2 trở lên mà mất dấu (khung chạm mép ngoài rồi biến mất), cảnh báo được giữ nguyên và vị trí xe được ngoại suy bằng vận tốc cuối cùng của bộ lọc Kalman. Cảnh báo chỉ nhả khi có một trong các điều sau:

- xe đó xuất hiện lại phía trước và đang xa dần (xe lớn đã vượt lên);
- vị trí ngoại suy cho thấy xe máy đã vượt qua đầu xe lớn thêm 2 m, hoặc đã tụt lại sau đuôi quá 3 m;
- tốc độ GPS của xe máy tăng hơn tốc độ cuối của xe lớn ít nhất 5 km/h trong 3 s liên tục (đang vượt lên);
- quá 8 s **[giả định]** kể từ lúc mất dấu.

## 7. Dòng quang học, phát hiện "bức tường" (thay đổi 3)

Làm sau cùng, nếu còn thời gian; không kịp thì ghi vào hướng phát triển. Ý tưởng: ở rìa ảnh, mặt đường và nhà cửa trôi nhanh khi xe máy chạy, còn xe lớn chạy song song thì gần như đứng yên. Mảng lớn, cao, gần đứng yên ở rìa ảnh trong lúc tốc độ GPS trên 10 km/h được coi là xe lớn bên hông, kể cả khi YOLO không nhận ra. Kênh này chỉ dùng để giữ hoặc nâng cảnh báo đã có, không tự bật mức 2.

## 8. Bảng tham số

Tất cả để trong một file cấu hình, không viết cứng vào code.

| Tham số | Giá trị | Nguồn | Trạng thái |
|---|---|---|---|
| Tiêu cự ảnh trụ f | 244,5 điểm ảnh | 640 điểm phủ 150° | Đổi theo camera thật |
| Độ cao camera h | 0,85 m | 0.1 | Đo khi lắp |
| Ngưỡng khung chắc / khung yếu / xe mới | 0,4 / 0,1 / 0,5 | ByteTrack, chỉnh theo YOLO26s | Chỉnh trên video thật |
| Giữ ID khi mất dấu | 1 s | 0.1 mục 3.3 | |
| Ngưỡng xe lớn theo chiều cao | 2,3 m | 0.1 mục 3.2 | |
| H mặc định xe lớn / ô tô con | 3,2 m / 1,5 m | 0.1 mục 3.4c | |
| Chiều dài mặc định xe tải / buýt / ô tô | 10 / 12 / 4,5 m | 0.1 mục 3.6 | Container 16–18 m chưa xử lý |
| Vùng P, T, S, góc sau ô tô | Theo bảng 0.1 mục 3.6 | Tài liệu nước ngoài | Đo lưới phấn |
| Vùng P0 | s từ L − 3 m tới L, g ≤ 2 m | QCVN 33 loại V | Đo lưới phấn |
| Thời gian nán lại lên mức 2 | 2 s | Thay đổi 4 | Chỉnh khi thử |
| Thời gian giữ cảnh báo tối đa sau khi mất dấu | 8 s | | Chỉnh khi thử |
| Bán kính ngã tư | 30 m | Thay đổi 4 | |

## 9. Quyết định đã chốt

- 13/11/2026: model nhận cả car, bus, truck; cảnh báo theo kích thước và khoảng cách, không chỉ theo nhãn. Điểm số gộp bus với truck thành "xe lớn", car tính riêng. (Ghi trong file kế hoạch.)
- 19/11/2026: chốt tạm bước 3e ở mức thử luồng. Bản đồ nhìn từ trên xuống dựng từ cạnh dưới khung xe (0.1 mục 3.4a) với độ cao camera 0,85 m, góc nhìn và đường chân trời giả định, kích thước xe theo nhãn. Trên video Sài Gòn với tham số trình diễn (`config/params_demo_saigon.ini`, trước đây ở `app/`) 82% lượt xe có vị trí; với tham số mặc định chỉ 9% vì đường chân trời thật nằm cao. Số mét chưa đúng, phải hiệu chuẩn camera thật. Xe chạy ngang hông (khung chạm mép ảnh) không có trên bản đồ. Người dùng xem bằng mắt thấy ổn; chưa đo.
- 18/11/2026: chốt tạm bước 3a (theo dõi xe). Thử trên 3000 khung đầu video Sài Gòn: 111 ID, thời gian sống trung vị 1,1 s, còn 4 ca xe gần có vẻ đổi ID (chưa xem từng ca). Số liệu chỉ là ước lượng thô, từ một video quay cầm tay. Thử lại trên video camera gắn xe ở bước 3d rồi mới chỉnh ngưỡng.
- 14/11/2026: giữ bảng vùng mù của bản 0.1 làm vùng cảnh báo chính; dùng QCVN 33:2024 để xác định vùng nguy hiểm nhất (P0); chốt số đo bằng lưới phấn trên xe thật.

## 10. Thứ tự làm và cách thử

| Bước | Nội dung | Thử trên |
|---|---|---|
| 3a | Theo dõi xe, nhãn bỏ phiếu | Video Sài Gòn: ID có giữ được khi xe bị che không, có bị đổi ID không |
| 3b | Độ phình và τ (thay đổi 2) | Video Sài Gòn: τ có giảm đều khi tiến lại gần xe phía trước không |
| 3c | Đo vị trí, học H (thay đổi 1) | Cần camera thật đã hiệu chuẩn; tạm thử với thông số giả định |
| 3d | Vùng mù, mức 0–3, chốt trạng thái (thay đổi 4) | Video quay trên xe thật, đối chiếu với nhãn người xem |
| 3e | Vẽ vùng mù, mức, bản đồ nhìn từ trên xuống lên luồng hình xem trực tiếp | Song song với 3b–3d. Xong tạm (19/11/2026): có bản đồ và vùng P, T, S, góc sau ô tô con (`-map`), thử luồng. Chưa có mức 0–3 (thuộc 3d), chưa vẽ vùng lên ảnh camera, số mét chưa hiệu chuẩn |
| sau | Dòng quang học (thay đổi 3) | Nếu còn thời gian |
