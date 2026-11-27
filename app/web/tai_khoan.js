// Tai khoan (moi vai tro): ho so, lien ket + quyen, doi mat khau. Quan tri: nguoi dung, kit, lien ket.
const QUYEN = { q_vi_tri: ["Vị trí khi đang đi", "Chỉ khi có chuyến đi"], q_lich_su: ["Lịch sử chuyến đi", "Đường đi, thời gian"],
  q_canh_bao: ["Cảnh báo an toàn", "Đi sát xe lớn, phanh gấp, ngã"], q_hoc_tap: ["Kết quả ôn tập", "Điểm, nhóm còn yếu"] };
const VAI_TRO = { hoc_sinh: "Học sinh", phu_huynh: "Phụ huynh", quan_tri: "Quản trị" };

const TaiKhoanUI = (() => {
  let demNguoc = null;

  const hoSo = (toi) => `
    <div class="card con"><div class="avatar">${chuDau(toi.nguoi.ho_ten)}</div>
      <div class="who"><div class="n">${esc(toi.nguoi.ho_ten)}</div>
        <div class="s">@${esc(toi.nguoi.ten_dang_nhap)} · ${VAI_TRO[toi.nguoi.vai_tro]}${toi.chu_kit ? ` · xe ${esc(toi.kit)}` : ""}</div></div></div>`;
  const doiMatKhau = `
    <div class="sec-label">Mật khẩu</div>
    <form class="card form" id="f-doi-mk">
      <label>Mật khẩu hiện tại<input name="cu" type="password" autocomplete="current-password" required></label>
      <label>Mật khẩu mới<input name="moi" type="password" autocomplete="new-password" minlength="6" required></label>
      <div class="form-loi"></div>
      <button class="btn-outline" type="submit">Đổi mật khẩu</button>
    </form>`;
  const sw = (lid, k, bat, tat) => `<label class="switch"><input type="checkbox" data-lid="${lid}" data-q="${k}"${bat ? " checked" : ""}${tat ? " disabled" : ""}><span></span></label>`;
  const dongQuyen = (lid, l, khoa) => Object.entries(QUYEN).map(([k, [t, s]]) =>
    `<div class="quyen"><div class="who"><div>${t}</div><div class="s">${s}</div></div>${sw(lid, k, l ? l[k] : true, khoa)}</div>`).join("");

  async function ve(toi) {
    toi = await App.capNhatToi();
    const vt = toi.nguoi.vai_tro, el = $("tk-noi-dung");
    let html = `<div class="page-head"><h1>Tài khoản</h1></div>` + hoSo(toi);
    if (vt === "hoc_sinh") {
      const ds = await api("/api/lien_ket");
      const cho = ds.filter((l) => l.trang_thai === "cho"), on = ds.filter((l) => l.trang_thai === "hoat_dong");
      const xem = Object.entries(toi.nguoi_xem).filter(([, ten]) => ten.length);
      html += `<div class="sec-label">Ai đang xem dữ liệu của bạn</div><div class="card">` + (xem.length ? xem.map(([k, ten]) =>
        `<div class="quyen"><div class="who"><div>${QUYEN[k][0]}</div><div class="s">${esc(ten.join(", "))}</div></div></div>`).join("")
        : '<div class="empty" style="padding:8px">Chưa ai xem dữ liệu của bạn.</div>') + `</div>`;
      for (const l of cho) html += `
        <div class="sec-label">Yêu cầu liên kết</div>
        <div class="card"><div class="card-h">${esc(l.ten_khac)} muốn liên kết</div>
          <div class="s" style="color:var(--muted);font-size:14px">Chọn những gì cho phép xem. Đổi được bất cứ lúc nào.</div>
          ${dongQuyen(l.id, null, false)}
          <div class="btn-row"><button class="btn-outline" data-huy="${l.id}">Từ chối</button><button class="btn" data-dong-y="${l.id}">Đồng ý</button></div></div>`;
      html += `<div class="sec-label">Phụ huynh đã liên kết</div>` + (on.length ? on.map((l) => `
        <div class="card"><div class="card-h">${esc(l.ten_khac)}<span class="r">từ ${fmtNgay(l.xac_nhan_luc)}</span></div>
          ${dongQuyen(l.id, l, false)}
          <button class="btn-text" data-huy="${l.id}">Huỷ liên kết</button></div>`).join("") : '<div class="card empty">Chưa liên kết với ai.</div>');
      html += `<div class="card" id="khoi-ma"><div class="card-h">Thêm phụ huynh</div>
          <div class="s" style="color:var(--muted);font-size:14px">Tạo mã rồi đọc cho bố mẹ nhập. Mã dùng một lần, hết hạn sau 10 phút.</div>
          <div id="ma-lk"></div><div class="btn-row"><button class="btn" id="tao-ma">Tạo mã liên kết</button></div></div>`;
    } else if (vt === "phu_huynh") {
      const ds = await api("/api/lien_ket");
      html += `<div class="sec-label">Liên kết với con</div><form class="card form" id="f-nhap-ma">
          <label>Mã 6 số con đọc cho bạn<input name="ma" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" placeholder="••••••" required></label>
          <div class="form-loi"></div><button class="btn" type="submit">Gửi yêu cầu</button></form>`;
      html += ds.map((l) => `
        <div class="card"><div class="card-h">${esc(l.ten_khac)}<span class="r">${l.trang_thai === "cho" ? "chờ con đồng ý" : "đang liên kết"}</span></div>
          ${l.trang_thai === "hoat_dong" ? dongQuyen(l.id, l, true) + '<div class="s" style="color:var(--muted);font-size:13px;margin-top:6px">Con quyết định các quyền này.</div>' : ""}
          <button class="btn-text" data-huy="${l.id}">${l.trang_thai === "cho" ? "Rút yêu cầu" : "Huỷ liên kết"}</button></div>`).join("");
    }
    el.innerHTML = html + doiMatKhau;
    ganSuKien(toi);
  }

  function ganSuKien(toi) {
    const el = $("tk-noi-dung");
    el.querySelectorAll("[data-huy]").forEach((b) => b.addEventListener("click", async () => {
      if (!confirm("Huỷ liên kết này? Hai bên đều nhận thông báo.")) return;
      try { await api(`/api/lien_ket/${b.dataset.huy}/huy`, {}); toast("Đã huỷ"); ve(toi); } catch (e) { toast(e.message); }
    }));
    el.querySelectorAll("[data-dong-y]").forEach((b) => b.addEventListener("click", async () => {
      const card = b.closest(".card"), quyen = {};
      card.querySelectorAll("input[data-q]").forEach((i) => { quyen[i.dataset.q] = i.checked; });
      try { await api(`/api/lien_ket/${b.dataset.dongY}/dong_y`, { quyen }); toast("Đã liên kết"); ve(toi); } catch (e) { toast(e.message); }
    }));
    // Lien ket dang hoat dong: bat / tat quyen ngay (yeu cau dang cho thi chi doi tren giao dien, gui khi bam Dong y)
    el.querySelectorAll("input[data-q]").forEach((i) => i.addEventListener("change", async () => {
      if (i.closest(".card").querySelector("[data-dong-y]")) return;
      try { await api(`/api/lien_ket/${i.dataset.lid}/quyen`, { quyen: i.dataset.q, bat: i.checked }); toast(i.checked ? "Đã mở quyền" : "Đã tắt quyền"); }
      catch (e) { i.checked = !i.checked; toast(e.message); }
    }));
    const tao = $("tao-ma");
    if (tao) tao.addEventListener("click", async () => {
      try {
        const r = await api("/api/lien_ket/ma", {});
        clearInterval(demNguoc);
        const ve1 = () => {
          const con = Math.max(0, Math.round(r.het_han - Date.now() / 1000));
          $("ma-lk").innerHTML = con ? `<div class="ma-lk">${r.ma}</div><div class="s" style="text-align:center;color:var(--muted);font-family:var(--mono)">còn ${Math.floor(con / 60)}:${String(con % 60).padStart(2, "0")}</div>`
            : '<div class="empty">Mã đã hết hạn.</div>';
          if (!con) clearInterval(demNguoc);
        };
        ve1(); demNguoc = setInterval(ve1, 1000);
        tao.textContent = "Tạo mã khác";
      } catch (e) { toast(e.message); }
    });
    const fm = $("f-nhap-ma");
    if (fm) fm.addEventListener("submit", async (e) => {
      e.preventDefault();
      try { await api("/api/lien_ket/nhap_ma", { ma: new FormData(fm).get("ma") }); toast("Đã gửi. Chờ con đồng ý."); ve(toi); }
      catch (err) { fm.querySelector(".form-loi").textContent = err.message; }
    });
    $("f-doi-mk").addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = new FormData(e.target);
      try { await api("/api/doi_mat_khau", { cu: f.get("cu"), moi: f.get("moi") }); toast("Đã đổi. Đăng nhập lại."); App.dangXuatCucBo(); }
      catch (err) { e.target.querySelector(".form-loi").textContent = err.message; }
    });
  }
  return { ve };
})();

// ==================================================================== QUAN TRI
const QuanTri = (() => {
  async function ve() {
    const d = await api("/api/qt/nguoi_dung");
    const hs = d.nguoi_dung.filter((u) => u.vai_tro === "hoc_sinh");
    const chu = d.nguoi_dung.find((u) => u.id === d.kit.hoc_sinh_id);
    const tt = { cho: "chờ xác nhận", hoat_dong: "đang liên kết", da_huy: "đã huỷ" };
    $("qt-nd").innerHTML = `
      <div class="legend"><span><i style="background:#72C273"></i>Học sinh <b>${hs.length}</b></span>
        <span><i style="background:#F59E0B"></i>Phụ huynh <b>${d.nguoi_dung.filter((u) => u.vai_tro === "phu_huynh").length}</b></span>
        <span><i style="background:#141414"></i>Quản trị <b>${d.nguoi_dung.filter((u) => u.vai_tro === "quan_tri").length}</b></span></div>
      <div class="card rows">${d.nguoi_dung.map((u) => `
        <div class="item" data-uid="${u.id}"><div class="avatar">${chuDau(u.ho_ten)}</div>
          <div class="who"><div class="n">${esc(u.ho_ten)}${u.khoa ? ' <span class="tag">đã khoá</span>' : ""}</div>
            <div class="s">@${esc(u.ten_dang_nhap)} · ${VAI_TRO[u.vai_tro]}${u.id === d.kit.hoc_sinh_id ? ` · xe ${d.kit.id}` : ""}</div>
            <div class="dat-mk hidden"><div class="btn-row"><input type="password" placeholder="Mật khẩu mới" minlength="6"><button class="btn-outline luu-mk">Lưu</button></div></div></div>
          <div style="display:flex;flex-direction:column;gap:2px;align-items:flex-end">
            <button class="btn-text mo-mk" style="color:var(--brand-deep)">Mật khẩu</button>
            <button class="btn-text khoa">${u.khoa ? "Mở khoá" : "Khoá"}</button></div></div>`).join("")}</div>

      <div class="sec-label">Kit ${esc(d.kit.id)}</div>
      <div class="card form"><div class="s" style="color:var(--muted);font-size:14px">Đang gắn với: <b style="color:var(--ink)">${chu ? esc(chu.ho_ten) : "chưa gắn"}</b>. Chuyến đi, ảnh của kit thuộc học sinh này.</div>
        <div class="btn-row"><select id="qt-kit">${hs.map((u) => `<option value="${u.id}"${u.id === d.kit.hoc_sinh_id ? " selected" : ""}>${esc(u.ho_ten)}</option>`).join("")}</select>
        <button class="btn-outline" id="qt-gan">Gắn kit</button></div></div>

      <div class="sec-label">Thêm tài khoản</div>
      <form class="card form" id="f-qt-tao">
        <div class="row2"><label>Tên đăng nhập<input name="ten" autocapitalize="none" required></label>
          <label>Vai trò<select name="vai_tro"><option value="hoc_sinh">Học sinh</option><option value="phu_huynh">Phụ huynh</option><option value="quan_tri">Quản trị</option></select></label></div>
        <label>Họ tên<input name="ho_ten" required></label>
        <label>Mật khẩu<input name="mat_khau" type="password" minlength="6" autocomplete="new-password" required></label>
        <div class="form-loi"></div><button class="btn" type="submit">Tạo</button></form>

      <div class="sec-label">Liên kết</div>
      <div class="card rows">${d.lien_ket.length ? d.lien_ket.map((l) => `<div class="item"><div class="who"><div>${esc(l.phu_huynh)} → ${esc(l.hoc_sinh)}</div>
        <div class="s">${tt[l.trang_thai]} · ${fmtNgay(l.tao_luc)}</div></div></div>`).join("") : '<div class="empty">Chưa có.</div>'}</div>
      <p class="note" style="color:var(--muted);font-size:13px;margin:12px 4px">Quản trị không xem được vị trí, chuyến đi hay ảnh của học sinh.</p>`;

    const el = $("qt-nd");
    el.querySelectorAll(".mo-mk").forEach((b) => b.addEventListener("click", () => b.closest(".item").querySelector(".dat-mk").classList.toggle("hidden")));
    el.querySelectorAll(".luu-mk").forEach((b) => b.addEventListener("click", async () => {
      const it = b.closest(".item"), mk = it.querySelector("input").value;
      try { await api(`/api/qt/nguoi_dung/${it.dataset.uid}/mat_khau`, { mat_khau: mk }); toast("Đã đặt mật khẩu, tài khoản này bị đăng xuất mọi nơi"); ve(); }
      catch (e) { toast(e.message); }
    }));
    el.querySelectorAll(".khoa").forEach((b) => b.addEventListener("click", async () => {
      const it = b.closest(".item");
      try { await api(`/api/qt/nguoi_dung/${it.dataset.uid}/khoa`, { khoa: b.textContent === "Khoá" }); ve(); } catch (e) { toast(e.message); }
    }));
    $("qt-gan").addEventListener("click", async () => {
      try { await api("/api/qt/kit", { hoc_sinh_id: +$("qt-kit").value }); toast("Đã gắn kit"); ve(); } catch (e) { toast(e.message); }
    });
    $("f-qt-tao").addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = Object.fromEntries(new FormData(e.target));
      try { await api("/api/qt/nguoi_dung", f); toast("Đã tạo tài khoản"); ve(); } catch (err) { e.target.querySelector(".form-loi").textContent = err.message; }
    });
  }
  return { ve };
})();
