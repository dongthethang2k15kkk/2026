// Noi dung chu cua app: ten xe, vung, bai hoc, cau hoi. Sua cau chu o day, khong can dong vao code.
// Vung (vision/README.md): P0, P = xe may o ben phai xe lon; T = ben trai; S = sau duoi; hong = xe lon sat ngay ben hong.
const ND = {
  tenXe(lop) { return { truck: "xe tải", bus: "xe buýt", car: "ô tô" }[lop] || "xe lớn"; },
  hoaDau(s) { return s ? s[0].toUpperCase() + s.slice(1) : s; },
  tenBen(ben) { return { trai: "trái", phai: "phải", giua: "phía trước", hai_ben: "hai bên" }[ben] || "?"; },

  // Tieu de ngan cho mot lan sat xe lon
  tieuDe(e) {
    const xe = this.tenXe(e.lop);
    switch (e.vung) {
      case "P0": return `Sát cửa ca-bin ${xe}`;
      case "P": return `Bên phải ${xe}`;
      case "T": return `Bên trái ${xe}`;
      case "S": return `Sát đuôi ${xe}`;
      case "hong": return `${this.hoaDau(xe)} sát bên ${this.tenBen(e.ben)}`;
      default: return `${this.hoaDau(xe)} bên ${this.tenBen(e.ben)}`;
    }
  },

  // Chuyen gi da xay ra
  moTa(e) {
    const xe = this.tenXe(e.lop);
    const giay = e.nan_lai_s ? ` ${e.nan_lai_s.toFixed(1)} giây` : "";
    const m = {
      P0: `Bạn ở ngay cửa ca-bin bên phải ${xe}${giay}. Xe rẽ phải là bánh sau quét qua đúng chỗ này.`,
      P: `Bạn chạy bên phải ${xe}${giay}. Tài xế ngồi bên trái, gần như không thấy bạn.`,
      T: `Bạn chạy bên trái ${xe}${giay}, ngang thân xe sau ca-bin.`,
      S: `Bạn bám sát đuôi ${xe}${giay}. Xe phanh gấp hay lùi là không kịp tránh.`,
      hong: `${this.hoaDau(xe)} ở sát bên ${this.tenBen(e.ben)} bạn${giay}.`,
    }[e.vung];
    return (m || `Có ${xe} bên ${this.tenBen(e.ben)} bạn${giay}.`) + (e.giu ? " Xe có lúc khuất khỏi camera." : "");
  },

  // Nen lam gi
  baiHoc(e) {
    return {
      P0: "Đừng bao giờ dừng ngang cửa ca-bin bên phải, nhất là ở ngã tư.",
      P: "Đừng chạy song song bên phải xe lớn. Chậm lại cho xe đi trước.",
      T: "Muốn vượt thì vượt nhanh bên trái, đừng chạy kè.",
      S: "Lùi lại tới khi thấy gương chiếu hậu của tài xế.",
      hong: "Chậm lại để tách khỏi thân xe, đừng chen lên.",
    }[e.vung] || "Không thấy gương của tài xế thì tài xế cũng không thấy bạn.";
  },

  suKienImu: { nga: "Ngã xe", phanh_gap: "Phanh gấp", but_toc: "Bứt tốc", danh_vong: "Đánh võng" },

  cauHoiChung: [
    { q: "Dừng đèn đỏ sau xe tải, nên đứng ở đâu?",
      opts: ["Sát đuôi xe cho gọn", "Cạnh cửa ca-bin bên phải", "Đủ xa để thấy gương của tài xế", "Len lên trước đầu xe"],
      dung: 2, giai: "Đứng sát đuôi hay sát hông thì tài xế không thấy bạn. CSGT TP.HCM cũng khuyên vậy (09/2025)." },
    { q: "Xe tải khó thấy bạn nhất khi bạn ở đâu?",
      opts: ["Bên trái thân xe", "Bên phải thân xe", "Cách đầu xe 20 m"],
      dung: 1, giai: "Tài xế ngồi bên trái, nên phía bên phải là chỗ khuất nhất." },
    { q: "Câu nào đúng?",
      opts: ["Tài xế xe lớn luôn thấy xe máy qua gương", "Không thấy gương của tài xế thì tài xế cũng không thấy bạn", "Bấm còi là tài xế thấy bạn"],
      dung: 1, giai: "Cứ tìm gương chiếu hậu của tài xế. Không thấy gương là bạn đang ở chỗ khuất." },
    { q: "Xe buýt bật xi-nhan rẽ phải, bạn đang ở bên phải nó. Làm gì?",
      opts: ["Tăng tốc vượt lên", "Dừng lại, lùi về sau", "Đi song song với xe buýt"],
      dung: 1, giai: "Xe dài rẽ thì bánh sau cắt vào phía trong cua, đúng chỗ bạn đứng." },
    { q: "Vượt xe tải thế nào cho đúng?",
      opts: ["Vượt bên phải khi có chỗ trống", "Vượt bên trái, nhanh, không chạy kè", "Chạy song song chờ xe nhường"],
      dung: 1, giai: "Chạy kè bên hông xe lớn là lúc nguy hiểm nhất." },
  ],
};
