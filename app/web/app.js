// App "Hoc tu duong": ket noi Pi qua /api/truc_tiep (SSE), ve radar, chuyen di, thiet bi.
(() => {
  const $ = (id) => document.getElementById(id);
  let snap = null, tLast = 0, veRadar = false;

  // ------------------------------------------------------------------ thiet bi (moi luong mot "nguoi" trong danh ba)
  const ICON = {
    vision: '<path d="M3 8h3l2-3h8l2 3h3v11H3z"/><circle cx="12" cy="13" r="4"/>',
    gps: '<path d="M12 21s-7-6.5-7-12a7 7 0 0114 0c0 5.5-7 12-7 12z"/><circle cx="12" cy="9" r="2.5"/>',
    helmet: '<path d="M3 16a9 9 0 0118 0z"/><path d="M3 16h18v2H3zM12 7v5"/>',
    imu: '<path d="M4 12h3l2-6 4 12 2-6h5"/>',
    output: '<path d="M9 18h6M10 21h4M12 3a6 6 0 00-4 10.5c.7.7 1 1.5 1 2.5h6c0-1 .3-1.8 1-2.5A6 6 0 0012 3z"/>',
    nguon: '<circle cx="8" cy="12" r="4"/><path d="M12 12h9M17 12v3M20 12v2"/>',
    app_phat_lai: '<path d="M8 5v14l11-7z"/>',
  };
  const TEN = { vision: "Camera AI", gps: "GPS", helmet: "Mũ bảo hiểm", imu: "Cảm biến chuyển động", output: "Đèn và còi",
    nguon: "Chìa khoá, nguồn", app_phat_lai: "Phát lại" };
  const LOI_CAM_BIEN = { vision: "Camera mất hình", gps: "Chưa bắt được vệ tinh", helmet: "Không thấy mũ", imu: "Không đọc được cảm biến",
    output: "Không bật được đèn, còi", nguon: "Không đọc được chìa khoá" };
  const ANH_HUONG = { vision: "radar, cảnh báo, ảnh", gps: "tốc độ, bản đồ", helmet: "nhắc cài quai", imu: "phanh gấp, ngã",
    output: "đèn gương, còi", nguon: "tự mở, đóng chuyến" };
  const ten = (l) => TEN[l] || l;

  const truoc = (s) => s < 60 ? "vừa xong" : s < 3600 ? `${Math.round(s / 60)} phút trước` : `${Math.round(s / 3600)} giờ trước`;
  function dongPhu(s) {
    if (s.trang_thai === "tot") return [`Đang hoạt động · ${Math.round(s.tan_so)} lần/giây`, ""];
    if (s.trang_thai === "mat") return [s.tuoi_s == null ? "Chưa thấy từ lúc bật" : `Mất tín hiệu · ${truoc(s.tuoi_s)}`, "bad"];
    if (s.trang_thai === "ok_false") return [LOI_CAM_BIEN[s.luong] || "Báo lỗi cảm biến", "bad"];
    if (s.trang_thai === "sai_hop_dong") return ["Gửi sai dữ liệu", "bad"];
    return [`Gửi chậm · ${s.tan_so.toFixed(1)}/${s.can_tan_so} lần/giây`, "bad"];
  }
  // Mot dong trong lich su chuyen: trang thai luc do
  const suCo = (r) => ({ mat: "mất tín hiệu", sai_hop_dong: "gửi sai dữ liệu", cham: "gửi chậm" }[r.trang_thai] ||
    (LOI_CAM_BIEN[r.luong] || "báo lỗi cảm biến").toLowerCase());
  const mauDot = (t) => t === "tot" ? "on" : t === "mat" ? "off" : "warn";

  const moRong = new Set();
  function veThietBi() {
    if (!snap) return;
    const ds = snap.suc_khoe.filter((s) => s.luong !== "app_phat_lai" || s.trang_thai !== "mat");
    const thuTu = { tot: 2, cham: 1, ok_false: 1, sai_hop_dong: 0, mat: 0 };
    ds.sort((a, b) => thuTu[a.trang_thai] - thuTu[b.trang_thai] || ten(a.luong).localeCompare(ten(b.luong)));
    const chay = ds.filter((s) => s.trang_thai === "tot").length;
    $("tt-tom-tat").textContent = `${chay}/${ds.length} đang chạy`;
    const loi = ds.filter((s) => s.trang_thai === "ok_false" || s.trang_thai === "cham").length;
    $("tt-chu-thich").innerHTML = `<span><i style="background:#31A24C"></i>Đang chạy <b>${chay}</b></span>` +
      `<span><i style="background:#F59E0B"></i>Báo lỗi <b>${loi}</b></span>` +
      `<span><i style="background:#BDBDBD"></i>Mất <b>${ds.length - chay - loi}</b></span>`;
    $("tt-luong").innerHTML = ds.map((s) => {
      const [phu, cls] = dongPhu(s);
      const mo = moRong.has(s.luong);
      return `<div class="contact${mo ? " mo" : ""}" data-l="${s.luong}">
          <div class="avatar"><svg viewBox="0 0 24 24">${ICON[s.luong] || ""}</svg><span class="dot ${mauDot(s.trang_thai)}"></span></div>
          <div class="who"><div class="n">${esc(ten(s.luong))}</div><div class="s ${cls}">${esc(phu)}</div></div>
          <svg class="chev" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6"/></svg></div>` + (mo ? `
        <div class="more">
          ${ANH_HUONG[s.luong] ? `<div>Dùng cho ${ANH_HUONG[s.luong]}</div>` : ""}
          ${s.phu_trach ? `<div>Phụ trách: ${esc(s.phu_trach)}</div>` : ""}
          <div class="mono">${s.luong} · cổng ${s.cong} · ${s.tan_so.toFixed(1)}/${s.can_tan_so} gói/s${s.so_sai ? ` · ${s.so_sai} gói sai` : ""}</div>
          ${s.ly_do ? `<div class="mono">${esc(s.ly_do)}</div>` : ""}
        </div>` : "");
    }).join("");
  }
  $("tt-luong").addEventListener("click", (e) => {
    const c = e.target.closest(".contact");
    if (!c) return;
    moRong.has(c.dataset.l) ? moRong.delete(c.dataset.l) : moRong.add(c.dataset.l);
    veThietBi();
  });

  // ------------------------------------------------------------------ tab (dia chi #chuyen, #hoc, #tinh-trang mo thang tab do)
  const TIEU_DE = { "tab-radar": "Radar", "tab-chuyen": "Chuyến đi", "tab-hoc": "Ôn tập", "tab-tinh-trang": "Thiết bị" };
  function moTab(tab) {
    document.querySelectorAll("[data-tab]").forEach((x) => x.classList.toggle("active", x.dataset.tab === tab));
    document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.id === tab));
    $("tieu-de").textContent = TIEU_DE[tab];
    dongMenu();
    window.scrollTo(0, 0);
    if (tab === "tab-chuyen") napDanhSach();
    if (tab === "tab-hoc") Hoc.nap();
    if (tab === "tab-tinh-trang") veThietBi();
    history.replaceState(null, "", tab === "tab-radar" ? location.pathname : "#" + tab.slice(4));
  }
  document.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", (e) => { e.preventDefault(); moTab(b.dataset.tab); }));
  function dongMenu() { $("sidebar").classList.remove("open"); $("scrim").classList.remove("show"); }
  $("mo-menu").addEventListener("click", () => { $("sidebar").classList.add("open"); $("scrim").classList.add("show"); });
  $("scrim").addEventListener("click", dongMenu);
  window.addEventListener("scroll", () => $("topbar").classList.toggle("scrolled", window.scrollY > 4), { passive: true });

  // ------------------------------------------------------------------ ket noi truc tiep
  function ketNoi() {
    const es = new EventSource("/api/truc_tiep");
    es.onmessage = (ev) => { snap = JSON.parse(ev.data); tLast = Date.now(); capNhat(); };
    es.onerror = () => daKetNoi(false);
  }
  function daKetNoi(on) {
    $("ket-noi").className = "dot " + (on ? "on" : "off");
    $("sb-ket-noi").className = "r" + (on ? "" : " off");
    $("sb-ket-noi").textContent = on ? "Đang kết nối" : "Mất kết nối";
    if (on && snap) $("sb-chuyen").textContent = snap.chuyen ? `Chuyến lúc ${snap.chuyen.slice(9, 11)}:${snap.chuyen.slice(11, 13)}` : "Không ghi chuyến";
  }
  setInterval(() => {
    if (Date.now() - tLast > 2000) {
      daKetNoi(false);
      $("thong-bao").className = "banner lverr";
      $("thong-bao").textContent = "Mất kết nối tới xe. Kiểm tra Wi-Fi.";
    }
  }, 1000);

  function xeChinh(v) {
    let best = null;
    for (const x of v.xe || []) if (x.vung && (!best || x.muc > best.muc || (x.muc === best.muc && (x.nan_lai_s || 0) > (best.nan_lai_s || 0)))) best = x;
    return best;
  }

  let imuTruoc = {};
  function capNhat() {
    daKetNoi(true);
    const g = snap.goi, v = g.vision, pl = g.app_phat_lai;
    $("badge-phat-lai").classList.toggle("hidden", !pl);
    $("badge-gps-gia").classList.toggle("hidden", !(pl && pl.gps_gia));

    const ok = v && v.ok && v.muc_trai !== null;
    for (const [id, muc, giu] of [["ben-trai", ok ? v.muc_trai : null, ok && v.giu_trai], ["ben-phai", ok ? v.muc_phai : null, ok && v.giu_phai]]) {
      const el = $(id);
      el.className = "side " + (muc === null ? "lverr" : "lv" + muc);
      el.querySelector(".side-num").textContent = muc === null ? "?" : muc;
      el.querySelector(".side-txt").textContent = (id === "ben-trai" ? "Trái" : "Phải") + (giu ? " ·" : "");
    }
    const tb = $("thong-bao"), loi = $("radar-loi");
    if (!v || !ok) {
      tb.className = "banner lverr";
      tb.textContent = !v ? "Không có tín hiệu camera" : "Camera mất hình, đang nối lại";
      loi.classList.remove("hidden");
      loi.textContent = "Không biết xung quanh có gì. Đi chậm và tự quan sát.";
    } else {
      loi.classList.add("hidden");
      const m = Math.max(v.muc_trai, v.muc_phai), x = xeChinh(v);
      tb.className = "banner lv" + m;
      if (m === 0) tb.textContent = "An toàn";
      else if (!x) tb.textContent = "Xe lớn vừa khuất bên hông";
      else if (x.vung === "toi") tb.textContent = `Sắp tới gần ${ND.tenXe(x.lop)}` + (x.tau ? ` · ${x.tau.toFixed(1)} s` : "");
      else tb.textContent = ND.tieuDe(x) + (x.nan_lai_s ? ` · ${x.nan_lai_s.toFixed(1)} s` : "");
    }
    const gp = g.gps, h = g.helmet, o = g.output;
    chip("c-toc-do", !gp ? ["mất GPS", "bad"] : gp.ok ? [`${Math.round(gp.toc_do_kmh)} km/h`, ""] : ["chưa có", "warn"]);
    chip("c-mu", !h ? ["mất", "bad"] : !h.ok ? ["không rõ", "warn"] : h.cai_quai ? ["đã cài", "good"] : ["CHƯA CÀI", "bad"]);
    chip("c-cam", !v ? ["mất", "bad"] : v.ok ? [`${Math.round(v.fps)} fps`, "good"] : ["mất hình", "bad"]);
    chip("c-output", !o ? ["mất", "bad"] : !o.ok ? ["lỗi", "bad"] : o.coi ? ["đang kêu", "warn"] : o.chan_thieu.length === 3 ? ["chưa đấu", "mute"] : ["sẵn sàng", "good"]);
    const im = g.imu;
    if (im && im.ok) for (const k of Object.keys(ND.suKienImu)) { if (im[k] && !imuTruoc[k]) flash(ND.suKienImu[k]); imuTruoc[k] = im[k]; }

    const xau = snap.suc_khoe.filter((s) => s.trang_thai !== "tot" && !s.luong.startsWith("app"));
    document.querySelectorAll(".loi-dot").forEach((d) => d.classList.toggle("hidden", xau.length === 0));
    if ($("tab-tinh-trang").classList.contains("active")) veThietBi();
    if (!veRadar) { veRadar = true; requestAnimationFrame(() => { veRadar = false; Radar.ve($("radar"), ok ? v : null); }); }
  }
  function chip(id, [txt, cls]) { const el = $(id); el.textContent = txt; el.className = "v " + (cls || ""); }
  let flashTimer = null;
  function flash(txt) {
    const el = $("su-kien-imu"); el.textContent = txt; el.classList.remove("hidden");
    clearTimeout(flashTimer); flashTimer = setTimeout(() => el.classList.add("hidden"), 2500);
  }

  // ------------------------------------------------------------------ chuyen di
  const fmtNgay = (t) => new Date(t * 1000).toLocaleString("vi-VN", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit" });
  const fmtGio = (t) => new Date(t * 1000).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  const fmtPhut = (s) => s >= 60 ? `${Math.floor(s / 60)} phút` : `${Math.round(s)} giây`;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const lopDiem = (d) => d >= 80 ? "" : d >= 50 ? "mid" : "low";

  async function napDanhSach() {
    $("ct-chuyen").classList.add("hidden");
    const el = $("ds-chuyen");
    el.classList.remove("hidden");
    let ds;
    try { ds = await (await fetch("/api/chuyen")).json(); } catch (e) { el.innerHTML = '<div class="empty">Không tải được.</div>'; return; }
    if (!ds.length) { el.innerHTML = '<div class="empty">Chưa có chuyến nào.</div>'; return; }
    el.innerHTML = ds.map((c) => `
      <div class="card press trip" data-id="${c.id}">
        <div class="score ${lopDiem(c.diem)}">${c.diem}</div>
        <div class="info">
          <div class="t1">${c.bat_dau ? fmtNgay(c.bat_dau) : c.id}</div>
          <div class="t2">${c.quang_duong_km.toFixed(1)} km · ${fmtPhut((c.ket_thuc || 0) - (c.bat_dau || 0))} · ${c.so_lan_ke} lần sát xe lớn</div>
          <div class="tags">${c.dang_chay ? '<span class="tag live">đang ghi</span>' : ""}${c.phat_lai ? '<span class="tag warn">phát lại</span>' : ""}${c.gps_gia ? '<span class="tag warn">GPS giả lập</span>' : ""}${!c.co_gps ? '<span class="tag">không có GPS</span>' : ""}</div>
        </div>
      </div>`).join("");
    el.querySelectorAll(".trip").forEach((t) => t.addEventListener("click", () => moChuyen(t.dataset.id)));
  }
  $("ve-ds").addEventListener("click", napDanhSach);

  let banDo = null, lopBanDo = null, offline = null;
  async function taoBanDo() {
    if (offline === null) {
      try { offline = (await (await fetch("/api/thong_tin")).json()).ban_do_offline; } catch (e) { offline = false; }
    }
    if (!banDo) {
      banDo = L.map("ban-do", { zoomControl: false, attributionControl: true });
      L.tileLayer(offline ? "/ban_do/{z}/{x}/{y}.png" : "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        { maxZoom: 18, attribution: "© OpenStreetMap" }).addTo(banDo);
    }
    if (lopBanDo) lopBanDo.remove();
    lopBanDo = L.layerGroup().addTo(banDo);
  }

  async function moChuyen(id) {
    $("ds-chuyen").classList.add("hidden");
    $("ct-chuyen").classList.remove("hidden");
    window.scrollTo(0, 0);
    const ct = await (await fetch(`/api/chuyen/${id}`)).json();
    const t = ct.tom_tat, gm = t.giay_muc || [0, 0, 0, 0];
    $("ct-tom-tat").innerHTML = `
      <div class="card"><div class="trip"><div class="score ${lopDiem(t.diem)}">${t.diem}</div>
        <div class="info"><div class="t1">${t.bat_dau ? fmtNgay(t.bat_dau) : id}</div><div class="t2">Điểm an toàn (thử nghiệm)</div>
        <div class="tags">${t.phat_lai ? '<span class="tag warn">phát lại</span>' : ""}${t.gps_gia ? '<span class="tag warn">GPS giả lập</span>' : ""}</div></div></div>
        <div class="stats3">
          <div class="stat"><div class="k">Quãng đường</div><div class="num">${t.quang_duong_km.toFixed(1)}<small> km</small></div></div>
          <div class="stat"><div class="k">Sát xe lớn</div><div class="num">${t.so_lan_ke}<small> lần</small></div></div>
          <div class="stat"><div class="k">Mức 2–3</div><div class="num">${Math.round(gm[2] + gm[3])}<small> s</small></div></div>
        </div></div>`;
    await taoBanDo();
    const mapEl = $("ban-do");
    $("ban-do-trong").classList.toggle("hidden", ct.duong_di.length > 0);
    mapEl.classList.toggle("hidden", !ct.duong_di.length);
    if (ct.duong_di.length) {
      setTimeout(() => banDo.invalidateSize(), 50);
      const pl = L.polyline(ct.duong_di, { color: "#3E8E41", weight: 4 }).addTo(lopBanDo);
      for (const e of ct.su_kien) {
        if (e.lat == null) continue;
        const mau = e.loai === "ke_xe_lon" ? (e.muc_max >= 3 ? "#C62828" : "#E65100") : e.loai === "imu" ? "#7B1FA2" : null;
        const tieu = e.loai === "ke_xe_lon" ? ND.tieuDe(e) : ND.suKienImu[e.su_kien];
        if (mau) L.circleMarker([e.lat, e.lng], { radius: 8, color: "#fff", weight: 2, fillColor: mau, fillOpacity: 1 }).bindPopup(esc(tieu)).addTo(lopBanDo);
      }
      banDo.fitBounds(pl.getBounds(), { padding: [20, 20] });
    }
    const ke = ct.su_kien.filter((e) => e.loai === "ke_xe_lon" || e.loai === "imu");
    $("ct-su-kien").innerHTML = ke.length ? ke.map((e) => e.loai === "imu" ? `
      <div class="card event"><div class="head"><span class="pill imu">lái xe</span><span class="title">${ND.suKienImu[e.su_kien]}</span></div>
        <div class="meta">${fmtGio(e.tg)}${e.kmh != null ? ` · ${Math.round(e.kmh)} km/h` : ""}</div></div>` : `
      <div class="card event">
        <div class="head"><span class="pill lv${Math.min(e.muc_max, 3)}">mức ${e.muc_max}</span><span class="title">${esc(ND.tieuDe(e))}</span></div>
        <div class="meta">${fmtGio(e.bat_dau)} · ${Math.max(0, e.ket_thuc - e.bat_dau).toFixed(1)} s${e.kmh != null ? ` · ${Math.round(e.kmh)} km/h` : ""}</div>
        ${e.anh ? `<img src="/anh/${esc(e.anh)}" alt="Ảnh lúc cảnh báo" loading="lazy">` : ""}
        <div>${esc(ND.moTa(e))}</div>
        <div class="lesson">${esc(ND.baiHoc(e))}</div>
      </div>`).join("") : '<div class="empty">Không có lần nào.</div>';
    $("ct-su-kien").querySelectorAll("img").forEach((img) => img.addEventListener("click", () => {
      $("anh-to").querySelector("img").src = img.src; $("anh-to").classList.remove("hidden");
    }));
    const su = ct.luong.filter((r) => r.trang_thai !== "tot");
    $("ct-luong").innerHTML = su.length ? su.map((r) =>
      `<div class="su-co"><span class="t">${fmtGio(r.tg)}</span><span>${esc(ten(r.luong))}: ${esc(suCo(r))}</span></div>`).join("")
      : '<div class="empty">Không có sự cố.</div>';
  }
  $("anh-to").addEventListener("click", () => $("anh-to").classList.add("hidden"));

  ketNoi();
  const h = location.hash.slice(1);
  if (h && $("tab-" + h)) moTab("tab-" + h);
})();
