// On tap: cau hoi tu anh that cua chinh chuyen di (lan sat xe lon co anh), xen cau hoi chung.
// Moi lan tra loi gui len Pi (/api/hoc/tra_loi) de phu huynh co quyen "ket qua on tap" xem duoc.
const Hoc = (() => {
  let bo = [], i = 0, daTraLoi = false;

  const VI_TRI = ["Bên phải thân xe", "Bên trái thân xe", "Ngay sau đuôi xe", "Phía trước đầu xe"];
  function viTriDung(e) {
    if (e.vung === "P" || e.vung === "P0") return 0;
    if (e.vung === "T") return 1;
    if (e.vung === "S") return 2;
    if (e.vung === "hong") return e.ben === "trai" ? 0 : 1;  // xe lon ben trai ban = ban o ben phai xe lon
    return -1;
  }
  const nhomCua = (e) => e.vung === "P0" ? "P" : (e.vung || "chung");

  function tuSuKien(e, chuyen) {
    const xe = ND.tenXe(e.lop), out = [], nhom = nhomCua(e);
    const nguon = `Chuyến ${chuyen} · ${new Date(e.bat_dau * 1000).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })}`;
    const vt = viTriDung(e);
    if (vt >= 0) out.push({ id: `sk${e.id}_vt`, nhom, chuyen_id: e.chuyen_id, anh: e.anh, nguon, q: `Bạn đang ở đâu so với ${xe}?`, opts: VI_TRI, dung: vt, giai: ND.moTa(e) });
    out.push({ id: `sk${e.id}_thay`, nhom, chuyen_id: e.chuyen_id, anh: e.anh, nguon, q: `Tài xế ${xe} có thấy bạn không?`,
      opts: ["Thấy rõ qua gương", "Gần như không thấy", "Thấy nếu bạn bấm còi"], dung: 1, giai: ND.moTa(e) });
    const dung = ND.baiHoc(e);
    const opts = [dung, "Tăng tốc chen lên trước", "Cứ chạy kè tới khi xe đi qua"].map((t, k) => ({ t, k })).sort(() => Math.random() - 0.5);
    out.push({ id: `sk${e.id}_lam`, nhom, chuyen_id: e.chuyen_id, anh: e.anh, nguon, q: "Gặp lại cảnh này, bạn làm gì?",
      opts: opts.map((o) => o.t), dung: opts.findIndex((o) => o.k === 0), giai: dung });
    return out;
  }

  async function nap() {
    let tuChuyen = [];
    const toi = App.toi();
    if (toi && toi.chu_kit) {
      try {
        const ds = await api("/api/chuyen");
        for (const c of ds.slice(0, 10)) {
          if (!c.so_lan_ke) continue;
          const ct = await api(`/api/chuyen/${c.id}`);
          for (const e of ct.su_kien)
            if (e.loai === "ke_xe_lon" && e.anh) tuChuyen.push(...tuSuKien(e, c.id.slice(6, 8) + "/" + c.id.slice(4, 6)));
        }
      } catch (err) { /* chi dung cau hoi chung */ }
    }
    $("hoc-nguon").textContent = tuChuyen.length;
    const chung = ND.cauHoiChung.map((c, k) => Object.assign({ id: `chung${k}`, nhom: "chung" }, c)).sort(() => Math.random() - 0.5);
    bo = [];
    while (tuChuyen.length || chung.length) {
      bo.push(...tuChuyen.splice(0, 3));
      if (chung.length) bo.push(chung.shift());
    }
    i = 0;
    try { diem(await api("/api/hoc/thong_ke")); } catch (e) { /* van cho lam bai */ }
    hien();
  }

  function diem(tk) {
    $("hoc-diem").textContent = tk.diem;
    $("hoc-chuoi").textContent = tk.chuoi;
  }

  function hien() {
    const el = $("hoc-the");
    daTraLoi = false;
    if (!bo.length) { el.innerHTML = '<div class="empty">Chưa có câu hỏi.</div>'; return; }
    const c = bo[i % bo.length];
    el.innerHTML = (c.anh ? `<img src="/anh/${esc(c.anh)}" alt="Ảnh từ chuyến đi">` : "") +
      (c.nguon ? `<div class="src">${esc(c.nguon)}</div>` : "") + `<div class="q">${esc(c.q)}</div>` +
      c.opts.map((t, k) => `<button class="opt" data-k="${k}">${esc(t)}</button>`).join("");
    el.querySelectorAll(".opt").forEach((b) => b.addEventListener("click", () => traLoi(c, +b.dataset.k, el)));
  }

  async function traLoi(c, k, el) {
    if (daTraLoi) return;
    daTraLoi = true;
    const nut = el.querySelectorAll(".opt");
    nut[c.dung].classList.add("right");
    if (k !== c.dung) nut[k].classList.add("wrong");
    if (navigator.vibrate) navigator.vibrate(k === c.dung ? 15 : [20, 40, 20]);
    el.insertAdjacentHTML("beforeend", `<div class="lesson">${esc(c.giai)}</div><button class="btn next">Câu tiếp</button>`);
    el.querySelector(".next").addEventListener("click", () => { i++; hien(); window.scrollTo(0, 0); });
    try { diem(await api("/api/hoc/tra_loi", { cau: c.id, nhom: c.nhom, dung: k === c.dung, chuyen_id: c.chuyen_id || null })); }
    catch (e) { toast("Chưa lưu được câu trả lời: " + e.message); }
  }

  return { nap };
})();
