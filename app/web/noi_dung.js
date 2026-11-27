// Noi dung chu cua app: ten xe, vung, bai hoc, cau hoi. Sua cau chu o day, khong can dong vao code.
// Vung (vision/README.md): P0, P = xe may o ben phai xe lon; T = ben trai; S = sau duoi; hong = xe lon sat ngay ben hong.
const ND = {
  tenXe(lop) { return { truck: "xe tải", bus: "xe buýt", car: "ô tô" }[lop] || "xe lớn"; },
  hoaDau(s) { return s ? s[0].toUpperCase() + s.slice(1) : s; },
  tenBen(ben) { return { trai: "trái", phai: "phải", giua: "phía trước", hai_ben: "hai bên" }[ben] || "?"; },

  // Tieu de ngan cho mot lan ke xe lon
  tieuDe(e) {
    const xe = this.tenXe(e.lop);
    switch (e.vung) {
      case "P0": return `Sát cửa ca-bin bên phải ${xe}`;
      case "P": return `Đi bên phải ${xe}`;
      case "T": return `Đi bên trái ${xe}`;
      case "S": return `Sát đuôi ${xe}`;
      case "hong": return `${this.hoaDau(xe)} sát bên ${this.tenBen(e.ben)} bạn`;
      default: return `${this.hoaDau(xe)} ở bên ${this.tenBen(e.ben)} bạn`;
    }
  },

  // Chuyen gi da xay ra (1-2 cau)
  moTa(e) {
    const xe = this.tenXe(e.lop);
    const giay = e.nan_lai_s ? ` trong khoảng ${e.nan_lai_s.toFixed(1)} giây` : "";
    const m = {
      P0: `Bạn ở sát cửa ca-bin bên phải ${xe}${giay}. Chỗ này chỉ gương nhìn xuống mới thấy, và là chỗ bánh sau quét vào khi xe rẽ phải.`,
      P: `Bạn chạy dọc bên phải thân ${xe}${giay}. Đây là vùng mù lớn nhất: tài xế ngồi bên trái, gương phải chỉ thấy một dải hẹp.`,
      T: `Bạn chạy dọc bên trái thân ${xe}${giay}. Phần sát thân xe phía sau ca-bin vẫn là vùng tài xế khó thấy.`,
      S: `Bạn ở ngay sau đuôi ${xe}${giay}. Tài xế không thấy phía sát sau đuôi; xe lớn phanh gấp hay lùi thì bạn không kịp xử lý.`,
      hong: `${this.hoaDau(xe)} ở ngay bên ${this.tenBen(e.ben)} bạn${giay}, sát tới mức camera không còn thấy trọn xe.`,
    }[e.vung];
    const giu = e.giu ? " Có lúc xe khuất khỏi camera, hệ thống vẫn giữ cảnh báo." : "";
    return (m || `Có ${xe} ở bên ${this.tenBen(e.ben)} bạn${giay}.`) + giu;
  },

  // Bai hoc: nen lam gi
  baiHoc(e) {
    return {
      P0: "Không bao giờ dừng hay chạy ngang cửa ca-bin bên phải xe lớn, nhất là ở ngã tư, khi xe lớn có thể rẽ phải.",
      P: "Không chạy song song bên phải xe lớn. Giảm tốc để xe lớn đi trước, rồi đi phía sau, cách đủ xa để nhìn thấy gương chiếu hậu của tài xế.",
      T: "Đã vượt thì vượt dứt khoát bên trái khi an toàn, không chạy kè lâu bên hông xe lớn.",
      S: "Giữ khoảng cách đủ xa để nhìn thấy gương chiếu hậu của tài xế. Khi dừng đèn đỏ, không đứng sát đuôi hay sát hông xe lớn.",
      hong: "Bên hông xe lớn là vị trí nguy hiểm nhất. Giảm tốc để tách khỏi thân xe, không tăng tốc chen lên.",
    }[e.vung] || "Nhớ quy tắc: nếu bạn không nhìn thấy gương chiếu hậu của tài xế, tài xế cũng không nhìn thấy bạn.";
  },

  suKienImu: { nga: "Ngã xe", phanh_gap: "Phanh gấp", but_toc: "Bứt tốc", danh_vong: "Đánh võng" },

  // Cau hoi chung (khi chua co du lieu chuyen di, hoac xen giua)
  cauHoiChung: [
    { q: "Khi dừng đèn đỏ sau một xe tải, bạn nên dừng ở đâu?",
      opts: ["Sát đuôi xe tải cho gọn", "Ngay cạnh cửa ca-bin bên phải", "Cách đuôi đủ xa để nhìn thấy gương chiếu hậu của tài xế", "Len lên trước đầu xe tải"],
      dung: 2, giai: "Đứng sát đuôi hay sát hông thì tài xế không thấy bạn. CSGT TP.HCM khuyến cáo không đứng quá sát đuôi và hông xe tải khi chờ đèn đỏ." },
    { q: "Vùng mù lớn nhất của xe tải nằm ở đâu?",
      opts: ["Bên trái thân xe", "Bên phải thân xe", "Trên nóc xe", "Trước đầu xe 20 m"],
      dung: 1, giai: "Ở Việt Nam tài xế ngồi bên trái, nên bên phải thân xe là phần tài xế khó thấy nhất." },
    { q: "Câu nào đúng?",
      opts: ["Tài xế xe lớn luôn thấy xe máy qua gương", "Nếu bạn không thấy gương của tài xế thì tài xế cũng không thấy bạn", "Bấm còi là đủ để tài xế thấy bạn"],
      dung: 1, giai: "Đây là quy tắc dễ nhớ nhất: tìm gương chiếu hậu của tài xế. Không thấy gương nghĩa là bạn đang ở vùng mù." },
    { q: "Xe buýt bật xi-nhan rẽ phải ở ngã tư, bạn đang ở bên phải xe buýt. Nên làm gì?",
      opts: ["Tăng tốc vượt lên trước", "Dừng lại, lùi về sau để xe buýt rẽ xong", "Đi song song với xe buýt"],
      dung: 1, giai: "Khi rẽ, bánh sau xe dài đi vào phía trong cua, quét đúng chỗ bạn đang đứng." },
    { q: "Vượt xe tải đúng cách là:",
      opts: ["Vượt bên phải khi có khoảng trống", "Vượt bên trái, dứt khoát, không chạy kè lâu bên hông", "Chạy song song chờ tài xế nhường"],
      dung: 1, giai: "Chạy kè bên hông là lúc nguy hiểm nhất. Vượt bên trái, nhanh gọn, khi đủ an toàn." },
  ],
};
