/*
 * yolo26_video.cpp
 *
 * Doc video hoac camera, chay YOLO26s (ban 6 dau ra) tren NPU A733,
 * chi giu 3 lop xe lon: car (2), bus (5), truck (7).
 *
 * Xu ly anh va giai ma dau ra theo demo yolo26 cua Model Zoo
 * (yolov26_6_pre.cpp, yolov26_6_post.cpp). Moi o luoi co 2 diem:
 *   - o to con:  p_car
 *   - xe lon:    1 - (1-p_bus)(1-p_truck)   (gop bus va truck)
 * Lay diem cao hon. NMS khong phan biet car/bus/truck (moi xe mot khung).
 *
 * Cach dung:
 *   ./build/yolo26_video -nb <model.nb> -i <video.mp4 | /dev/video0 | 0>
 *                        [-o out.mp4] [-n so_khung] [-t nguong] [-v] [-rt] [-http cong]
 *
 * -http 8080: phat hinh da ve khung xe ra trinh duyet (xem mjpeg_server.hpp).
 *
 * -rt: gia lap camera bang file video. Khung hinh "den" theo dung nhip fps
 * cua video; xu ly khong kip thi bo khung cu, luon lay khung moi nhat.
 * Bao so khung bi bo va do tre (tu luc khung den toi luc co ket qua).
 */

#include <opencv2/core.hpp>
#include <opencv2/imgproc.hpp>
#include <opencv2/videoio.hpp>

#include <algorithm>
#include <atomic>
#include <cctype>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "mjpeg_server.hpp"
#include "npulib.h"
#include "blindzone.hpp"
#include "config.hpp"
#include "tracker.hpp"

namespace {

const int kInputW = 640;
const int kInputH = 640;
const int kNumClass = 80;
const int kNumOutput = 6;
const int kStrides[3] = {8, 16, 32};
const char *kVehicleNames[3] = {"car", "bus", "truck"};
const cv::Scalar kVehicleColors[3] = {cv::Scalar(0, 200, 0), cv::Scalar(0, 160, 255), cv::Scalar(0, 0, 230)};

using Det = Detection;  // tracker.hpp: box, cls (0 car, 1 bus, 2 truck), score

// Thong so co anh giu ti le roi dem vien ve 640x640
struct Letterbox {
    float scale;
    int left, top, w, h;
};

std::atomic<bool> g_stop{false};
void on_sigint(int) { g_stop = true; }

using Clock = std::chrono::steady_clock;
double ms_since(Clock::time_point t)
{
    return std::chrono::duration<double, std::milli>(Clock::now() - t).count();
}

// O chua mot khung hinh moi nhat. Luong doc ghi vao, luong xu ly lay ra.
// Khung chua kip lay ma da co khung moi thi khung cu bi bo (dem vao dropped).
class LatestFrame
{
public:
    void put(const cv::Mat &f, double due_ms)
    {
        std::lock_guard<std::mutex> lk(m_);
        if (has_)
            dropped_++;
        frame_ = f;
        due_ = due_ms;
        has_ = true;
        produced_++;
        cv_.notify_one();
    }
    void close()
    {
        std::lock_guard<std::mutex> lk(m_);
        closed_ = true;
        cv_.notify_one();
    }
    // Cho toi khi co khung moi; tra ve false khi het nguon
    bool take(cv::Mat &out, double &due_ms)
    {
        std::unique_lock<std::mutex> lk(m_);
        cv_.wait(lk, [this] { return has_ || closed_; });
        if (!has_)
            return false;
        out = frame_;
        frame_.release();
        due_ms = due_;
        has_ = false;
        return true;
    }
    long dropped()
    {
        std::lock_guard<std::mutex> lk(m_);
        return dropped_;
    }
    long produced()
    {
        std::lock_guard<std::mutex> lk(m_);
        return produced_;
    }

private:
    std::mutex m_;
    std::condition_variable cv_;
    cv::Mat frame_;
    double due_ = 0;
    bool has_ = false, closed_ = false;
    long dropped_ = 0, produced_ = 0;
};

inline float sigmoid(float x) { return 1.f / (1.f + std::exp(-x)); }

Letterbox make_letterbox(int img_w, int img_h)
{
    Letterbox lb;
    lb.scale = std::min((float)kInputW / img_w, (float)kInputH / img_h);
    lb.w = (int)std::round(lb.scale * img_w);
    lb.h = (int)std::round(lb.scale * img_h);
    lb.left = (int)std::round((kInputW - lb.w) / 2.f - 0.1f);
    lb.top = (int)std::round((kInputH - lb.h) / 2.f - 0.1f);
    return lb;
}

// Co anh BGR, doi sang RGB va ghi thang vao bo dem dau vao cua NPU.
// Vien xam 114 da duoc to san khi doi kich thuoc khung hinh.
void preprocess(const cv::Mat &bgr, const Letterbox &lb, cv::Mat &canvas, cv::Mat &resized)
{
    cv::resize(bgr, resized, cv::Size(lb.w, lb.h), 0, 0, cv::INTER_LINEAR);
    cv::Mat roi = canvas(cv::Rect(lb.left, lb.top, lb.w, lb.h));
    cv::cvtColor(resized, roi, cv::COLOR_BGR2RGB);
}

// Giai ma 6 dau ra: out[0..2] = khung (4 x N) cho stride 8/16/32,
// out[3..5] = diem lop (80 x N), sap theo lop truoc, o luoi sau.
void decode(float *const *out, float thr, float logit_min, std::vector<Det> &dets)
{
    dets.clear();
    for (int s = 0; s < 3; s++) {
        const int stride = kStrides[s];
        const int gw = kInputW / stride;
        const int n = gw * (kInputH / stride);
        const float *box = out[s];
        const float *l_car = out[3 + s] + 2 * n;
        const float *l_bus = out[3 + s] + 5 * n;
        const float *l_trk = out[3 + s] + 7 * n;

        for (int idx = 0; idx < n; idx++) {
            const float lc = l_car[idx], lb = l_bus[idx], lt = l_trk[idx];
            if (std::max(lc, std::max(lb, lt)) < logit_min)
                continue;  // chac chan duoi nguong, bo qua cho nhanh

            const float pc = sigmoid(lc), pb = sigmoid(lb), pt = sigmoid(lt);
            const float p_big = 1.f - (1.f - pb) * (1.f - pt);   // xe lon: gop bus + truck
            const float score = std::max(pc, p_big);
            if (score < thr)
                continue;

            const int cls = (pc >= p_big) ? 0 : (pb >= pt ? 1 : 2);
            const int x = idx % gw, y = idx / gw;
            const float x0 = (x + 0.5f - box[idx]) * stride;
            const float y0 = (y + 0.5f - box[n + idx]) * stride;
            const float x1 = (x + 0.5f + box[2 * n + idx]) * stride;
            const float y1 = (y + 0.5f + box[3 * n + idx]) * stride;
            dets.push_back({cv::Rect2f(x0, y0, x1 - x0, y1 - y0), cls, score});
        }
    }
}

// Loc khung trung: giu khung diem cao nhat, khong phan biet car/bus/truck
void nms(std::vector<Det> &dets, float iou_thr)
{
    std::sort(dets.begin(), dets.end(), [](const Det &a, const Det &b) { return a.score > b.score; });
    std::vector<Det> keep;
    for (const Det &a : dets) {
        bool ok = true;
        for (const Det &b : keep) {
            const float inter = (a.box & b.box).area();
            const float uni = a.box.area() + b.box.area() - inter;
            if (uni > 0.f && inter / uni > iou_thr) {
                ok = false;
                break;
            }
        }
        if (ok)
            keep.push_back(a);
    }
    dets.swap(keep);
}

// Doi toa do tu anh 640x640 ve khung hinh goc
void to_frame(std::vector<Det> &dets, const Letterbox &lb, int w, int h)
{
    for (Det &d : dets) {
        float x0 = (d.box.x - lb.left) / lb.scale;
        float y0 = (d.box.y - lb.top) / lb.scale;
        float x1 = (d.box.x + d.box.width - lb.left) / lb.scale;
        float y1 = (d.box.y + d.box.height - lb.top) / lb.scale;
        x0 = std::max(0.f, std::min(x0, (float)(w - 1)));
        y0 = std::max(0.f, std::min(y0, (float)(h - 1)));
        x1 = std::max(0.f, std::min(x1, (float)(w - 1)));
        y1 = std::max(0.f, std::min(y1, (float)(h - 1)));
        d.box = cv::Rect2f(x0, y0, x1 - x0, y1 - y0);
    }
}

void draw(cv::Mat &img, const std::vector<const Track *> &tracks, double fps)
{
    for (const Track *tr : tracks) {
        const cv::Scalar &color = kVehicleColors[tr->cls];
        cv::rectangle(img, tr->box, color, 2);
        char text[64];
        int len = std::snprintf(text, sizeof(text), "#%d %s %.0f%%", tr->id, kVehicleNames[tr->cls],
                                tr->score * 100.f);
        if (tr->tau_valid && len > 0 && len < (int)sizeof(text))
            std::snprintf(text + len, sizeof(text) - len, " tau %.1fs", tr->tau);
        int base = 0;
        cv::Size ts = cv::getTextSize(text, cv::FONT_HERSHEY_SIMPLEX, 0.6, 1, &base);
        cv::Point org((int)tr->box.x, std::max((int)tr->box.y - ts.height - base, 0));
        cv::rectangle(img, cv::Rect(org, cv::Size(ts.width, ts.height + base)), color, cv::FILLED);
        cv::putText(img, text, org + cv::Point(0, ts.height), cv::FONT_HERSHEY_SIMPLEX, 0.6,
                    cv::Scalar(255, 255, 255), 1);
    }
    char text[32];
    std::snprintf(text, sizeof(text), "FPS %.1f", fps);
    cv::putText(img, text, cv::Point(10, 30), cv::FONT_HERSHEY_SIMPLEX, 0.9, cv::Scalar(0, 255, 255), 2);
}

bool is_camera(const std::string &in)
{
    return (!in.empty() && std::all_of(in.begin(), in.end(), ::isdigit)) || in.rfind("/dev/video", 0) == 0;
}

bool open_source(cv::VideoCapture &cap, const std::string &in)
{
    if (!in.empty() && std::all_of(in.begin(), in.end(), ::isdigit))
        return cap.open(std::atoi(in.c_str()), cv::CAP_V4L2);
    if (in.rfind("/dev/video", 0) == 0)
        return cap.open(in, cv::CAP_V4L2);
    return cap.open(in);
}

const char *kUsage =
    "Cach dung: yolo26_video -nb <model.nb> -i <video | /dev/videoN | N> [tuy chon]\n"
    "  -o <out.mp4>  ghi video co ve khung (ton CPU, chi dung khi can xem)\n"
    "  -n <so>       chi chay so khung dau (mac dinh: het video)\n"
    "  -t <nguong>   nguong diem xe, mac dinh 0.4\n"
    "  -c <file>     file tham so (xem params.ini); -t uu tien hon conf_high trong file\n"
    "  -s <giay>     bat dau tu giay thu may cua file video (khong dung cho camera)\n"
    "  -map          ve ban do nhin tu tren xuong + vung mu len hinh (THU LUONG, met chua hieu chuan)\n"
    "  -v            in tung xe cua moi khung\n"
    "  -rt           gia lap camera: chay theo nhip fps cua video, cham thi bo khung\n"
    "  -http <cong>  xem truc tiep bang trinh duyet, vd. -http 8080 (cho mo trinh duyet roi moi chay)\n";

}  // namespace

int main(int argc, char **argv)
{
    char *model = nullptr;
    std::string input, out_path;
    int max_frames = 0;
    float thr = 0.4f;
    bool thr_set = false;
    bool map_on = false;
    double start_s = 0;
    std::string cfg_path;
    bool verbose = false;
    bool realtime = false;
    int http_port = 0;

    for (int i = 1; i < argc; i++) {
        const bool has_val = i + 1 < argc;
        if (!std::strcmp(argv[i], "-nb") && has_val) model = argv[++i];
        else if (!std::strcmp(argv[i], "-i") && has_val) input = argv[++i];
        else if (!std::strcmp(argv[i], "-o") && has_val) out_path = argv[++i];
        else if (!std::strcmp(argv[i], "-n") && has_val) max_frames = std::atoi(argv[++i]);
        else if (!std::strcmp(argv[i], "-t") && has_val) { thr = (float)std::atof(argv[++i]); thr_set = true; }
        else if (!std::strcmp(argv[i], "-c") && has_val) cfg_path = argv[++i];
        else if (!std::strcmp(argv[i], "-map")) map_on = true;
        else if (!std::strcmp(argv[i], "-s") && has_val) start_s = std::atof(argv[++i]);
        else if (!std::strcmp(argv[i], "-v")) verbose = true;
        else if (!std::strcmp(argv[i], "-rt")) realtime = true;
        else if (!std::strcmp(argv[i], "-http") && has_val) http_port = std::atoi(argv[++i]);
        else {
            std::fputs(kUsage, stderr);
            return 1;
        }
    }
    if (!model || input.empty() || (thr_set && (thr <= 0.f || thr >= 1.f))) {
        std::fputs(kUsage, stderr);
        return 1;
    }

    // Bo theo doi. Thu tu uu tien: mac dinh trong code < file -c < tuy chon -t (chi cho nguong khung chac).
    // Giai ma lay ca khung yeu (tu tp.low) cho luot ghep thu 2.
    ByteTracker::Params tp;
    Config cfg;
    if (!cfg_path.empty()) {
        std::string err;
        if (!cfg.load(cfg_path, &err)) {
            std::fprintf(stderr, "Loi file tham so: %s\n", err.c_str());
            return 1;
        }
    }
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
    ZoneParams zp;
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
        return 1;
    }
    if (thr_set)
        tp.high = thr;
    // Khong ghi conf_new_track thi lay theo nguong khung chac, nhu truoc
    if (!cfg.get("conf_new_track", tp.new_track))
        tp.new_track = std::max(tp.high, std::min(tp.high + 0.1f, 0.9f));
    const std::vector<std::string> bad = cfg.unused();
    if (!bad.empty()) {
        for (const std::string &k : bad)
            std::fprintf(stderr, "Loi file tham so: khong co tham so ten '%s' (go sai ten?)\n", k.c_str());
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
    ByteTracker tracker(tp);
    BlindZoneMap zmap(zp);
    if (!cfg_path.empty())
        std::printf("Tham so: doc tu %s (conf_high %.2f, conf_low %.2f, conf_new_track %.2f, max_lost_s %.1f)\n",
                    cfg_path.c_str(), tp.high, tp.low, tp.new_track, tp.max_lost_s);

    // Logit nho nhat de diem con co the vuot nguong thap: gop 2 lop bus + truck
    // can it nhat mot lop dat 1 - sqrt(1 - low) (nho hon low cua car)
    const float p_min = 1.f - std::sqrt(1.f - tp.low);
    const float logit_min = std::log(p_min / (1.f - p_min));

    cv::VideoCapture cap;
    if (!open_source(cap, input)) {
        std::fprintf(stderr, "Khong mo duoc nguon video: %s\n", input.c_str());
        return 1;
    }
    double src_fps = cap.get(cv::CAP_PROP_FPS);
    std::printf("Nguon: %s, %dx%d, %.1f fps, %d khung\n", input.c_str(),
                (int)cap.get(cv::CAP_PROP_FRAME_WIDTH), (int)cap.get(cv::CAP_PROP_FRAME_HEIGHT), src_fps,
                (int)cap.get(cv::CAP_PROP_FRAME_COUNT));
    if (start_s > 0) {
        if (is_camera(input) || src_fps <= 1) {
            std::fputs("-s chi dung cho file video, bo qua\n", stderr);
        } else {
            cap.set(cv::CAP_PROP_POS_FRAMES, std::floor(start_s * src_fps));
            std::printf("Bat dau tu giay %.1f (khung %.0f); bo theo doi bat dau lai tu dau, ID khong khop log chay tu khung 0\n",
                        start_s, cap.get(cv::CAP_PROP_POS_FRAMES));
        }
    }

    // ---- Khoi tao NPU ----
    NpuUint npu;
    if (npu.npu_init() != 0) {
        std::fprintf(stderr, "Khoi tao NPU that bai\n");
        return 1;
    }
    NetworkItem net;
    if (net.network_create(model, 0) != 0 || net.network_prepare() != 0) {
        std::fprintf(stderr, "Nap model that bai: %s\n", model);
        return 1;
    }
    if (net.get_output_cnt() != kNumOutput) {
        std::fprintf(stderr, "Model co %d dau ra, chuong trinh can ban 6 dau ra\n", net.get_output_cnt());
        return 1;
    }
    void *in_ptr = nullptr;
    unsigned int in_size = 0;
    net.get_network_input_buff_info(0, &in_ptr, &in_size);
    if (!in_ptr || in_size < (unsigned)(kInputW * kInputH * 3)) {
        std::fprintf(stderr, "Bo dem dau vao NPU khong dung kich thuoc (%u byte)\n", in_size);
        return 1;
    }
    if (net.network_input_output_set() != 0) {
        std::fprintf(stderr, "Gan bo dem vao/ra cho NPU that bai\n");
        return 1;
    }
    cv::Mat canvas(kInputH, kInputW, CV_8UC3, in_ptr);

    std::signal(SIGINT, on_sigint);

    cv::VideoWriter writer;
    cv::Mat frame, resized;
    std::vector<Det> dets;
    Letterbox lb{1.f, 0, 0, 0, 0};
    int lb_w = -1, lb_h = -1;

    int frames = 0, frames_with_veh = 0, rc = 0;
    long total_dets = 0;
    double sum_read = 0, sum_pre = 0, sum_npu = 0, sum_post = 0, sum_out = 0;
    double sum_lat = 0, max_lat = 0;
    double fps_now = 0;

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

    // ---- Nguon khung hinh ----
    // -rt hoac camera: luong rieng doc khung, luong chinh luon lay khung moi nhat.
    // File video o che do -rt: khung "den" dung nhip fps cua video (khung i den luc i/fps).
    const bool cam = is_camera(input);
    const bool threaded = realtime || cam;
    const double fps_src = src_fps > 1 ? src_fps : 30.0;
    LatestFrame slot;
    std::thread reader;
    const auto t_begin = Clock::now();
    auto t_window = t_begin;
    if (threaded) {
        reader = std::thread([&]() {
            for (long i = 0; !g_stop; i++) {
                cv::Mat f;
                if (!cap.read(f) || f.empty())
                    break;
                double due = ms_since(t_begin);
                if (!cam) {
                    due = i * 1000.0 / fps_src;
                    const double wait = due - ms_since(t_begin);
                    if (wait > 0)
                        std::this_thread::sleep_for(std::chrono::duration<double, std::milli>(wait));
                }
                slot.put(f, due);
            }
            slot.close();
        });
    }

    while (!g_stop && (max_frames <= 0 || frames < max_frames)) {
        auto t = Clock::now();
        double due = 0;
        if (threaded) {
            if (!slot.take(frame, due))
                break;
        } else if (!cap.read(frame) || frame.empty()) {
            break;
        }
        const double t_read = ms_since(t);

        t = Clock::now();
        if (frame.cols != lb_w || frame.rows != lb_h) {
            lb = make_letterbox(frame.cols, frame.rows);
            lb_w = frame.cols;
            lb_h = frame.rows;
            canvas.setTo(cv::Scalar(114, 114, 114));
        }
        preprocess(frame, lb, canvas, resized);
        const double t_pre = ms_since(t);

        t = Clock::now();
        if (net.network_run() != 0) {
            std::fprintf(stderr, "NPU chay loi o khung %d\n", frames);
            rc = 1;
            break;
        }
        output_info_s outs[kNumOutput];
        net.get_output_fp_nocopy(outs);
        const double t_npu = ms_since(t);

        if (frames == 0) {
            for (int s = 0; s < 3; s++) {
                const int n = (kInputW / kStrides[s]) * (kInputH / kStrides[s]);
                if (outs[s].length != 4 * n || outs[3 + s].length != kNumClass * n) {
                    std::fprintf(stderr, "Dau ra NPU khong dung dang mong doi (stride %d: %d, %d)\n",
                                 kStrides[s], outs[s].length, outs[3 + s].length);
                    rc = 1;
                }
            }
            if (rc)
                break;
        }

        t = Clock::now();
        float *out[kNumOutput];
        for (int k = 0; k < kNumOutput; k++)
            out[k] = outs[k].ptr;
        decode(out, tp.low, logit_min, dets);
        nms(dets, 0.45f);
        to_frame(dets, lb, frame.cols, frame.rows);
        // Thoi diem cua khung: -rt/camera theo luc khung den; doc file thuong theo so thu tu khung
        const double t_sec = threaded ? due / 1000.0 : frames / fps_src;
        tracker.set_frame_size(frame.cols, frame.rows);
        tracker.update(dets, t_sec);
        const std::vector<const Track *> tracks = tracker.active();
        const double t_post = ms_since(t);

        if (threaded) {
            // Do tre: tu luc khung "den" toi luc co ket qua nhan xe
            const double lat = ms_since(t_begin) - due;
            sum_lat += lat;
            max_lat = std::max(max_lat, lat);
        }

        frames++;
        sum_read += t_read;
        sum_pre += t_pre;
        sum_npu += t_npu;
        sum_post += t_post;
        total_dets += (long)tracks.size();
        if (!tracks.empty())
            frames_with_veh++;

        std::vector<VehiclePose> poses;
        if (map_on)
            poses = zmap.locate(tracks, frame.cols, frame.rows);

        if (verbose) {
            std::printf("khung %d (%.2f s): %zu xe", frames, t_sec, tracks.size());
            for (const Track *tr : tracks) {
                std::printf(" | #%d %s %.0f%% [%.0f,%.0f,%.0f,%.0f]", tr->id, kVehicleNames[tr->cls],
                            tr->score * 100.f, tr->box.x, tr->box.y, tr->box.x + tr->box.width,
                            tr->box.y + tr->box.height);
                if (tr->tau_valid)
                    std::printf(" tau=%.2f", tr->tau);
                for (const VehiclePose &v : poses)
                    if (v.id == tr->id) {  // thu luong: met chua hieu chuan
                        std::printf(" Z=%.1f X=%.1f", v.z_rear, v.x_center);
                        for (int z = 0; z < ZONE_COUNT; z++)
                            if (v.in_zone[z])
                                std::printf(" trong:%s", BlindZoneMap::zone_name(z));
                    }
            }
            std::printf("\n");
        }

        t = Clock::now();
        if (http_port > 0) {
            draw(frame, tracks, fps_now);
            if (map_on)
                zmap.draw(frame, poses);
            server.publish(frame);
        }
        if (!out_path.empty()) {
            if (http_port <= 0) {
                draw(frame, tracks, fps_now);
                if (map_on)
                    zmap.draw(frame, poses);
            }
            if (!writer.isOpened()) {
                const double fps = src_fps > 1 ? src_fps : 25.0;
                if (!writer.open(out_path, cv::VideoWriter::fourcc('m', 'p', '4', 'v'), fps, frame.size())) {
                    std::fprintf(stderr, "Khong tao duoc file video ra: %s\n", out_path.c_str());
                    rc = 1;
                    break;
                }
            }
            writer.write(frame);
        }
        sum_out += ms_since(t);

        if (frames % 30 == 0) {
            fps_now = 30.0 * 1000.0 / ms_since(t_window);
            t_window = Clock::now();
            std::printf("[%d khung] FPS %.1f | %s %.1f, co anh %.1f, NPU %.1f, xu ly sau %.1f ms (trung binh)",
                        frames, fps_now, threaded ? "cho khung" : "doc", sum_read / frames, sum_pre / frames,
                        sum_npu / frames, sum_post / frames);
            if (threaded)
                std::printf(" | tre %.0f ms, bo %ld khung", sum_lat / frames, slot.dropped());
            std::printf("\n");
            std::fflush(stdout);
        }
    }

    const double elapsed = ms_since(t_begin);
    g_stop = true;
    if (reader.joinable())
        reader.join();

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
        const long produced = slot.produced();
        std::printf("Gia lap camera: nguon phat %ld khung, xu ly %d, bo %ld (%.0f%%)\n", produced, frames,
                    slot.dropped(), produced ? 100.0 * slot.dropped() / produced : 0.0);
        std::printf("Do tre (khung den -> co ket qua): trung binh %.0f ms, lon nhat %.0f ms\n", sum_lat / frames,
                    max_lat);
    } else {
        const double core = (sum_read + sum_pre + sum_npu + sum_post) / frames;
        std::printf("FPS khong tinh ghi video: %.1f\n", 1000.0 / core);
    }
    return rc;
}
