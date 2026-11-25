# nhat_ky — ghi hành trình và sự kiện, đồng bộ lên app/website

Ghi lại mọi thứ xảy ra trên xe (hành trình GPS, cảnh báo, hành vi nguy hiểm, trạng thái mũ, biển báo kèm vị trí) vào thẻ nhớ. Khi có mạng thì đồng bộ lên app/website, phục vụ:
- **"Học từ đường":** lưu biển báo theo vị trí, tạo câu hỏi ôn tập;
- **phụ huynh theo dõi hành trình**, theo cơ chế đồng thuận.

Người phụ trách: (điền)

> **Chưa có code, chưa chốt.** Server, định dạng gửi lên, cách đồng thuận với phụ huynh: chủ module và nhóm chốt.

## Đầu vào

Nghe mọi luồng có ích. Bao nhiêu module cùng nghe một luồng cũng được, xem `quytac.md` mục 3.

| Luồng | Dùng gì |
|---|---|
| `gps` | Hành trình: vị trí, tốc độ |
| `imu` | Phanh gấp, bứt tốc, đánh võng, ngã |
| `vision` | Mức cảnh báo điểm mù |
| `helmet` | Đội mũ, cài quai |
| `nguon` | **Bắt buộc:** `sap_tat: true` thì ghi xong dữ liệu ngay, trước khi Pi tắt |
| `vision_bien_bao` (chưa có) | Biển báo nhận diện được, gắn với vị trí GPS |

## Đầu ra

Hiện chưa gửi luồng nào. Nếu cần báo trạng thái đồng bộ (đã gửi lên server chưa, còn bao nhiêu chưa gửi) thì thêm luồng `nhat_ky` theo `quytac.md` mục 4a.

## Gợi ý lưu trữ (chủ module quyết)

- Ghi vào `MAIN/data/` (đã có trong `.gitignore`). Mỗi ngày một file, mỗi dòng một gói JSON nhận được. Như vậy lỡ mất điện cũng chỉ hỏng dòng cuối.
- Không ghi mọi gói 20 lần/giây vào thẻ nhớ: ghi theo nhịp thưa hơn, và ghi ngay khi có sự kiện.
- Dữ liệu vị trí là dữ liệu cá nhân: chỉ gửi lên khi người dùng đã đồng ý.
