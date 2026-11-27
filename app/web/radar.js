// Radar nhin tu tren xuong: ve tu goi vision (vision/README.md muc "Dau ra").
// Toa do: xe may o goc (0,0), x sang phai (m), z huong truoc (m). Vi tri met la THU LUONG (chua hieu chuan).
const Radar = (() => {
  // Kich thuoc vung mu: giong config/params.ini (0.1 muc 3.6)
  const Z = { p_s_min: -3, p_g_max: 3.5, t_trim: 1.5, t_g_max: 1.8, s_s_min: -9, s_margin: 0.5, moto_half: 0.4 };
  const MAU = ["#2ea043", "#d29922", "#f0883e", "#f85149"];
  const X_HALF = 6.5, Z_MIN = -4, Z_MAX = 18;

  function veKhung(ctx, toPx, x0, x1, z0, z1, fill, stroke, dash) {
    const a = toPx(Math.min(x0, x1), Math.max(z0, z1)), b = toPx(Math.max(x0, x1), Math.min(z0, z1));
    ctx.save();
    if (fill) { ctx.fillStyle = fill; ctx.fillRect(a[0], a[1], b[0] - a[0], b[1] - a[1]); }
    if (stroke) {
      ctx.strokeStyle = stroke; ctx.lineWidth = 2; if (dash) ctx.setLineDash([6, 5]);
      ctx.strokeRect(a[0], a[1], b[0] - a[0], b[1] - a[1]);
    }
    ctx.restore();
    return [a, b];
  }

  function chu(ctx, txt, x, y, mau, co) {
    ctx.save();
    ctx.font = `600 ${co || 13}px system-ui, sans-serif`;
    ctx.fillStyle = mau || "#e6edf3";
    ctx.textAlign = "center";
    ctx.fillText(txt, x, y);
    ctx.restore();
  }

  function ve(canvas, v) {
    const dpr = window.devicePixelRatio || 1;
    const W = canvas.clientWidth, H = canvas.clientHeight;
    if (canvas.width !== Math.round(W * dpr) || canvas.height !== Math.round(H * dpr)) {
      canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const s = Math.min(W / (2 * X_HALF), H / (Z_MAX - Z_MIN));
    const cx = W / 2, cy = H - (0 - Z_MIN) * s;
    const toPx = (x, z) => [cx + x * s, cy - z * s];

    // Mat duong: vach 5 m, lan duong
    ctx.strokeStyle = "#2d3540"; ctx.lineWidth = 1;
    for (let z = 0; z <= Z_MAX; z += 5) {
      const [, y] = toPx(0, z);
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
      chu(ctx, `${z} m`, 22, y - 4, "#6e7681", 11);
    }
    ctx.setLineDash([10, 10]);
    for (const x of [-1.75, 1.75]) {
      const [px] = toPx(x, 0);
      ctx.beginPath(); ctx.moveTo(px, 0); ctx.lineTo(px, H); ctx.stroke();
    }
    ctx.setLineDash([]);

    const xe = (v && v.xe) || [];
    // Vung mu cua xe lon co vi tri (ve truoc de than xe de len)
    for (const x of xe) {
      if (!x.lon || x.x_m === null) continue;
      const L = x.dai_m, Wd = x.rong_m, zr = x.z_m, xl = x.x_m - Wd / 2, xr = x.x_m + Wd / 2;
      const vung = [
        ["P", xr, xr + Z.p_g_max, zr + Z.p_s_min, zr + L, "rgba(248,81,73,.22)"],
        ["T", xl - Z.t_g_max, xl, zr, zr + L - Z.t_trim, "rgba(240,136,62,.22)"],
        ["S", xl - Z.s_margin, xr + Z.s_margin, zr + Z.s_s_min, zr, "rgba(210,153,34,.20)"],
      ];
      for (const [ten, x0, x1, z0, z1, mau] of vung) {
        const trong = x.vung === ten || (ten === "P" && x.vung === "P0");
        veKhung(ctx, toPx, x0, x1, z0, z1, trong ? mau.replace(/,\.2\d?\)/, ",.55)") : mau, trong ? "#ffffff" : null);
      }
    }
    // Than xe co vi tri
    for (const x of xe) {
      if (x.x_m === null) continue;
      const mau = MAU[Math.max(0, Math.min(3, x.muc))];
      const [a, b] = veKhung(ctx, toPx, x.x_m - x.rong_m / 2, x.x_m + x.rong_m / 2, x.z_m, x.z_m + x.dai_m,
        x.lon ? "#8b949e" : "#484f58", x.muc > 0 ? mau : "#c9d1d9");
      const giua = (a[0] + b[0]) / 2;
      chu(ctx, `${ND.tenXe(x.lop)} ${x.z_m.toFixed(0)} m`, giua, b[1] + 15, "#c9d1d9", 12);
      if (x.tau !== null && x.tau < 5) chu(ctx, `chạm sau ${x.tau.toFixed(1)} s`, giua, a[1] - 6, x.tau < 3 ? "#f2cc60" : "#8b949e", 12);
    }
    // Xe lon khong co vi tri met: sat ben hong (cham mep anh) hoac sat duoi ngay truoc mat
    const ben_hong = { trai: null, phai: null };
    for (const x of xe) {
      if (x.x_m !== null || !x.vung) continue;
      if (x.vung === "hong" && (x.ben === "trai" || x.ben === "phai")) ben_hong[x.ben] = x;
      if (x.vung === "S") {
        const [a, b] = veKhung(ctx, toPx, -1.25, 1.25, 1.2, 11, "#8b949e", MAU[x.muc]);
        chu(ctx, `${ND.tenXe(x.lop)} sát trước mặt`, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, "#0d1117", 13);
      }
    }
    for (const ben of ["trai", "phai"]) {
      const dau = ben === "trai" ? -1 : 1;
      const xc = dau * (Z.moto_half + 0.7 + 1.25);
      const x = ben_hong[ben];
      const giu = v && v[ben === "trai" ? "giu_trai" : "giu_phai"];
      if (x) {
        const [a, b] = veKhung(ctx, toPx, xc - 1.25, xc + 1.25, -3, 7, "rgba(139,148,158,.9)", MAU[x.muc]);
        chu(ctx, ND.tenXe(x.lop), (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, "#0d1117", 13);
        chu(ctx, "sát bên hông", (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 16, "#0d1117", 12);
      } else if (giu) {
        const [a, b] = veKhung(ctx, toPx, xc - 1.25, xc + 1.25, -3, 7, "rgba(139,148,158,.18)", "#f0883e", true);
        chu(ctx, "đã khuất", (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, "#ffb77c", 12);
        chu(ctx, "giữ cảnh báo", (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 16, "#ffb77c", 12);
      }
    }
    // Xe may
    const mt = v ? Math.max(v.muc_trai || 0, v.muc_phai || 0) : 0;
    veKhung(ctx, toPx, -Z.moto_half, Z.moto_half, -1.2, 0.8, MAU[mt] === MAU[0] ? "#3fb950" : MAU[mt], "#ffffff");
    chu(ctx, "bạn", cx, toPx(0, -1.2)[1] + 15, "#e6edf3", 12);
    chu(ctx, "vị trí theo mét: thử nghiệm, chưa hiệu chuẩn", W / 2, 16, "#6e7681", 11);
  }

  return { ve };
})();
