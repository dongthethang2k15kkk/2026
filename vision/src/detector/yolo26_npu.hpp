/*
 * yolo26_npu.hpp
 *
 * Nhan dien xe bang YOLO26s (ban 6 dau ra) tren NPU A733. Chi giu 3 lop: car, bus, truck.
 *
 * Xu ly anh va giai ma dau ra theo demo yolo26 cua Model Zoo
 * (yolov26_6_pre.cpp, yolov26_6_post.cpp). Moi o luoi co 2 diem:
 *   - o to con:  p_car
 *   - xe lon:    1 - (1-p_bus)(1-p_truck)   (gop bus va truck)
 * Lay diem cao hon. NMS khong phan biet car/bus/truck (moi xe mot khung).
 *
 * Cach dung:
 *   Yolo26Npu det;
 *   det.load("model.nb", &err);
 *   det.detect(frame_bgr, nguong_thap, dets, &timing);   // dets: toa do anh goc, da NMS
 */
#ifndef YOLO26_NPU_HPP
#define YOLO26_NPU_HPP

#include <opencv2/core.hpp>

#include <memory>
#include <string>
#include <vector>

#include "tracking/tracker.hpp"  // Detection

// Ten va mau ve theo lop: 0 car, 1 bus, 2 truck
extern const char *const kVehicleNames[3];
extern const cv::Scalar kVehicleColors[3];

struct DetectTiming {
    double pre_ms = 0;     // co anh, doi mau, ghi vao bo dem NPU
    double npu_ms = 0;     // NPU chay
    double decode_ms = 0;  // giai ma, NMS, doi toa do
};

class Yolo26Npu
{
public:
    Yolo26Npu();
    ~Yolo26Npu();

    // Khoi tao NPU va nap model. Sai thi ghi *err.
    bool load(const std::string &model_path, std::string *err);
    // thr: diem thap nhat can giu (nguong khung yeu cua tracker). Loi NPU thi tra false, ghi *err.
    bool detect(const cv::Mat &bgr, float thr, std::vector<Detection> &out, DetectTiming *timing,
                std::string *err);

private:
    struct Impl;
    std::unique_ptr<Impl> p_;
};

#endif
