// "Hoc tu duong": cau hoi tu anh that cua chinh chuyen di (lan ke xe lon co anh), xen cau hoi chung.
// Diem, chuoi dung luu trong localStorage cua dien thoai.
const Hoc = (() => {
  let bo = [], i = 0, daTraLoi = false;
  const luu = JSON.parse(localStorage.getItem("hoc") || '{"diem":0,"chuoi":0}');

  // Dap an cho cau "ban dang o dau so voi xe": theo vung (xe may o vung nao cua xe lon)
  const VI_TRI = ["Bên phải thân xe", "Bên trái thân xe", "Ngay sau đuôi xe", "Phía trước đầu xe"];
  function viTriDung(e) {
    if (e.vung === "P" || e.vung === "P0") return 0;
    if (e.vung === "T") return 1;
    if (e.vung === "S") return 2;
    if (e.vung === "hong") return e.ben === "trai" ? 0 : 1;  // xe lon ben trai ban = ban o ben phai xe lon
    return -1;
  }

  function tuSuKien(e, chuyen) {
    const xe = ND.tenXe(e.lop), out = [];
    const nguon = `Ảnh thật từ chuyến ${chuyen}, lúc ${new Date(e.bat_dau * 1000).toLocaleTimeString("vi-VN")}`;
    const vt = viTriDung(e);
    if (vt >= 0) out.push({ anh: e.anh, nguon, q: `Trong ảnh này, bạn đang ở đâu so với ${xe}?`, opts: VI_TRI, dung: vt,
      giai: ND.moTa(e) });
    out.push({ anh: e.anh, nguon, q: `Lúc đó tài xế ${xe} có nhìn thấy bạn không?`,
      opts: ["Thấy rõ qua gương", "Rất có thể KHÔNG thấy", "Chỉ thấy nếu bạn bấm còi"], dung: 1,
      giai: "Bạn đang ở vùng mù: " + ND.moTa(e) });
    const dung = ND.baiHoc(e);
    const sai = ["Tăng tốc chen lên trước đầu xe lớn", "Giữ nguyên tốc độ, chạy kè cho tới khi xe lớn đi qua"];
    const opts = [dung, ...sai].map((t, k) => ({ t, k })).sort(() => Math.random() - 0.5);
    out.push({ anh: e.anh, nguon, q: "Lần sau gặp tình huống này, bạn nên làm gì?", opts: opts.map(o => o.t),
      dung: opts.findIndex(o => o.k === 0), giai: dung });
    return out;
  }

  async function nap() {
    let tuChuyen = [];
    try {
      const ds = await (await fetch("/api/chuyen")).json();
      for (const c of ds.slice(0, 10)) {
        if (!c.so_lan_ke) continue;
        const ct = await (await fetch(`/api/chuyen/${c.id}`)).json();
        for (const e of ct.su_kien)
          if (e.loai === "ke_xe_lon" && e.anh) tuChuyen.push(...tuSuKien(e, ct.tom_tat.id.slice(6, 8) + "/" + ct.tom_tat.id.slice(4, 6)));
      }
    } catch (err) { /* mat ket noi: chi dung cau hoi chung */ }
    document.getElementById("hoc-nguon").textContent = tuChuyen.length;
    // Moi 3 cau tu chuyen di xen 1 cau chung
    const chung = ND.cauHoiChung.slice().sort(() => Math.random() - 0.5);
    bo = [];
    while (tuChuyen.length || chung.length) {
      bo.push(...tuChuyen.splice(0, 3));
      if (chung.length) bo.push(chung.shift());
    }
    i = 0;
    hien();
  }

  function capNhatDiem() {
    document.getElementById("hoc-diem").textContent = luu.diem;
    document.getElementById("hoc-chuoi").textContent = luu.chuoi;
    localStorage.setItem("hoc", JSON.stringify(luu));
  }

  function hien() {
    capNhatDiem();
    const el = document.getElementById("hoc-the");
    daTraLoi = false;
    if (!bo.length) { el.innerHTML = '<div class="empty">Chưa có câu hỏi.</div>'; return; }
    const c = bo[i % bo.length];
    el.innerHTML = "";
    if (c.anh) {
      const img = document.createElement("img"); img.src = `/anh/${c.anh}`; img.alt = "Ảnh từ chuyến đi"; el.appendChild(img);
    }
    if (c.nguon) { const s = document.createElement("div"); s.className = "src"; s.textContent = c.nguon; el.appendChild(s); }
    const q = document.createElement("div"); q.className = "q"; q.textContent = c.q; el.appendChild(q);
    c.opts.forEach((t, k) => {
      const b = document.createElement("button"); b.className = "opt"; b.textContent = t;
      b.onclick = () => traLoi(c, k, el); el.appendChild(b);
    });
  }

  function traLoi(c, k, el) {
    if (daTraLoi) return;
    daTraLoi = true;
    const nut = el.querySelectorAll(".opt");
    nut[c.dung].classList.add("right");
    if (k === c.dung) { luu.diem += 10; luu.chuoi += 1; } else { nut[k].classList.add("wrong"); luu.chuoi = 0; }
    capNhatDiem();
    const g = document.createElement("div"); g.className = "lesson"; g.textContent = c.giai; el.appendChild(g);
    const n = document.createElement("button"); n.className = "btn next"; n.textContent = "Câu tiếp";
    n.onclick = () => { i++; hien(); }; el.appendChild(n);
  }

  return { nap };
})();
