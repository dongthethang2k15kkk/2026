/*
 * main.cpp  (chuong trinh yolo26_video)
 *
 * Bo nao vision tren xe: camera -> nhan dien xe (NPU) -> theo doi -> vung mu -> gui ket qua.
 * File nay CHI ghep cac khoi lai, khong chua thuat toan:
 *
 *   camera/    CameraSource   lay khung (RTSP, /dev/video, file), tu noi lai khi rot
 *   detector/  Yolo26Npu      YOLO26s tren NPU A733, giu car/bus/truck
 *   tracking/  ByteTracker    gan ID cho tung xe, tinh tau (dac ta 0.2 muc 2, 4)
 *   blindzone/ BlindZoneMap   ban do nhin tu tren xuong + vung mu (thu luong)
 *   risk/      RiskScorer     muc canh bao 0-3 moi ben, nan lai, chot trang thai, chong nhap nhay (dac ta 0.2 muc 6)
 *   io/       Config, UdpPublisher (hop dong: vision/README.md muc Dau ra, vision/hop_dong.py), MjpegServer, overlay
 *
 * Cach dung: xem kUsage ben duoi hoac vision/README.md.
 */
#include <opencv2/core.hpp>
#include <opencv2/imgcodecs.hpp>
#include <opencv2/videoio.hpp>

#include <sys/stat.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <string>
#include <thread>
#include <vector>

#include "blindzone/blindzone.hpp"
#include "risk/risk_scorer.hpp"
#include "camera/camera_source.hpp"
#include "detector/yolo26_npu.hpp"
#include "io/config.hpp"
#include "io/mjpeg_server.hpp"
#include "io/overlay.hpp"
#include "io/udp_publisher.hpp"
#include "io/vision_message.hpp"
#include "tracking/tracker.hpp"

namespace {

std::atomic<bool> g_stop{false};
void on_sigint(int) { g_stop = true; }

using Clock = std::chrono::steady_clock;
double ms_since(Clock::time_point t)
{
    return std::chrono::duration<double, std::milli>(Clock::now() - t).count();
}

const char *kUsage =
    "Cach dung: yolo26_video -nb <model.nb> [-i <nguon>] [tuy chon]\n"
    "  -i <nguon>    rtsp://..., /dev/videoN, N, hoac file video. Bo trong thi lay camera_url trong file -c\n"
    "  -c <file>     file tham so, dung nhieu lan duoc (vd. -c ../config/params.ini -c ../config/camera.ini);\n"
    "                -t uu tien hon conf_high, -i uu tien hon camera_url\n"
    "  -pub <cong>   gui ket qua JSON (multicast noi bo 239.255.0.1:<cong>) (hop dong: vision/README.md muc Dau ra, vision/hop_dong.py)\n"
    "  -o <out.mp4>  ghi video co ve khung (ton CPU, chi dung khi can xem)\n"
    "  -n <so>       chi chay so khung dau (mac dinh: het video)\n"
    "  -t <nguong>   nguong diem xe, mac dinh 0.4\n"
    "  -s <giay>     bat dau tu giay thu may cua file video (khong dung cho camera)\n"
    "  -map          ve ban do nhin tu tren xuong + vung mu len hinh (THU LUONG, met chua hieu chuan)\n"
    "  -anh <thu_muc> chup anh (co ve khung, muc) moi lan mot ben vua len muc >= 2, ten file gui trong goi tin\n"
    "  -v            in tung xe cua moi khung\n"
    "  -rt           gia lap camera bang file video: chay theo nhip fps, cham thi bo khung\n"
    "  -http <cong>  xem truc tiep bang trinh duyet, vd. -http 8080 (cho mo trinh duyet roi moi chay)\n";

// Tao thu muc (ca thu muc cha), nhu mkdir -p
bool make_dirs(const std::string &path)
{
    std::string cur;
    for (size_t i = 0; i <= path.size(); i++) {
        if (i == path.size() || path[i] == '/') {
            if (!cur.empty() && cur != "." && cur != "..")
                mkdir(cur.c_str(), 0755);
        }
        if (i < path.size())
            cur += path[i];
    }
    struct stat st;
    return stat(path.c_str(), &st) == 0 && S_ISDIR(st.st_mode);
}

// Ten file anh theo gio that cua Pi: 20261128_153012_481_trai.jpg
std::string snapshot_name(const char *side)
{
    const auto now = std::chrono::system_clock::now();
    const std::time_t tt = std::chrono::system_clock::to_time_t(now);
    const long ms = (long)(std::chrono::duration_cast<std::chrono::milliseconds>(now.time_since_epoch()).count() % 1000);
    std::tm tm_local;
    localtime_r(&tt, &tm_local);
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%04d%02d%02d_%02d%02d%02d_%03ld_%s.jpg", tm_local.tm_year + 1900,
                  tm_local.tm_mon + 1, tm_local.tm_mday, tm_local.tm_hour, tm_local.tm_min, tm_local.tm_sec, ms, side);
    return buf;
}

// Tham so muc canh bao (params.ini, dac ta muc 8)
bool read_risk(Config &cfg, RiskScorer::Params &rp)
{
    cfg.get("dwell_s", rp.dwell_s);
    cfg.get("dwell_gap_s", rp.dwell_gap_s);
    cfg.get("approach_tau_s", rp.approach_tau_s);
    cfg.get("approach_x_max_m", rp.approach_x_max_m);
    cfg.get("zone_s_tau_s", rp.s_tau_s);
    cfg.get("zone_p0_len_m", rp.p0_len_m);
    cfg.get("zone_p0_g_max_m", rp.p0_g_max_m);
    cfg.get("side_h_frac", rp.side_h_frac);
    cfg.get("side_edge_frac", rp.edge_frac);
    cfg.get("latch_max_s", rp.latch_max_s);
    cfg.get("level_up_s", rp.up_s);
    cfg.get("level_down_s", rp.down_s);
    if (!(rp.dwell_s > 0 && rp.dwell_gap_s >= 0 && rp.approach_tau_s > 0 && rp.approach_x_max_m > 0 &&
          rp.s_tau_s > 0 && rp.p0_len_m > 0 && rp.p0_g_max_m > 0 && rp.side_h_frac > 0 && rp.side_h_frac < 1 &&
          rp.edge_frac >= 0 && rp.edge_frac < 0.5f && rp.latch_max_s >= 0 && rp.up_s >= 0 && rp.down_s >= 0)) {
        std::fputs("Loi tham so muc canh bao: cac thoi gian, khoang cach > 0 (dwell_gap_s, latch_max_s, level_up_s, "
                   "level_down_s >= 0), 0 < side_h_frac < 1, 0 <= side_edge_frac < 0.5\n", stderr);
        return false;
    }
    return true;
}

// Tham so thuat toan (params.ini). Sai thi in loi va tra false.
bool read_params(Config &cfg, ByteTracker::Params &tp, ZoneParams &zp)
{
    cfg.get("conf_high", tp.high);
    cfg.get("conf_low", tp.low);
    cfg.get("iou_high", tp.iou_high);
    cfg.get("iou_low", tp.iou_low);
    cfg.get("iou_new", tp.iou_new);
    cfg.get("max_lost_s", tp.max_lost_s);
    cfg.get("vote_decay", tp.vote_decay);
    cfg.get("edge_margin", tp.edge_margin);
    cfg.get("tau_window_s", tp.tau_window_s);
    cfg.get("tau_min_samples", tp.tau_min_samples);
    cfg.get("tau_min_span_s", tp.tau_min_span_s);
    cfg.get("tau_max_s", tp.tau_max_s);
    cfg.get("cam_height_m", zp.cam_height_m);
    cfg.get("cam_hfov_deg", zp.cam_hfov_deg);
    cfg.get("horizon_frac", zp.horizon_frac);
    cfg.get("moto_half_width_m", zp.moto_half_width_m);
    cfg.get("len_truck_m", zp.len_truck_m);
    cfg.get("len_bus_m", zp.len_bus_m);
    cfg.get("len_car_m", zp.len_car_m);
    cfg.get("wid_large_m", zp.wid_large_m);
    cfg.get("wid_car_m", zp.wid_car_m);
    cfg.get("zone_p_s_min", zp.p_s_min);
    cfg.get("zone_p_g_max", zp.p_g_max);
    cfg.get("zone_t_trim", zp.t_trim);
    cfg.get("zone_t_g_max", zp.t_g_max);
    cfg.get("zone_s_s_min", zp.s_s_min);
    cfg.get("zone_s_margin", zp.s_margin);
    cfg.get("zone_car_s_min", zp.car_s_min);
    cfg.get("zone_car_s_max", zp.car_s_max);
    cfg.get("zone_car_g_max", zp.car_g_max);
    cfg.get("map_z_max", zp.map_z_max);
    cfg.get("map_z_min", zp.map_z_min);
    cfg.get("map_half_x", zp.map_half_x);
    if (!(zp.cam_height_m > 0.f) || !(zp.cam_hfov_deg > 20.f && zp.cam_hfov_deg < 180.f) ||
        !(zp.horizon_frac > 0.f && zp.horizon_frac < 1.f) || !(zp.map_z_max > zp.map_z_min) ||
        !(zp.map_half_x > 0.f) || !(zp.len_truck_m > 0.f && zp.len_bus_m > 0.f && zp.len_car_m > 0.f) ||
        !(zp.wid_large_m > 0.f && zp.wid_car_m > 0.f)) {
        std::fputs("Loi tham so ban do: cam_height_m > 0, 20 < cam_hfov_deg < 180, 0 < horizon_frac < 1, "
                   "map_z_max > map_z_min, map_half_x > 0, kich thuoc xe > 0\n", stderr);
        return false;
    }
    return true;
}

// Tham so camera (camera.ini). Ten bat dau bang camera_.
void read_camera(Config &cfg, CameraConfig &cc)
{
    cfg.get("camera_url", cc.url);
    cfg.get("camera_stale_s", cc.stale_s);
    cfg.get("camera_open_timeout_ms", cc.open_timeout_ms);
    cfg.get("camera_read_timeout_ms", cc.read_timeout_ms);
    cfg.get("camera_reconnect_min_s", cc.reconnect_min_s);
    cfg.get("camera_reconnect_max_s", cc.reconnect_max_s);
}

}  // namespace

int main(int argc, char **argv)
{
    std::string model, input, out_path, snap_dir;
    std::vector<std::string> cfg_paths;
    int max_frames = 0;
    float thr = 0.4f;
    bool thr_set = false;
    bool map_on = false;
    double start_s = 0;
    bool verbose = false;
    bool realtime = false;
    int http_port = 0;
    int pub_port = 0;

    for (int i = 1; i < argc; i++) {
        const bool has_val = i + 1 < argc;
        if (!std::strcmp(argv[i], "-nb") && has_val) model = argv[++i];
        else if (!std::strcmp(argv[i], "-i") && has_val) input = argv[++i];
        else if (!std::strcmp(argv[i], "-o") && has_val) out_path = argv[++i];
        else if (!std::strcmp(argv[i], "-n") && has_val) max_frames = std::atoi(argv[++i]);
        else if (!std::strcmp(argv[i], "-t") && has_val) { thr = (float)std::atof(argv[++i]); thr_set = true; }
        else if (!std::strcmp(argv[i], "-c") && has_val) cfg_paths.push_back(argv[++i]);
        else if (!std::strcmp(argv[i], "-map")) map_on = true;
        else if (!std::strcmp(argv[i], "-anh") && has_val) snap_dir = argv[++i];
        else if (!std::strcmp(argv[i], "-s") && has_val) start_s = std::atof(argv[++i]);
        else if (!std::strcmp(argv[i], "-v")) verbose = true;
        else if (!std::strcmp(argv[i], "-rt")) realtime = true;
        else if (!std::strcmp(argv[i], "-http") && has_val) http_port = std::atoi(argv[++i]);
        else if (!std::strcmp(argv[i], "-pub") && has_val) pub_port = std::atoi(argv[++i]);
        else {
            std::fputs(kUsage, stderr);
            return 1;
        }
    }
    if (model.empty() || (thr_set && (thr <= 0.f || thr >= 1.f))) {
        std::fputs(kUsage, stderr);
        return 1;
    }

    // ---- Tham so. Thu tu uu tien: mac dinh trong code < file -c < tuy chon dong lenh ----
    Config cfg;
    for (const std::string &p : cfg_paths) {
        std::string err;
        if (!cfg.load(p, &err)) {
            std::fprintf(stderr, "Loi file tham so: %s\n", err.c_str());
            return 1;
        }
    }
    ByteTracker::Params tp;
    ZoneParams zp;
    if (!read_params(cfg, tp, zp))
        return 1;
    RiskScorer::Params rp;
    if (!read_risk(cfg, rp))
        return 1;
    CameraConfig cc;
    read_camera(cfg, cc);
    if (!input.empty())
        cc.url = input;
    cc.realtime = realtime;
    cc.start_s = start_s;
    if (thr_set)
        tp.high = thr;
    // Khong ghi conf_new_track thi lay theo nguong khung chac, nhu truoc
    if (!cfg.get("conf_new_track", tp.new_track))
        tp.new_track = std::max(tp.high, std::min(tp.high + 0.1f, 0.9f));
    bool cfg_bad = false;
    for (const std::string &e : cfg.errors()) {
        std::fprintf(stderr, "Loi file tham so: %s\n", e.c_str());
        cfg_bad = true;
    }
    for (const std::string &k : cfg.unused()) {
        std::fprintf(stderr, "Loi file tham so: khong co tham so ten '%s' (go sai ten?)\n", k.c_str());
        cfg_bad = true;
    }
    if (cfg_bad)
        return 1;
    if (cc.url.empty()) {
        std::fputs("Thieu nguon video: dung -i hoac ghi camera_url trong file -c (vd. ../config/camera.ini)\n", stderr);
        std::fputs(kUsage, stderr);
        return 1;
    }
    if (!(tp.low > 0.f && tp.low < tp.high && tp.high < 1.f) || tp.new_track < tp.high || tp.new_track >= 1.f ||
        !(tp.iou_high > 0.f && tp.iou_high <= 1.f) || !(tp.iou_low > 0.f && tp.iou_low <= 1.f) ||
        !(tp.iou_new > 0.f && tp.iou_new <= 1.f) || tp.max_lost_s <= 0 || !(tp.vote_decay > 0.f && tp.vote_decay <= 1.f) ||
        tp.edge_margin < 0.f || tp.tau_window_s <= 0 || tp.tau_min_samples < 2 || tp.tau_min_span_s < 0 ||
        tp.tau_max_s <= 0.f) {
        std::fputs("Loi tham so: ngoai khoang hop le (can 0 < conf_low < conf_high <= conf_new_track < 1, "
                   "IoU trong (0,1], cac thoi gian > 0, tau_min_samples >= 2)\n", stderr);
        return 1;
    }
    if (!(cc.stale_s > 0 && cc.open_timeout_ms > 0 && cc.read_timeout_ms > 0 && cc.reconnect_min_s > 0 &&
          cc.reconnect_max_s >= cc.reconnect_min_s)) {
        std::fputs("Loi tham so camera: cac thoi gian > 0, camera_reconnect_max_s >= camera_reconnect_min_s\n", stderr);
        return 1;
    }
    ByteTracker tracker(tp);
    BlindZoneMap zmap(zp);
    RiskScorer scorer(rp, zp);
    if (!snap_dir.empty()) {
        if (!make_dirs(snap_dir)) {
            std::fprintf(stderr, "Khong tao duoc thu muc anh: %s\n", snap_dir.c_str());
            return 1;
        }
        std::printf("Chup anh khi len muc >= 2 vao: %s\n", snap_dir.c_str());
    }
    if (!cfg_paths.empty()) {
        std::string names;
        for (const std::string &p : cfg_paths)
            names += (names.empty() ? "" : ", ") + p;
        std::printf("Tham so: doc tu %s (conf_high %.2f, conf_low %.2f, conf_new_track %.2f, max_lost_s %.1f)\n",
                    names.c_str(), tp.high, tp.low, tp.new_track, tp.max_lost_s);
    }

    // ---- Nguon khung hinh ----
    if (start_s > 0 && CameraSource::is_live(cc.url)) {
        std::fputs("-s chi dung cho file video, bo qua\n", stderr);
        cc.start_s = 0;
    }
    if (realtime && CameraSource::is_live(cc.url))
        std::fputs("-rt chi dung cho file video (camera luon chay theo thoi gian that), bo qua\n", stderr);
    CameraSource cam;
    {
        std::string err;
        if (!cam.open(cc, &err)) {
            std::fprintf(stderr, "Khong mo duoc nguon video: %s\n", cc.url.c_str());
            return 1;
        }
    }
    if (cam.opened() && !cam.live())
        std::printf("Nguon: %s, %dx%d, %.1f fps, %ld khung\n", cc.url.c_str(), cam.width(), cam.height(), cam.fps(),
                    cam.frame_count());
    else if (cam.opened())
        std::printf("Nguon: camera %s, %dx%d, %.1f fps\n", cc.url.c_str(), cam.width(), cam.height(), cam.fps());
    else
        std::printf("Nguon: %s, CHUA MO DUOC camera (chua khoi dong xong?), se thu lai lien tuc\n", cc.url.c_str());
    if (cc.start_s > 0) {
        if (cam.fps() <= 1)
            std::fputs("-s chi dung cho file video, bo qua\n", stderr);
        else
            std::printf("Bat dau tu giay %.1f (khung %ld); bo theo doi bat dau lai tu dau, ID khong khop log chay tu khung 0\n",
                        cc.start_s, cam.start_frame());
    }

    // ---- NPU ----
    Yolo26Npu detector;
    {
        std::string err;
        if (!detector.load(model, &err)) {
            std::fprintf(stderr, "%s\n", err.c_str());
            return 1;
        }
    }

    std::signal(SIGINT, on_sigint);
    std::signal(SIGTERM, on_sigint);  // systemd dung chuong trinh bang SIGTERM

    // ---- Gui ket qua cho module khac ----
    UdpPublisher pub;
    if (pub_port > 0) {
        std::string err;
        if (!pub.open(pub_port, &err)) {
            std::fprintf(stderr, "%s\n", err.c_str());
            return 1;
        }
        std::printf("Gui ket qua: multicast noi bo 239.255.0.1:%d (xem: cd MAIN && python3 -m common.bus nghe vision)\n", pub_port);
    }

    // ---- Xem truc tiep bang trinh duyet ----
    MjpegServer server;
    if (http_port > 0) {
        if (!server.start(http_port)) {
            std::fprintf(stderr, "Khong mo duoc cong %d (co the dang co chuong trinh khac dung)\n", http_port);
            return 1;
        }
        std::printf("Xem truc tiep: mo http://localhost:%d tren trinh duyet.\n"
                    "  Tu laptop: chay 'ssh -N -L %d:127.0.0.1:%d atgt-pi' truoc (VS Code Remote-SSH tu lam viec nay).\n"
                    "Dang cho mo trinh duyet... (Ctrl+C de thoat)\n",
                    http_port, http_port, http_port);
        std::fflush(stdout);
        if (!server.wait_for_client(g_stop))
            return 0;
        std::printf("Da co nguoi xem, bat dau chay.\n");
    }

    cv::VideoWriter writer;
    Frame frame;
    std::vector<Detection> dets;
    int frames = 0, frames_with_veh = 0, rc = 0;
    long total_dets = 0;
    double sum_read = 0, sum_pre = 0, sum_npu = 0, sum_post = 0, sum_out = 0;
    double sum_lat = 0, max_lat = 0;
    double fps_now = 0;
    VisionStatus vs;
    bool cam_was_ok = true;
    double last_snap_t = -1e9, snap_until_t = -1e9;
    const double kSnapMinGap = 3.0;   // giay giua hai anh chup
    const double kSnapShowS = 2.0;    // ten anh nam trong goi tin bao lau
    bool snapped[2] = {false, false}; // dot canh bao (muc >= 2) hien tai cua ben nay da co anh chua

    const bool threaded = cam.threaded();
    const double src_fps = cam.fps();
    const auto t_begin = Clock::now();
    auto t_window = t_begin;
    cam.start();

    while (!g_stop && (max_frames <= 0 || frames < max_frames)) {
        auto t = Clock::now();
        // Cho khung toi da 200 ms; camera rot thi van gui goi "ok":false deu dan
        const CameraSource::Status s = cam.next(frame, 200);
        if (s == CameraSource::END)
            break;
        const bool cam_ok = cam.healthy();
        if (cam_ok != cam_was_ok) {
            if (cam_ok)
                std::fprintf(stderr, "Camera co hinh lai (da noi lai %ld lan)\n", cam.stats().reconnects);
            else
                std::fprintf(stderr, "MAT HINH tu camera qua %.1f s, dang noi lai...\n", cc.stale_s);
            cam_was_ok = cam_ok;
            scorer.reset();  // khong mang muc cu qua luc mat hinh
        }
        if (s == CameraSource::TIMEOUT) {
            vs.cam_ok = cam_ok;
            vs.fps = 0;
            vs.tre_ms = -1;
            if (pub.is_open()) {
                pub.send(vision_message::build(vs, {}, nullptr));
                vs.seq++;
            }
            continue;
        }
        const double t_read = ms_since(t);

        DetectTiming dt;
        std::string err;
        if (!detector.detect(frame.bgr, tp.low, dets, &dt, &err)) {
            std::fprintf(stderr, "%s o khung %d\n", err.c_str(), frames);
            rc = 1;
            break;
        }

        t = Clock::now();
        tracker.set_frame_size(frame.bgr.cols, frame.bgr.rows);
        tracker.update(dets, frame.t);
        const std::vector<const Track *> tracks = tracker.active();
        const std::vector<VehiclePose> poses = zmap.locate(tracks, frame.bgr.cols, frame.bgr.rows);
        const RiskResult risk = scorer.update(tracks, poses, frame.bgr.cols, frame.bgr.rows, frame.t);
        const double t_post = dt.decode_ms + ms_since(t);

        double lat = -1;
        if (threaded) {
            // Do tre: tu luc khung "den" toi luc co ket qua nhan xe
            lat = std::chrono::duration<double, std::milli>(Clock::now() - frame.arrived).count();
            sum_lat += lat;
            max_lat = std::max(max_lat, lat);
        }

        frames++;
        sum_read += t_read;
        sum_pre += dt.pre_ms;
        sum_npu += dt.npu_ms;
        sum_post += t_post;
        total_dets += (long)tracks.size();
        if (!tracks.empty())
            frames_with_veh++;

        // Chup anh: moi dot canh bao (mot ben len muc >= 2) mot anh, vao luc THAY duoc xe gay ra canh bao
        // (dang giu canh bao vi xe da mat dau thi chua chup). Ghi file o luong rieng, khong cham vong chinh.
        bool want[2];
        for (int k = 0; k < 2; k++) {
            if (risk.level[k] < 2)
                snapped[k] = false;
            want[k] = risk.level[k] >= 2 && !snapped[k] && risk.visible_high[k];
        }
        if (!snap_dir.empty() && (want[0] || want[1]) && frame.t - last_snap_t >= kSnapMinGap) {
            cv::Mat shot = frame.bgr.clone();
            draw_tracks(shot, tracks, fps_now);
            draw_risk(shot, tracks, risk);
            if (map_on)
                zmap.draw(shot, poses);
            const char *side = want[0] && want[1] ? "hai_ben" : want[0] ? "trai" : "phai";
            snapped[0] = snapped[0] || want[0];
            snapped[1] = snapped[1] || want[1];
            vs.anh_canh_bao = snapshot_name(side);
            const std::string path = snap_dir + "/" + vs.anh_canh_bao;
            std::thread([shot, path]() {
                if (!cv::imwrite(path, shot, {cv::IMWRITE_JPEG_QUALITY, 80}))
                    std::fprintf(stderr, "Khong ghi duoc anh %s\n", path.c_str());
            }).detach();
            last_snap_t = frame.t;
            snap_until_t = frame.t + kSnapShowS;
        }
        if (frame.t > snap_until_t)
            vs.anh_canh_bao.clear();

        if (pub.is_open()) {
            vs.cam_ok = cam_ok;
            vs.fps = fps_now;
            vs.tre_ms = lat;
            vs.anh_w = frame.bgr.cols;
            vs.anh_h = frame.bgr.rows;
            pub.send(vision_message::build(vs, tracks, &risk));
            vs.seq++;
        }

        if (verbose) {
            // Dau dong giu nguyen nhu truoc (so sanh truoc/sau bang track_stats.py, diff); muc canh bao o sau "||"
            std::printf("khung %d (%.2f s): %zu xe", frames, frame.t, tracks.size());
            for (const Track *tr : tracks) {
                std::printf(" | #%d %s %.0f%% [%.0f,%.0f,%.0f,%.0f]", tr->id, kVehicleNames[tr->cls],
                            tr->score * 100.f, tr->box.x, tr->box.y, tr->box.x + tr->box.width,
                            tr->box.y + tr->box.height);
                if (tr->tau_valid)
                    std::printf(" tau=%.2f", tr->tau);
                if (map_on)
                    for (const VehiclePose &v : poses)
                        if (v.id == tr->id) {  // thu luong: met chua hieu chuan
                            std::printf(" Z=%.1f X=%.1f", v.z_rear, v.x_center);
                            for (int z = 0; z < ZONE_COUNT; z++)
                                if (v.in_zone[z])
                                    std::printf(" trong:%s", BlindZoneMap::zone_name(z));
                        }
            }
            std::printf(" || muc trai %d%s phai %d%s", risk.level[0], risk.holding[0] ? " giu" : "", risk.level[1],
                        risk.holding[1] ? " giu" : "");
            for (const VehicleRisk &v : risk.vehicles)
                if (!v.zone.empty())
                    std::printf(" | #%d %s %s %.1fs m%d", v.id, v.zone.c_str(),
                                RiskScorer::side_name(v.side) ? RiskScorer::side_name(v.side) : "-",
                                v.dwell_s >= 0 ? v.dwell_s : 0.0, v.level);
            if (!vs.anh_canh_bao.empty() && frame.t - last_snap_t < 1e-9)
                std::printf(" | anh %s", vs.anh_canh_bao.c_str());
            std::printf("\n");
        }

        t = Clock::now();
        if (http_port > 0 || !out_path.empty()) {
            draw_tracks(frame.bgr, tracks, fps_now);
            draw_risk(frame.bgr, tracks, risk);
            if (map_on)
                zmap.draw(frame.bgr, poses);
        }
        if (http_port > 0)
            server.publish(frame.bgr);
        if (!out_path.empty()) {
            if (!writer.isOpened()) {
                const double fps = src_fps > 1 ? src_fps : 25.0;
                if (!writer.open(out_path, cv::VideoWriter::fourcc('m', 'p', '4', 'v'), fps, frame.bgr.size())) {
                    std::fprintf(stderr, "Khong tao duoc file video ra: %s\n", out_path.c_str());
                    rc = 1;
                    break;
                }
            }
            writer.write(frame.bgr);
        }
        sum_out += ms_since(t);

        if (frames % 30 == 0) {
            fps_now = 30.0 * 1000.0 / ms_since(t_window);
            t_window = Clock::now();
            std::printf("[%d khung] FPS %.1f | %s %.1f, co anh %.1f, NPU %.1f, xu ly sau %.1f ms (trung binh)",
                        frames, fps_now, threaded ? "cho khung" : "doc", sum_read / frames, sum_pre / frames,
                        sum_npu / frames, sum_post / frames);
            if (threaded)
                std::printf(" | tre %.0f ms, bo %ld khung", sum_lat / frames, cam.stats().dropped);
            std::printf("\n");
            std::fflush(stdout);
        }
    }

    const double elapsed = ms_since(t_begin);
    g_stop = true;
    cam.stop();

    if (frames == 0) {
        std::fprintf(stderr, "Khong doc duoc khung hinh nao\n");
        return 1;
    }
    std::printf("\n===== Tong ket =====\n");
    std::printf("So khung xu ly: %d, khung co xe: %d, tong so luot xe: %ld\n", frames, frames_with_veh, total_dets);

    tracker.finish();
    std::vector<double> life = tracker.finished_lifetimes();
    if (!life.empty()) {
        std::sort(life.begin(), life.end());
        const long short_ids = std::count_if(life.begin(), life.end(), [](double s) { return s < 1.0; });
        std::printf("Theo doi: cap %d ID | thoi gian song trung vi %.1f s, dai nhat %.1f s | %ld ID song duoi 1 s (%.0f%%)\n",
                    tracker.ids_issued(), life[life.size() / 2], life.back(), short_ids,
                    100.0 * short_ids / life.size());
    }
    std::printf("Trung binh moi khung (ms): %s %.1f | co anh %.1f | NPU %.1f | xu ly sau %.1f | ghi video %.1f\n",
                threaded ? "cho khung" : "doc", sum_read / frames, sum_pre / frames, sum_npu / frames,
                sum_post / frames, sum_out / frames);
    std::printf("FPS thuc te: %.1f\n", frames * 1000.0 / elapsed);
    if (threaded) {
        const CameraStats st = cam.stats();
        std::printf("%s: nguon phat %ld khung, xu ly %d, bo %ld (%.0f%%)", cam.live() ? "Camera" : "Gia lap camera",
                    st.produced, frames, st.dropped, st.produced ? 100.0 * st.dropped / st.produced : 0.0);
        if (cam.live())
            std::printf(", noi lai %ld lan", st.reconnects);
        std::printf("\nDo tre (khung den -> co ket qua): trung binh %.0f ms, lon nhat %.0f ms\n", sum_lat / frames,
                    max_lat);
    } else {
        const double core = (sum_read + sum_pre + sum_npu + sum_post) / frames;
        std::printf("FPS khong tinh ghi video: %.1f\n", 1000.0 / core);
    }
    return rc;
}
