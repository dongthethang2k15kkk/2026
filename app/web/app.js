// App "Hoc tu duong": ket noi Pi qua /api/truc_tiep (SSE), ve radar, chuyen di, tinh trang module.
(() => {
  const $ = (id) => document.getElementById(id);
  let snap = null, tLast = 0, veRadar = false;

  // Phan nao cua app dung luong nao (de noi loi o dau anh huong gi)
  const DUNG_CHO = {
    vision: "radar, mức cảnh báo, ảnh khoảnh khắc nguy hiểm",
    gps: "tốc độ, bản đồ chuyến đi, nhắc cài quai khi xe chạy",
    helmet: "trạng thái mũ, còi nhắc cài quai",
    imu: "phát hiện phanh gấp, bứt tốc, đánh võng, ngã",
    output: "đèn LED gương, còi trên xe",
    nguon: "tự mở / đóng chuyến khi bật / rút chìa khoá",
  };
  const TT = {
    tot: "Hoạt động tốt", ok_false: "Module chạy nhưng báo cảm biến lỗi / chưa sẵn sàng",
    sai_hop_dong: "Gửi gói SAI hợp đồng", cham: "Gửi chậm hơn hợp đồng", mat: "Không có tín hiệu (module chưa chạy hoặc đã dừng)",
  };

  // ------------------------------------------------------------------ tab (dia chi #chuyen, #hoc, #tinh-trang mo thang tab do)
  const TIEU_DE = { "tab-radar": "Radar điểm mù", "tab-chuyen": "Chuyến đi", "tab-hoc": "Ôn tập", "tab-tinh-trang": "Tình trạng module" };
  function moTab(tab) {
    document.querySelectorAll("[data-tab]").forEach((x) => x.classList.toggle("active", x.dataset.tab === tab));
    document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.id === tab));
    $("tieu-de").textContent = TIEU_DE[tab];
    dongMenu();
    window.scrollTo(0, 0);
    if (tab === "tab-chuyen") napDanhSach();
    if (tab === "tab-hoc") Hoc.nap();
    if (tab === "tab-tinh-trang") veTinhTrang();
    history.replaceState(null, "", tab === "tab-radar" ? location.pathname : "#" + tab.slice(4));
  }
  document.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", (e) => { e.preventDefault(); moTab(b.dataset.tab); }));
  // Ngan keo sidebar tren dien thoai (nut ☰ nhu web lab)
  function dongMenu() { $("sidebar").classList.remove("open"); $("scrim").classList.remove("show"); }
  $("mo-menu").addEventListener("click", () => { $("sidebar").classList.add("open"); $("scrim").classList.add("show"); });
  $("scrim").addEventListener("click", dongMenu);

  // ------------------------------------------------------------------ ket noi truc tiep
  function ketNoi() {
    const es = new EventSource("/api/truc_tiep");
    es.onmessage = (ev) => {
      snap = JSON.parse(ev.data);
      tLast = Date.now();
      capNhat();
    };
    es.onerror = () => { daKetNoi(false); };
  }
  function daKetNoi(on) {
    $("ket-noi").className = "dot " + (on ? "on" : "off");
    $("sb-ket-noi").className = "r " + (on ? "" : "off");
    $("sb-ket-noi").textContent = on ? "Đang kết nối" : "Mất kết nối";
    if (on && snap) $("sb-chuyen").textContent = snap.chuyen ? `Đang ghi chuyến ${snap.chuyen.slice(9, 11)}:${snap.chuyen.slice(11, 13)}` : "Không ghi chuyến";
  }
  setInterval(() => {
    if (Date.now() - tLast > 2000) {
      daKetNoi(false);
      $("thong-bao").className = "banner lverr";
      $("thong-bao").textContent = "Mất kết nối tới xe (app trên Pi không trả lời). Kiểm tra Wi-Fi.";
    }
  }, 1000);

  function xeChinh(v) {
    // Xe gay muc cao nhat (co vung)
    let best = null;
    for (const x of v.xe || []) if (x.vung && (!best || x.muc > best.muc || (x.muc === best.muc && (x.nan_lai_s || 0) > (best.nan_lai_s || 0)))) best = x;
    return best;
  }

  let imuTruoc = {};
  function capNhat() {
    daKetNoi(true);
    const g = snap.goi, v = g.vision;
    const pl = g.app_phat_lai;
    $("badge-phat-lai").classList.toggle("hidden", !pl);
    $("badge-gps-gia").classList.toggle("hidden", !(pl && pl.gps_gia));

    // Hai ben
    const ok = v && v.ok && v.muc_trai !== null;
    for (const [id, muc, giu] of [["ben-trai", ok ? v.muc_trai : null, ok && v.giu_trai], ["ben-phai", ok ? v.muc_phai : null, ok && v.giu_phai]]) {
      const el = $(id);
      el.className = "side " + (muc === null ? "lverr" : "lv" + muc);
      el.querySelector(".side-num").textContent = muc === null ? "?" : muc;
      el.querySelector(".side-txt").textContent = (id === "ben-trai" ? "Trái" : "Phải") + (giu ? " (giữ)" : "");
    }
    // Thong bao
    const tb = $("thong-bao"), loi = $("radar-loi");
    if (!v) {
      tb.className = "banner lverr"; tb.textContent = "Không có tín hiệu từ camera: lỗi ở module vision (mất luồng).";
      loi.classList.remove("hidden"); loi.textContent = "Module vision không gửi gói nào. Radar không biết tình hình xung quanh, KHÔNG có nghĩa là an toàn.";
    } else if (!ok) {
      tb.className = "banner lverr"; tb.textContent = "Camera đang mất hình (vision báo ok = false). Hệ thống đang nối lại.";
      loi.classList.remove("hidden"); loi.textContent = "Camera mất hình: không biết tình hình xung quanh.";
    } else {
      loi.classList.add("hidden");
      const m = Math.max(v.muc_trai, v.muc_phai), x = xeChinh(v);
      tb.className = "banner lv" + m;
      if (m === 0) tb.textContent = "An toàn";
      else if (x) {
        const tieu = ND.tieuDe(x);
        const giay = x.nan_lai_s ? ` · ${x.nan_lai_s.toFixed(1)} s` : "";
        tb.textContent = (m === 3 ? "RẤT NGUY HIỂM: " : m === 2 ? "NGUY HIỂM: " : x.vung === "toi" ? "Chú ý: sắp tới gần " : "Chú ý: ") +
          (x.vung === "toi" ? ND.tenXe(x.lop) + (x.tau ? ` (${x.tau.toFixed(1)} s)` : "") : tieu) + (x.vung === "toi" ? "" : giay);
      } else tb.textContent = m >= 2 ? "NGUY HIỂM: xe lớn vừa khuất bên hông, đang giữ cảnh báo" : "Chú ý";
    }
    // Chip
    const gp = g.gps, h = g.helmet, o = g.output;
    chip("c-toc-do", !gp ? ["mất GPS", "bad"] : gp.ok ? [`${Math.round(gp.toc_do_kmh)} km/h`, ""] : ["chưa fix", "warn"]);
    chip("c-mu", !h ? ["mất tín hiệu", "bad"] : !h.ok ? ["không rõ", "warn"] : h.cai_quai ? ["Đã cài", "good"] : ["CHƯA CÀI", "bad"]);
    chip("c-cam", !v ? ["mất", "bad"] : v.ok ? [`${Math.round(v.fps)} fps`, "good"] : ["mất hình", "bad"]);
    chip("c-output", !o ? ["mất", "bad"] : !o.ok ? ["lỗi GPIO", "bad"] : o.coi ? [`còi: ${o.coi}`, "warn"] :
      o.chan_thieu.length === 3 ? ["chưa đấu", "mute"] : ["sẵn sàng", "good"]);
    // Su kien IMU (canh bao nhanh tren man hinh)
    const im = g.imu;
    if (im && im.ok) {
      for (const k of Object.keys(ND.suKienImu)) {
        if (im[k] && !imuTruoc[k]) flash(ND.suKienImu[k]);
        imuTruoc[k] = im[k];
      }
    }
    // Cham do tren tab tinh trang
    const xau = snap.suc_khoe.filter((s) => s.trang_thai !== "tot" && !s.luong.startsWith("app"));
    document.querySelectorAll(".loi-dot").forEach((d) => d.classList.toggle("hidden", xau.length === 0));
    if ($("tab-tinh-trang").classList.contains("active")) veTinhTrang();
    if (!veRadar) { veRadar = true; requestAnimationFrame(() => { veRadar = false; Radar.ve($("radar"), ok ? v : null); }); }
  }

  function chip(id, [txt, cls]) { const el = $(id); el.textContent = txt; el.className = "v " + (cls || ""); }
  let flashTimer = null;
  function flash(txt) {
    const el = $("su-kien-imu"); el.textContent = txt; el.classList.remove("hidden");
    clearTimeout(flashTimer); flashTimer = setTimeout(() => el.classList.add("hidden"), 2500);
  }

  // ------------------------------------------------------------------ tinh trang module
  function veTinhTrang() {
    if (!snap) return;
    const ds = snap.suc_khoe.filter((s) => !s.luong.startsWith("app") || s.trang_thai !== "mat");
    const xau = ds.filter((s) => s.trang_thai !== "tot" && !s.luong.startsWith("app"));
    const kl = $("tt-ket-luan");
    if (!xau.length) {
      kl.className = "verdict ok"; kl.innerHTML = "Mọi module đang gửi đúng hợp đồng. Nếu app hiện sai, lỗi nằm ở app.";
    } else {
      kl.className = "verdict bad";
      kl.innerHTML = "<b>Lỗi nằm ở module:</b><br>" + xau.map((s) =>
        `• <b>${s.luong}</b>${s.phu_trach ? ` (phụ trách: ${esc(s.phu_trach)})` : ""}: ${TT[s.trang_thai]}. ` +
        `Ảnh hưởng: ${DUNG_CHO[s.luong] || "luồng này"}.`).join("<br>");
    }
    $("tt-dem").textContent = `${ds.length - xau.length}/${ds.length} luồng tốt`;
    $("tt-luong").innerHTML = ds.map((s) => `
      <div class="row">
        <i class="led ${s.trang_thai}"></i>
        <div><div class="name">${s.luong} <span class="port">· cổng ${s.cong}</span></div>
          <div class="why">${TT[s.trang_thai]}${s.ly_do ? ": " + esc(s.ly_do) : ""}</div>
          <div class="dung">Dùng cho: ${DUNG_CHO[s.luong] || "phát lại"}${s.phu_trach ? " · phụ trách: " + esc(s.phu_trach) : ""}</div></div>
        <div class="rate">${s.tan_so.toFixed(1)}/${s.can_tan_so} gói/s${s.so_sai ? `<br><span class="sai">${s.so_sai} gói sai</span>` : ""}</div>
      </div>`).join("");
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
    try { ds = await (await fetch("/api/chuyen")).json(); } catch (e) { el.innerHTML = '<div class="empty">Không tải được danh sách chuyến đi.</div>'; return; }
    if (!ds.length) { el.innerHTML = '<div class="empty">Chưa có chuyến đi nào.<br>Bật xe, chạy một vòng rồi quay lại đây.</div>'; return; }
    el.innerHTML = ds.map((c) => `
      <div class="card click trip" data-id="${c.id}">
        <div class="score ${lopDiem(c.diem)}">${c.diem}</div>
        <div class="info">
          <div class="t1">${c.bat_dau ? fmtNgay(c.bat_dau) : c.id}</div>
          <div class="t2">${c.quang_duong_km.toFixed(1)} km · ${fmtPhut((c.ket_thuc || 0) - (c.bat_dau || 0))} · ${c.so_lan_ke} lần kè xe lớn</div>
          <div class="tags">${c.dang_chay ? '<span class="tag live">đang ghi</span>' : ""}${c.phat_lai ? '<span class="tag warn">phát lại</span>' : ""}${c.gps_gia ? '<span class="tag warn">GPS giả lập</span>' : ""}${c.so_muc3 ? `<span class="tag">${c.so_muc3} lần mức 3</span>` : ""}${c.so_su_kien_imu ? `<span class="tag">${c.so_su_kien_imu} sự kiện lái</span>` : ""}${!c.co_gps ? '<span class="tag">không có GPS</span>' : ""}</div>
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
      banDo = L.map("ban-do", { zoomControl: true, attributionControl: true });
      L.tileLayer(offline ? "/ban_do/{z}/{x}/{y}.png" : "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        { maxZoom: 18, attribution: "© OpenStreetMap" }).addTo(banDo);
    }
    if (lopBanDo) lopBanDo.remove();
    lopBanDo = L.layerGroup().addTo(banDo);
  }

  async function moChuyen(id) {
    $("ds-chuyen").classList.add("hidden");
    $("ct-chuyen").classList.remove("hidden");
    const ct = await (await fetch(`/api/chuyen/${id}`)).json();
    const t = ct.tom_tat, gm = t.giay_muc || [0, 0, 0, 0];
    $("ct-tom-tat").innerHTML = `
      <div class="card"><div class="trip"><div class="score ${lopDiem(t.diem)}">${t.diem}</div>
        <div class="info"><div class="t1">Chuyến ${t.bat_dau ? fmtNgay(t.bat_dau) : id}</div>
        <div class="t2">Điểm an toàn (thử nghiệm): trừ theo số lần kè xe lớn, mức 3, phanh gấp / ngã, thời gian ở mức 2+</div>
        <div class="tags">${t.phat_lai ? '<span class="tag warn">dữ liệu phát lại</span>' : ""}${t.gps_gia ? '<span class="tag warn">GPS giả lập</span>' : ""}</div></div></div>
        <div class="stats3">
          <div class="stat"><div class="k">Quãng đường</div><div class="v">${t.quang_duong_km.toFixed(1)} km</div></div>
          <div class="stat"><div class="k">Kè xe lớn</div><div class="v">${t.so_lan_ke} lần</div></div>
          <div class="stat"><div class="k">Ở mức 2–3</div><div class="v">${fmtPhut(gm[2] + gm[3])}</div></div>
        </div></div>`;
    await taoBanDo();
    const mapEl = $("ban-do");
    $("ban-do-trong").classList.toggle("hidden", ct.duong_di.length > 0);
    if (ct.duong_di.length) {
      mapEl.classList.remove("hidden");
      setTimeout(() => banDo.invalidateSize(), 50);
      const pl = L.polyline(ct.duong_di, { color: "#58a6ff", weight: 4 }).addTo(lopBanDo);
      for (const e of ct.su_kien) {
        if (e.lat == null) continue;
        const mau = e.loai === "ke_xe_lon" ? (e.muc_max >= 3 ? "#f85149" : "#f0883e") : e.loai === "imu" ? "#a371f7" : "#8b949e";
        const ten = e.loai === "ke_xe_lon" ? ND.tieuDe(e) : e.loai === "imu" ? ND.suKienImu[e.su_kien] : "";
        if (ten) L.circleMarker([e.lat, e.lng], { radius: 9, color: "#fff", weight: 2, fillColor: mau, fillOpacity: 1 }).bindPopup(esc(ten)).addTo(lopBanDo);
      }
      banDo.fitBounds(pl.getBounds(), { padding: [20, 20] });
    } else {
      mapEl.classList.add("hidden");
    }
    // The su kien
    const ke = ct.su_kien.filter((e) => e.loai === "ke_xe_lon" || e.loai === "imu");
    $("ct-su-kien").innerHTML = ke.length ? ke.map((e) => e.loai === "imu" ? `
      <div class="card event"><div class="head"><span class="lvpill lvi">lái xe</span><span class="title">${ND.suKienImu[e.su_kien]}</span></div>
        <div class="meta">${fmtGio(e.tg)}${e.kmh != null ? ` · ${Math.round(e.kmh)} km/h` : ""}</div></div>` : `
      <div class="card event">
        <div class="head"><span class="lvpill lv${Math.min(e.muc_max, 3)}">mức ${e.muc_max}</span><span class="title">${esc(ND.tieuDe(e))}</span></div>
        <div class="meta">${fmtGio(e.bat_dau)} · ${Math.max(0, e.ket_thuc - e.bat_dau).toFixed(1)} s cảnh báo${e.kmh != null ? ` · ${Math.round(e.kmh)} km/h` : ""}</div>
        ${e.anh ? `<img src="/anh/${esc(e.anh)}" alt="Ảnh lúc cảnh báo" loading="lazy">` : ""}
        <div>${esc(ND.moTa(e))}</div>
        <div class="lesson">${esc(ND.baiHoc(e))}</div>
      </div>`).join("") : '<div class="empty">Chuyến này không có lần kè xe lớn nào. Tốt lắm!</div>';
    $("ct-su-kien").querySelectorAll("img").forEach((img) => img.addEventListener("click", () => {
      $("anh-to").querySelector("img").src = img.src; $("anh-to").classList.remove("hidden");
    }));
    // Module loi trong chuyen
    const loi = ct.luong.filter((r) => r.trang_thai !== "tot");
    $("ct-luong").innerHTML = loi.length ? loi.map((r) =>
      `<div class="card">${fmtGio(r.tg)} · <b>${r.luong}</b>: ${TT[r.trang_thai] || r.trang_thai}${r.ly_do ? ` <span class="why">(${esc(r.ly_do)})</span>` : ""}</div>`).join("")
      : '<div class="empty">Mọi module chạy tốt suốt chuyến.</div>';
  }
  $("anh-to").addEventListener("click", () => $("anh-to").classList.add("hidden"));

  ketNoi();
  const h = location.hash.slice(1);
  if (h && $("tab-" + h)) moTab("tab-" + h);
})();
