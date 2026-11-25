#include "yolo26_npu.hpp"

#include <opencv2/imgproc.hpp>

#include <algorithm>
#include <chrono>
#include <cmath>

#include "npulib.h"

const char *const kVehicleNames[3] = {"car", "bus", "truck"};
const cv::Scalar kVehicleColors[3] = {cv::Scalar(0, 200, 0), cv::Scalar(0, 160, 255), cv::Scalar(0, 0, 230)};

namespace {

const int kInputW = 640;
const int kInputH = 640;
const int kNumClass = 80;
const int kNumOutput = 6;
const int kStrides[3] = {8, 16, 32};

using Clock = std::chrono::steady_clock;
double ms_since(Clock::time_point t)
{
    return std::chrono::duration<double, std::milli>(Clock::now() - t).count();
}

// Thong so co anh giu ti le roi dem vien ve 640x640
struct Letterbox {
    float scale;
    int left, top, w, h;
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
void decode(float *const *out, float thr, float logit_min, std::vector<Detection> &dets)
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
void nms(std::vector<Detection> &dets, float iou_thr)
{
    std::sort(dets.begin(), dets.end(), [](const Detection &a, const Detection &b) { return a.score > b.score; });
    std::vector<Detection> keep;
    for (const Detection &a : dets) {
        bool ok = true;
        for (const Detection &b : keep) {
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
void to_frame(std::vector<Detection> &dets, const Letterbox &lb, int w, int h)
{
    for (Detection &d : dets) {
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

}  // namespace

struct Yolo26Npu::Impl {
    NpuUint npu;      // khai bao truoc net: huy sau net
    NetworkItem net;
    std::vector<char> model_path;
    cv::Mat canvas, resized;
    Letterbox lb{1.f, 0, 0, 0, 0};
    int lb_w = -1, lb_h = -1;
    bool checked = false;
};

Yolo26Npu::Yolo26Npu() : p_(new Impl) {}
Yolo26Npu::~Yolo26Npu() = default;

bool Yolo26Npu::load(const std::string &model_path, std::string *err)
{
    Impl &p = *p_;
    if (p.npu.npu_init() != 0) {
        *err = "Khoi tao NPU that bai";
        return false;
    }
    p.model_path.assign(model_path.begin(), model_path.end());
    p.model_path.push_back('\0');
    if (p.net.network_create(p.model_path.data(), 0) != 0 || p.net.network_prepare() != 0) {
        *err = "Nap model that bai: " + model_path;
        return false;
    }
    if (p.net.get_output_cnt() != kNumOutput) {
        *err = "Model co " + std::to_string(p.net.get_output_cnt()) + " dau ra, chuong trinh can ban 6 dau ra";
        return false;
    }
    void *in_ptr = nullptr;
    unsigned int in_size = 0;
    p.net.get_network_input_buff_info(0, &in_ptr, &in_size);
    if (!in_ptr || in_size < (unsigned)(kInputW * kInputH * 3)) {
        *err = "Bo dem dau vao NPU khong dung kich thuoc (" + std::to_string(in_size) + " byte)";
        return false;
    }
    if (p.net.network_input_output_set() != 0) {
        *err = "Gan bo dem vao/ra cho NPU that bai";
        return false;
    }
    p.canvas = cv::Mat(kInputH, kInputW, CV_8UC3, in_ptr);
    return true;
}

bool Yolo26Npu::detect(const cv::Mat &bgr, float thr, std::vector<Detection> &out, DetectTiming *timing,
                       std::string *err)
{
    Impl &p = *p_;
    DetectTiming tm;

    auto t = Clock::now();
    if (bgr.cols != p.lb_w || bgr.rows != p.lb_h) {
        p.lb = make_letterbox(bgr.cols, bgr.rows);
        p.lb_w = bgr.cols;
        p.lb_h = bgr.rows;
        p.canvas.setTo(cv::Scalar(114, 114, 114));
    }
    preprocess(bgr, p.lb, p.canvas, p.resized);
    tm.pre_ms = ms_since(t);

    t = Clock::now();
    if (p.net.network_run() != 0) {
        *err = "NPU chay loi";
        return false;
    }
    output_info_s outs[kNumOutput];
    p.net.get_output_fp_nocopy(outs);
    tm.npu_ms = ms_since(t);

    if (!p.checked) {
        for (int s = 0; s < 3; s++) {
            const int n = (kInputW / kStrides[s]) * (kInputH / kStrides[s]);
            if (outs[s].length != 4 * n || outs[3 + s].length != kNumClass * n) {
                *err = "Dau ra NPU khong dung dang mong doi (stride " + std::to_string(kStrides[s]) + ": " +
                       std::to_string(outs[s].length) + ", " + std::to_string(outs[3 + s].length) + ")";
                return false;
            }
        }
        p.checked = true;
    }

    t = Clock::now();
    // Logit nho nhat de diem con co the vuot nguong: gop 2 lop bus + truck
    // can it nhat mot lop dat 1 - sqrt(1 - thr) (nho hon thr cua car)
    const float p_min = 1.f - std::sqrt(1.f - thr);
    const float logit_min = std::log(p_min / (1.f - p_min));
    float *o[kNumOutput];
    for (int k = 0; k < kNumOutput; k++)
        o[k] = outs[k].ptr;
    decode(o, thr, logit_min, out);
    nms(out, 0.45f);
    to_frame(out, p.lb, bgr.cols, bgr.rows);
    tm.decode_ms = ms_since(t);

    if (timing)
        *timing = tm;
    return true;
}
