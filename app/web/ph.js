// Phu huynh: tong quan (vi tri truc tiep), canh bao, hoc tap. Moi trang chi hien khi con da cap quyen tuong ung;
// server cung kiem lai quyen o tung API.
const PH = (() => {
  let con = [], chon = null, poll = null, banDo = null, lop = null, locCB = "tat_ca";
  const TEN_NHOM = { P: "Bên phải xe lớn", T: "Bên trái xe lớn", S: "Sau đuôi xe lớn", hong: "Sát bên hông", chung: "Kiến thức chung" };

  const conChon = () => con.find((c) => c.hoc_sinh_id === chon && c.trang_thai === "hoat_dong");
  const coQuyen = (q) => { const c = conChon(); return !!(c && c.quyen[q]); };
  const conDangXem = () => (conChon() || {}).hoc_sinh_id || null;
  function moTaCon(q) {
    const c = conChon();
    if (!c) return "Chưa liên kết với con.";
    return c.quyen[q] ? `Của ${c.ho_ten}.` : `${c.ho_ten} chưa cho xem mục này.`;
  }

  async function napCon() {
    con = await api("/api/ph/con");
    const luu = +localStorage.getItem("ph_con");
    const on = con.filter((c) => c.trang_thai === "hoat_dong");
    chon = (on.find((c) => c.hoc_sinh_id === luu) || on[0] || {}).hoc_sinh_id || null;
  }
  function chonCon(id) { chon = id; localStorage.setItem("ph_con", id); }

  // ------------------------------------------------------------------ tong quan
  async function tongQuan() {
    await napCon();
    const toi = App.toi();
    $("ph-chao").textContent = `Chào ${toi.nguoi.ho_ten.trim().split(/\s+/).pop()}`;
    const on = con.filter((c) => c.trang_thai === "hoat_dong");
    $("ph-mo-ta").textContent = on.length ? (on.some((c) => c.dang_di) ? "Con đang trên đường." : "Hiện không có chuyến nào.") : "Chưa liên kết với con.";
    if (!con.length) {
      $("ph-con").innerHTML = `<div class="card"><div class="card-h">Liên kết với con</div>
        <div class="s" style="color:var(--muted);font-size:14px">Nhờ con mở Tài khoản → Tạo mã liên kết, rồi nhập mã 6 số ở trang Tài khoản của bạn.</div>
        <div class="btn-row"><button class="btn" id="ph-di-tk">Nhập mã</button></div></div>`;
      $("ph-di-tk").addEventListener("click", () => App.moTab("tab-tai-khoan"));
    } else {
      $("ph-con").innerHTML = con.map((c) => {
        const tt = c.trang_thai !== "hoat_dong" ? '<span class="trang-thai">Chờ con đồng ý</span>'
          : !c.quyen.q_vi_tri ? '<span class="trang-thai">Không chia sẻ vị trí</span>'
          : c.dang_di ? '<span class="trang-thai on"><i></i>Đang đi</span>' : '<span class="trang-thai"><i></i>Không có chuyến</span>';
        const q = Object.entries(c.quyen).filter(([, v]) => v).map(([k]) => `<span class="tag">${QUYEN[k][0].toLowerCase()}</span>`).join("");
        return `<div class="card press con${c.hoc_sinh_id === chon ? "" : ""}" data-hs="${c.hoc_sinh_id}" style="${c.hoc_sinh_id === chon && con.length > 1 ? "border-color:var(--brand)" : ""}">
          <div class="avatar">${chuDau(c.ho_ten)}</div>
          <div class="who"><div class="n">${esc(c.ho_ten)}</div><div>${tt}</div>${c.trang_thai === "hoat_dong" ? `<div class="tags">${q}</div>` : ""}</div></div>`;
      }).join("");
      $("ph-con").querySelectorAll("[data-hs]").forEach((el) => el.addEventListener("click", () => { chonCon(+el.dataset.hs); tongQuan(); }));
    }
    dungTrucTiep(true);
  }

  async function capNhatViTri() {
    const c = conChon();
    const khoi = $("ph-truc-tiep");
    if (!c || !c.quyen.q_vi_tri) { khoi.classList.add("hidden"); return; }
    let v;
    try { v = await api(`/api/ph/vi_tri?hs=${c.hoc_sinh_id}`); } catch (e) { khoi.classList.add("hidden"); return; }
    if (!v.dang_di) { khoi.classList.add("hidden"); return; }
    khoi.classList.remove("hidden");
    $("ph-tt-tieu-de").textContent = v.lat == null ? `${c.ho_ten} đang đi · chờ GPS` : `${c.ho_ten} đang đi`;
    if (!banDo) {
      banDo = L.map("ph-ban-do", { zoomControl: false });
      lopNen().addTo(banDo);
      banDo.setView([v.lat || 10.78, v.lng || 106.69], 16);
    }
    setTimeout(() => banDo.invalidateSize(), 50);
    if (lop) lop.remove();
    lop = L.layerGroup().addTo(banDo);
    if (v.duong_di && v.duong_di.length > 1) L.polyline(v.duong_di, { color: "#3E8E41", weight: 4 }).addTo(lop);
    if (v.lat != null) {
      L.circleMarker([v.lat, v.lng], { radius: 9, color: "#fff", weight: 3, fillColor: "#3E8E41", fillOpacity: 1 }).addTo(lop);
      banDo.panTo([v.lat, v.lng]);
    }
    const muc = v.muc;
    $("ph-tt-so").innerHTML = `
      <div class="stat"><div class="k">Tốc độ</div><div class="num">${v.kmh != null ? Math.round(v.kmh) : "–"}<small> km/h</small></div></div>
      <div class="stat"><div class="k">Cảnh báo</div><div class="num" style="color:${muc >= 2 ? "var(--danger)" : "inherit"}">${muc == null ? "–" : muc}</div></div>
      <div class="stat"><div class="k">Cập nhật</div><div class="num">${v.lat == null ? "–" : Math.round(v.tuoi_s)}<small> s trước</small></div></div>`;
  }
  function dungTrucTiep(chay) {
    clearInterval(poll);
    if (chay && App.toi() && App.toi().nguoi.vai_tro === "phu_huynh") { capNhatViTri(); poll = setInterval(capNhatViTri, 5000); }
  }

  // ------------------------------------------------------------------ canh bao
  async function canhBao() {
    await napCon();
    const el = $("ph-ds-canh-bao");
    $("ph-loc").innerHTML = "";
    if (!coQuyen("q_canh_bao")) { el.innerHTML = `<div class="empty">${esc(moTaCon("q_canh_bao"))}</div>`; return; }
    const ds = await api(`/api/ph/canh_bao?hs=${chon}`);
    const ve = () => {
      const loc = ds.filter((e) => locCB === "tat_ca" || (locCB === "ke" ? e.loai === "ke_xe_lon" : e.loai === "imu"));
      $("ph-loc").outerHTML = `<div class="seg" id="ph-loc">${[["tat_ca", "Tất cả"], ["ke", "Sát xe lớn"], ["lai", "Lái xe"]].map(([k, t]) =>
        `<button data-l="${k}" class="${locCB === k ? "on" : ""}">${t}</button>`).join("")}</div>`;
      $("ph-loc").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => { locCB = b.dataset.l; ve(); }));
      el.innerHTML = loc.length ? loc.map(theSuKien).join("") : '<div class="empty">Không có cảnh báo nào.</div>';
      ganAnh(el);
    };
    ve();
  }

  // ------------------------------------------------------------------ hoc tap
  async function hocTap() {
    await napCon();
    const el = $("ph-hoc");
    $("ph-hoc-mo-ta").textContent = moTaCon("q_hoc_tap");
    if (!coQuyen("q_hoc_tap")) { el.innerHTML = ""; return; }
    const tk = await api(`/api/hoc/thong_ke?hs=${chon}`);
    const ti = tk.tong ? Math.round(100 * tk.dung / tk.tong) : 0;
    const max = Math.max(1, ...tk.bay_ngay.map((d) => d.so_cau));
    const thu = ["CN", "T2", "T3", "T4", "T5", "T6", "T7"];
    el.innerHTML = `
      <div class="stats3">
        <div class="stat"><div class="k">Đã làm</div><div class="num">${tk.tong}<small> câu</small></div></div>
        <div class="stat"><div class="k">Đúng</div><div class="num">${ti}<small>%</small></div></div>
        <div class="stat"><div class="k">Chuỗi đúng</div><div class="num flame">${tk.chuoi}</div></div></div>
      ${tk.nhom_yeu.length ? `<div class="card" style="border-color:#F5C26B;background:#FFF8EA;margin-bottom:12px">
        <div class="card-h" style="margin:0">Nên ôn thêm: ${tk.nhom_yeu.map((k) => TEN_NHOM[k] || k).join(", ")}</div></div>` : ""}
      <div class="card"><div class="card-h">7 ngày qua<span class="r">${tk.lan_cuoi ? "làm lần cuối " + truoc(Date.now() / 1000 - tk.lan_cuoi) : "chưa làm bài"}</span></div>
        <div class="bars">${tk.bay_ngay.map((d) => `<div class="b"><div class="col" style="height:${Math.max(6, 80 * d.so_cau / max)}px">
          <i style="height:${d.so_cau ? 100 * d.dung / d.so_cau : 0}%"></i></div><div class="d">${thu[new Date(d.ngay * 1000).getDay()]}</div></div>`).join("")}</div></div>
      <div class="sec-label">Theo nhóm</div>
      <div class="card">${Object.keys(tk.nhom).length ? Object.entries(tk.nhom).map(([k, v]) => {
        const p = Math.round(100 * v.dung / v.so_cau);
        return `<div class="nhom"><div class="h"><span>${TEN_NHOM[k] || k}</span><span class="num">${v.dung}/${v.so_cau}</span></div>
          <div class="prog${tk.nhom_yeu.includes(k) ? " yeu" : ""}"><i style="width:${p}%"></i></div></div>`;
      }).join("") : '<div class="empty">Con chưa làm câu nào.</div>'}</div>`;
  }

  return { tongQuan, canhBao, hocTap, dungTrucTiep, conDangXem, moTaCon, coQuyen, napCon };
})();
