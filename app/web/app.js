// App "Hoc tu duong": dang nhap, menu theo vai tro, radar, chuyen di, thiet bi, thong bao.
// Server kiem quyen o tung API; an / hien menu o day chi de giao dien gon.
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const fmtNgay = (t) => new Date(t * 1000).toLocaleString("vi-VN", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit" });
const fmtGio = (t) => new Date(t * 1000).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
const fmtPhut = (s) => s >= 60 ? `${Math.floor(s / 60)} phút` : `${Math.round(s)} giây`;
const truoc = (s) => s < 60 ? "vừa xong" : s < 3600 ? `${Math.round(s / 60)} phút trước` : s < 86400 ? `${Math.round(s / 3600)} giờ trước` : fmtNgay(Date.now() / 1000 - s);
const chuDau = (ten) => (ten || "?").trim().split(/\s+/).pop()[0].toUpperCase();

// Goi API: POST luon kem header X-HTD (server chan yeu cau thieu header nay: chong gia mao tu trang khac)
async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json", "X-HTD": "1" }, body: JSON.stringify(body) });
  if (r.status === 401) { App.dangXuatCucBo(); throw new Error("Chưa đăng nhập"); }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.loi || `Lỗi ${r.status}`);
  return j;
}
let toastTimer = null;
function toast(msg) {
  const t = $("toast"); t.textContent = msg; t.classList.remove("hidden");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.add("hidden"), 2800);
}

const App = (() => {
  let toi = null, snap = null, tLast = 0, es = null, veRadar = false, tabHienTai = null, pollTb = null;

  // ------------------------------------------------------------------ menu theo vai tro
  const IC = {
    radar: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><path d="M12 12l6-6"/>',
    chuyen: '<path d="M5 19c3-1 3-6 7-7s4-6 7-7"/><circle cx="5" cy="19" r="2"/><circle cx="19" cy="5" r="2"/>',
    hoc: '<path d="M3 8l9-4 9 4-9 4z"/><path d="M7 10v5c0 1.5 2.5 3 5 3s5-1.5 5-3v-5"/>',
    thiet_bi: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
    tai_khoan: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4-6 8-6s7 2 8 6"/>',
    tong_quan: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    canh_bao: '<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18h.01"/>',
    nguoi_dung: '<circle cx="9" cy="8" r="3.5"/><path d="M2 20c.8-3.5 3.5-5 7-5s6.2 1.5 7 5"/><circle cx="17" cy="9" r="2.5"/><path d="M17 14c2.5 0 4.3 1.3 5 4"/>',
  };
  const MENU = {
    hoc_sinh: [["Trên xe", [["tab-radar", "Radar", "radar"], ["tab-thiet-bi", "Thiết bị", "thiet_bi"]]],
               ["Học từ đường", [["tab-chuyen", "Chuyến đi", "chuyen"], ["tab-hoc", "Ôn tập", "hoc"]]],
               ["Cá nhân", [["tab-tai-khoan", "Tài khoản", "tai_khoan"]]]],
    phu_huynh: [["Con của tôi", [["tab-ph-tong-quan", "Tổng quan", "tong_quan"], ["tab-chuyen", "Hành trình", "chuyen"],
                                  ["tab-ph-canh-bao", "Cảnh báo", "canh_bao"], ["tab-ph-hoc-tap", "Học tập", "hoc"]]],
                ["Cá nhân", [["tab-tai-khoan", "Tài khoản", "tai_khoan"]]]],
    quan_tri: [["Hệ thống", [["tab-thiet-bi", "Thiết bị", "thiet_bi"], ["tab-qt-nguoi-dung", "Người dùng", "nguoi_dung"]]],
               ["Cá nhân", [["tab-tai-khoan", "Tài khoản", "tai_khoan"]]]],
  };
  const TEN_VAI_TRO = { hoc_sinh: "Học sinh", phu_huynh: "Phụ huynh", quan_tri: "Quản trị" };
  const BO_KHI_KHONG_CO_KIT = ["tab-radar", "tab-thiet-bi", "tab-chuyen"];  // hoc sinh chua gan kit
  const svg = (k) => `<svg viewBox="0 0 24 24">${IC[k]}</svg>`;

  function dungMenu() {
    let nhom = MENU[toi.nguoi.vai_tro];
    if (toi.nguoi.vai_tro === "hoc_sinh" && !toi.chu_kit)
      nhom = nhom.map(([t, ds]) => [t, ds.filter(([tab]) => !BO_KHI_KHONG_CO_KIT.includes(tab))]).filter(([, ds]) => ds.length);
    $("sb-nav").innerHTML = nhom.map(([t, ds]) => `<div class="sb-sec">${t}</div>` +
      ds.map(([tab, ten, ic]) => `<a class="sb-item" data-tab="${tab}">${svg(ic)}${ten}</a>`).join("")).join("");
    $("bottom").innerHTML = nhom.flatMap(([, ds]) => ds).map(([tab, ten, ic]) =>
      `<a data-tab="${tab}">${svg(ic)}<span>${ten}</span>${tab === "tab-thiet-bi" ? '<i class="loi-dot hidden"></i>' : ""}</a>`).join("");
    document.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", (e) => { e.preventDefault(); moTab(b.dataset.tab); }));
    return nhom.flatMap(([, ds]) => ds);
  }

  const TIEU_DE = { "tab-radar": "Radar", "tab-chuyen": "Chuyến đi", "tab-hoc": "Ôn tập", "tab-thiet-bi": "Thiết bị",
    "tab-tai-khoan": "Tài khoản", "tab-ph-tong-quan": "Tổng quan", "tab-ph-canh-bao": "Cảnh báo", "tab-ph-hoc-tap": "Học tập",
    "tab-qt-nguoi-dung": "Người dùng", "tab-thong-bao": "Thông báo" };
  function moTab(tab) {
    if (!$(tab)) return;
    tabHienTai = tab;
    document.querySelectorAll("[data-tab]").forEach((x) => x.classList.toggle("active", x.dataset.tab === tab));
    document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.id === tab));
    $("tieu-de").textContent = toi.nguoi.vai_tro === "phu_huynh" && tab === "tab-chuyen" ? "Hành trình" : TIEU_DE[tab];
    dongMenu();
    window.scrollTo(0, 0);
    const nap = {
      "tab-chuyen": () => Chuyen.danhSach(), "tab-hoc": () => Hoc.nap(), "tab-thiet-bi": () => ThietBi.ve(),
      "tab-tai-khoan": () => TaiKhoanUI.ve(toi), "tab-ph-tong-quan": () => PH.tongQuan(), "tab-ph-canh-bao": () => PH.canhBao(),
      "tab-ph-hoc-tap": () => PH.hocTap(), "tab-qt-nguoi-dung": () => QuanTri.ve(), "tab-thong-bao": () => thongBao(),
    }[tab];
    if (nap) nap();
    PH.dungTrucTiep(tab === "tab-ph-tong-quan");
    history.replaceState(null, "", "#" + tab.slice(4));
  }
  function dongMenu() { $("sidebar").classList.remove("open"); $("scrim").classList.remove("show"); }
  $("mo-menu").addEventListener("click", () => { $("sidebar").classList.add("open"); $("scrim").classList.add("show"); });
  $("scrim").addEventListener("click", dongMenu);
  $("mo-thong-bao").addEventListener("click", () => moTab("tab-thong-bao"));
  window.addEventListener("scroll", () => $("topbar").classList.toggle("scrolled", window.scrollY > 4), { passive: true });

  // ------------------------------------------------------------------ dang nhap / dang xuat
  $("f-dang-nhap").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = new FormData(e.target);
    $("dn-loi").textContent = "";
    try {
      await api("/api/dang_nhap", { ten: f.get("ten").trim().toLowerCase(), mat_khau: f.get("mat_khau") });
      e.target.reset();
      batDau();
    } catch (err) { $("dn-loi").textContent = err.message; }
  });
  $("dang-xuat").addEventListener("click", async () => { try { await api("/api/dang_xuat", {}); } catch (e) { /* van dang xuat */ } dangXuatCucBo(); });
  function dangXuatCucBo() {
    toi = null;
    if (es) { es.close(); es = null; }
    clearInterval(pollTb);
    PH.dungTrucTiep(false);
    ThietBi.dung();
    $("khung").classList.add("hidden");
    $("man-dang-nhap").classList.remove("hidden");
  }

  async function capNhatToi() {
    toi = await api("/api/toi");
    const n = toi.chua_doc;
    $("so-thong-bao").textContent = n > 9 ? "9+" : n;
    $("so-thong-bao").classList.toggle("hidden", !n);
    $("badge-chia-se").classList.toggle("hidden", !toi.dang_chia_se_vi_tri);
    if (toi.dang_chia_se_vi_tri) $("badge-chia-se").title = "Đang chia sẻ vị trí với " + toi.nguoi_xem.q_vi_tri.join(", ");
    return toi;
  }

  async function batDau() {
    try { await capNhatToi(); } catch (e) { dangXuatCucBo(); return; }
    $("man-dang-nhap").classList.add("hidden");
    $("khung").classList.remove("hidden");
    const u = toi.nguoi;
    $("sb-avatar").textContent = chuDau(u.ho_ten);
    $("mo-menu").firstChild.textContent = chuDau(u.ho_ten);
    $("sb-ten").textContent = u.ho_ten;
    $("sb-vai-tro").textContent = TEN_VAI_TRO[u.vai_tro] + (toi.chu_kit ? ` · xe ${toi.kit}` : "");
    const ds = dungMenu();
    if (toi.chu_kit) ketNoi(); else daKetNoi(null);
    clearInterval(pollTb);
    pollTb = setInterval(() => capNhatToi().catch(() => {}), 10000);
    const h = "tab-" + location.hash.slice(1);
    moTab(ds.some(([t]) => t === h) || h === "tab-thong-bao" ? h : ds[0][0]);
  }

  // ------------------------------------------------------------------ thong bao
  const IC_TB = { lien_ket: ["xanh", IC.nguoi_dung], quyen: ["", '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 018 0v3"/>'],
    canh_bao: ["do", IC.canh_bao] };
  async function thongBao() {
    const ds = await api("/api/thong_bao");
    $("tb-ds").innerHTML = ds.length ? ds.map((t) => {
      const [cls, ic] = IC_TB[t.loai] || ["", IC.tai_khoan];
      return `<div class="item${t.da_doc ? "" : " moi"}"><div class="ico-tron ${cls}"><svg viewBox="0 0 24 24">${ic}</svg></div>
        <div class="who"><div>${esc(t.noi_dung)}</div><div class="s">${truoc(Date.now() / 1000 - t.tg)}</div></div></div>`;
    }).join("") : '<div class="empty">Chưa có thông báo.</div>';
    if (ds.some((t) => !t.da_doc)) { await api("/api/thong_bao/da_doc", {}); capNhatToi().catch(() => {}); }
  }

  // ------------------------------------------------------------------ truc tiep (hoc sinh chu xe)
  function ketNoi() {
    if (es) es.close();
    es = new EventSource("/api/truc_tiep");
    es.onmessage = (ev) => { snap = JSON.parse(ev.data); tLast = Date.now(); capNhatTrucTiep(); };
    es.onerror = () => daKetNoi(false);
  }
  function daKetNoi(on) {
    $("ket-noi").className = "dot " + (on ? "on" : "off");
    $("sb-ket-noi").className = "r" + (on === false ? " off" : "");
    $("sb-ket-noi").textContent = on === null ? "" : on ? "Xe đang kết nối" : "Mất kết nối tới xe";
  }
  setInterval(() => {
    if (toi && toi.chu_kit && Date.now() - tLast > 2000) {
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
  let imuTruoc = {}, flashTimer = null;
  function capNhatTrucTiep() {
    daKetNoi(true);
    const g = snap.goi, v = g.vision;
    $("badge-phat-lai").classList.toggle("hidden", !g.app_phat_lai);
    const ok = v && v.ok && v.muc_trai !== null;
    for (const [id, muc, giu] of [["ben-trai", ok ? v.muc_trai : null, ok && v.giu_trai], ["ben-phai", ok ? v.muc_phai : null, ok && v.giu_phai]]) {
      const el = $(id);
      el.className = "side " + (muc === null ? "lverr" : "lv" + muc);
      el.querySelector(".side-num").textContent = muc === null ? "?" : muc;
      el.querySelector(".side-txt").textContent = (id === "ben-trai" ? "Trái" : "Phải") + (giu ? " ·" : "");
    }
    const tb = $("thong-bao"), loi = $("radar-loi");
    if (!ok) {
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
    if (im && im.ok) for (const k of Object.keys(ND.suKienImu)) {
      if (im[k] && !imuTruoc[k]) {
        const el = $("su-kien-imu"); el.textContent = ND.suKienImu[k]; el.classList.remove("hidden");
        clearTimeout(flashTimer); flashTimer = setTimeout(() => el.classList.add("hidden"), 2500);
      }
      imuTruoc[k] = im[k];
    }
    ThietBi.capNhat(snap.suc_khoe);
    if (!veRadar && tabHienTai === "tab-radar") { veRadar = true; requestAnimationFrame(() => { veRadar = false; Radar.ve($("radar"), ok ? v : null); }); }
  }
  function chip(id, [txt, cls]) { const el = $(id); el.textContent = txt; el.className = "v " + (cls || ""); }

  $("anh-to").addEventListener("click", () => $("anh-to").classList.add("hidden"));
  window.addEventListener("load", batDau);
  return { dangXuatCucBo, moTab, capNhatToi, toi: () => toi };
})();

// ==================================================================== THIET BI (danh ba kieu Messenger)
const ThietBi = (() => {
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
  let sk = null, poll = null;
  const moRong = new Set();

  function loiChinh(s) {
    if (s.trang_thai === "mat") return s.tuoi_s == null ? "Chưa thấy từ lúc bật" : `Mất tín hiệu · ${truoc(s.tuoi_s)}`;
    if (s.trang_thai === "ok_false") return LOI_CAM_BIEN[s.luong] || "Báo lỗi cảm biến";
    if (s.trang_thai === "sai_hop_dong") return "Gửi sai dữ liệu";
    return `Gửi chậm · ${s.tan_so.toFixed(1)}/${s.can_tan_so} lần/giây`;
  }
  // Dong phu: loi + phan nao cua module phai sua (quytac.md muc 5a)
  const PHAN = { cam_bien: "phần cảm biến", gui_goi: "phần gửi gói" };
  function dongPhu(s) {
    if (s.trang_thai === "tot") return [`Đang hoạt động · ${Math.round(s.tan_so)} lần/giây`, ""];
    return [`${loiChinh(s)} · ${PHAN[s.phan_loi]}`, "bad"];
  }
  const suCo = (r) => ({ mat: "mất tín hiệu", sai_hop_dong: "gửi sai dữ liệu", cham: "gửi chậm" }[r.trang_thai] ||
    (LOI_CAM_BIEN[r.luong] || "báo lỗi cảm biến").toLowerCase());
  const mauDot = (t) => t === "tot" ? "on" : t === "mat" ? "off" : "warn";

  function capNhat(ds) {
    sk = ds;
    const xau = ds.filter((s) => s.trang_thai !== "tot" && !s.luong.startsWith("app"));
    document.querySelectorAll(".loi-dot").forEach((d) => d.classList.toggle("hidden", xau.length === 0));
    if ($("tab-thiet-bi").classList.contains("active")) veDanhBa();
  }
  function veDanhBa() {
    if (!sk) return;
    const ds = sk.filter((s) => s.luong !== "app_phat_lai" || s.trang_thai !== "mat");
    const thuTu = { tot: 2, cham: 1, ok_false: 1, sai_hop_dong: 0, mat: 0 };
    ds.sort((a, b) => thuTu[a.trang_thai] - thuTu[b.trang_thai] || ten(a.luong).localeCompare(ten(b.luong)));
    const chay = ds.filter((s) => s.trang_thai === "tot").length;
    const loi = ds.filter((s) => s.trang_thai === "ok_false" || s.trang_thai === "cham").length;
    $("tt-tom-tat").textContent = `${chay}/${ds.length} đang chạy`;
    $("tt-chu-thich").innerHTML = `<span><i style="background:#31A24C"></i>Đang chạy <b>${chay}</b></span>` +
      `<span><i style="background:#F59E0B"></i>Báo lỗi <b>${loi}</b></span><span><i style="background:#BDBDBD"></i>Mất <b>${ds.length - chay - loi}</b></span>`;
    $("tt-luong").innerHTML = ds.map((s) => {
      const [phu, cls] = dongPhu(s), mo = moRong.has(s.luong);
      return `<div class="contact${mo ? " mo" : ""}" data-l="${s.luong}">
          <div class="avatar"><svg viewBox="0 0 24 24">${ICON[s.luong] || ""}</svg><span class="dot ${mauDot(s.trang_thai)}"></span></div>
          <div class="who"><div class="n">${esc(ten(s.luong))}</div><div class="s ${cls}">${esc(phu)}</div></div>
          <svg class="chev" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6"/></svg></div>` + (mo ? `<div class="more">
          ${ANH_HUONG[s.luong] ? `<div>Dùng cho ${ANH_HUONG[s.luong]}</div>` : ""}
          ${s.phan_loi ? `<div>Sửa ở module <b>${s.module}</b>, ${s.phan_loi === "cam_bien" ? "phần cảm biến (dây nối, đọc cảm biến)" : "phần gửi gói (chương trình chưa chạy, đã dừng hoặc gửi sai)"}</div>` : ""}
          <div class="mono">${s.luong} · cổng ${s.cong} · ${s.tan_so.toFixed(1)}/${s.can_tan_so} gói/s${s.so_sai ? ` · ${s.so_sai} gói sai` : ""}</div>
          ${s.ly_do ? `<div class="mono">${esc(s.ly_do)}</div>` : ""}</div>` : "");
    }).join("");
  }
  $("tt-luong").addEventListener("click", (e) => {
    const c = e.target.closest(".contact");
    if (!c) return;
    moRong.has(c.dataset.l) ? moRong.delete(c.dataset.l) : moRong.add(c.dataset.l);
    veDanhBa();
  });
  function ve() {
    veDanhBa();
    // Quan tri khong co luong truc tiep (khong duoc xem vi tri): hoi /api/suc_khoe moi 2 s khi dang mo trang
    const u = App.toi();
    clearInterval(poll);
    if (u && !u.chu_kit) {
      const lay = () => $("tab-thiet-bi").classList.contains("active") ? api("/api/suc_khoe").then(capNhat).catch(() => {}) : clearInterval(poll);
      lay(); poll = setInterval(lay, 2000);
    }
  }
  return { capNhat, ve, ten, suCo, dung: () => clearInterval(poll) };
})();

// ==================================================================== CHUYEN DI (hoc sinh; phu huynh co quyen lich su)
const Chuyen = (() => {
  const lopDiem = (d) => d >= 80 ? "" : d >= 50 ? "mid" : "low";
  const hsQ = () => App.toi().nguoi.vai_tro === "phu_huynh" ? `?hs=${PH.conDangXem()}` : "";

  async function danhSach() {
    $("ct-chuyen").classList.add("hidden");
    const el = $("ds-chuyen");
    el.classList.remove("hidden");
    const la_ph = App.toi().nguoi.vai_tro === "phu_huynh";
    if (la_ph) await PH.napCon();
    $("chuyen-mo-ta").textContent = la_ph ? PH.moTaCon("q_lich_su") : "Đường đi và những lần đi sát xe lớn.";
    if (la_ph && !PH.coQuyen("q_lich_su")) { el.innerHTML = `<div class="empty">${esc(PH.moTaCon("q_lich_su"))}</div>`; return; }
    let ds;
    try { ds = await api("/api/chuyen" + hsQ()); } catch (e) { el.innerHTML = `<div class="empty">${esc(e.message)}</div>`; return; }
    if (!ds.length) { el.innerHTML = '<div class="empty">Chưa có chuyến nào.</div>'; return; }
    el.innerHTML = ds.map((c) => `
      <div class="card press trip" data-id="${c.id}">
        <div class="score ${lopDiem(c.diem)}">${c.diem}</div>
        <div class="info">
          <div class="t1">${fmtNgay(c.bat_dau)}</div>
          <div class="t2">${c.quang_duong_km.toFixed(1)} km · ${fmtPhut((c.ket_thuc || 0) - (c.bat_dau || 0))} · ${c.so_lan_ke} lần sát xe lớn</div>
          <div class="tags">${c.dang_chay ? '<span class="tag live">đang đi</span>' : ""}${c.phat_lai ? '<span class="tag warn">phát lại</span>' : ""}${c.gps_gia ? '<span class="tag warn">GPS giả lập</span>' : ""}${!c.co_gps ? '<span class="tag">không có GPS</span>' : ""}</div>
        </div>
      </div>`).join("");
    el.querySelectorAll(".trip").forEach((t) => t.addEventListener("click", () => mo(t.dataset.id)));
  }
  $("ve-ds").addEventListener("click", danhSach);

  let banDo = null, lop = null;
  function taoBanDo() {
    if (!banDo) {
      banDo = L.map("ban-do", { zoomControl: false });
      lopNen().addTo(banDo);
    }
    if (lop) lop.remove();
    lop = L.layerGroup().addTo(banDo);
  }

  async function mo(id) {
    $("ds-chuyen").classList.add("hidden");
    $("ct-chuyen").classList.remove("hidden");
    window.scrollTo(0, 0);
    const ct = await api(`/api/chuyen/${id}` + hsQ());
    const t = ct.tom_tat, gm = t.giay_muc || [0, 0, 0, 0];
    const la_ph = App.toi().nguoi.vai_tro === "phu_huynh";
    $("ct-tom-tat").innerHTML = `
      <div class="card"><div class="trip"><div class="score ${lopDiem(t.diem)}">${t.diem}</div>
        <div class="info"><div class="t1">${fmtNgay(t.bat_dau)}</div><div class="t2">Điểm an toàn (thử nghiệm)</div>
        <div class="tags">${t.phat_lai ? '<span class="tag warn">phát lại</span>' : ""}${t.gps_gia ? '<span class="tag warn">GPS giả lập</span>' : ""}</div></div></div>
        <div class="stats3">
          <div class="stat"><div class="k">Quãng đường</div><div class="num">${t.quang_duong_km.toFixed(1)}<small> km</small></div></div>
          <div class="stat"><div class="k">Sát xe lớn</div><div class="num">${t.so_lan_ke}<small> lần</small></div></div>
          <div class="stat"><div class="k">Thời gian</div><div class="num">${Math.round(((t.ket_thuc || 0) - t.bat_dau) / 60)}<small> phút</small></div></div>
        </div></div>`;
    taoBanDo();
    $("ban-do-trong").classList.toggle("hidden", ct.duong_di.length > 0);
    $("ban-do").classList.toggle("hidden", !ct.duong_di.length);
    if (ct.duong_di.length) {
      setTimeout(() => banDo.invalidateSize(), 50);
      const pl = L.polyline(ct.duong_di, { color: "#3E8E41", weight: 4 }).addTo(lop);
      for (const e of ct.su_kien) {
        if (e.lat == null) continue;
        const mau = e.loai === "ke_xe_lon" ? (e.muc_max >= 3 ? "#C62828" : "#E65100") : e.loai === "imu" ? "#7B1FA2" : null;
        if (mau) L.circleMarker([e.lat, e.lng], { radius: 8, color: "#fff", weight: 2, fillColor: mau, fillOpacity: 1 })
          .bindPopup(esc(e.loai === "ke_xe_lon" ? ND.tieuDe(e) : ND.suKienImu[e.su_kien])).addTo(lop);
      }
      banDo.fitBounds(pl.getBounds(), { padding: [20, 20] });
    }
    // Phu huynh khong co quyen canh bao: server khong gui su kien -> an ca khoi
    const coSuKien = !la_ph || PH.coQuyen("q_canh_bao");
    $("ct-khoi-su-kien").classList.toggle("hidden", !coSuKien);
    $("ct-khoi-su-co").classList.toggle("hidden", la_ph);
    const ke = ct.su_kien.filter((e) => e.loai === "ke_xe_lon" || e.loai === "imu");
    $("ct-su-kien").innerHTML = ke.length ? ke.map(theSuKien).join("") : '<div class="empty">Không có lần nào.</div>';
    ganAnh($("ct-su-kien"));
    const su = ct.luong.filter((r) => r.trang_thai !== "tot");
    $("ct-luong").innerHTML = su.length ? su.map((r) =>
      `<div class="su-co"><span class="t">${fmtGio(r.tg)}</span><span>${esc(ThietBi.ten(r.luong))}: ${esc(ThietBi.suCo(r))}${r.phan ? ` · ${r.phan === "cam_bien" ? "phần cảm biến" : "phần gửi gói"}` : ""}</span></div>`).join("")
      : '<div class="empty">Không có sự cố.</div>';
  }
  return { danhSach };
})();

// Dung chung: the su kien, anh phong to, nen ban do
function theSuKien(e) {
  if (e.loai === "imu") return `
    <div class="card event"><div class="head"><span class="pill imu">lái xe</span><span class="title">${ND.suKienImu[e.su_kien]}</span></div>
      <div class="meta">${fmtNgay(e.tg)}${e.kmh != null ? ` · ${Math.round(e.kmh)} km/h` : ""}</div></div>`;
  return `
    <div class="card event">
      <div class="head"><span class="pill lv${Math.min(e.muc_max, 3)}">mức ${e.muc_max}</span><span class="title">${esc(ND.tieuDe(e))}</span></div>
      <div class="meta">${fmtNgay(e.bat_dau)} · ${Math.max(0, (e.ket_thuc || e.bat_dau) - e.bat_dau).toFixed(1)} s${e.kmh != null ? ` · ${Math.round(e.kmh)} km/h` : ""}</div>
      ${e.anh ? `<img src="/anh/${esc(e.anh)}" alt="Ảnh lúc cảnh báo" loading="lazy">` : ""}
      <div>${esc(ND.moTa(e))}</div>
      <div class="lesson">${esc(ND.baiHoc(e))}</div>
    </div>`;
}
function ganAnh(el) {
  el.querySelectorAll("img").forEach((img) => img.addEventListener("click", () => {
    $("anh-to").querySelector("img").src = img.src; $("anh-to").classList.remove("hidden");
  }));
}
function lopNen() {
  // Nen ban do lay qua Pi: Pi tai tu OpenStreetMap va luu lai (data/ban_do), dien thoai khong can Internet
  return L.tileLayer("/ban_do/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap" });
}
