/*
 * camera_source.hpp
 *
 * Nguon khung hinh cho vision: camera IP (RTSP), camera USB (/dev/videoN) hoac file video.
 * Phan con lai cua chuong trinh chi goi next(), khong can biet nguon la gi.
 *
 *  - Camera (RTSP, /dev/video): luong doc rieng, luon tra khung MOI NHAT (khung cu bi bo).
 *    Mat luong thi tu noi lai, cho tang dan tu reconnect_min_s toi reconnect_max_s.
 *    RTSP di qua TCP (chong vo hinh khi xe rung), cach lam theo testcam/testcam.py.
 *  - File video, realtime = false: doc tung khung, khong bo khung nao (ket qua lap lai duoc, dung de so sanh).
 *  - File video, realtime = true: gia lap camera, khung "den" dung nhip fps cua video, cham thi bo khung.
 *
 * Thoi diem cua khung (Frame::t, giay) la thu tracker dung:
 *  - camera, gia lap camera: luc khung den, tinh tu luc start();
 *  - file doc tung khung: so thu tu khung / fps.
 */
#ifndef CAMERA_SOURCE_HPP
#define CAMERA_SOURCE_HPP

#include <opencv2/core.hpp>
#include <opencv2/videoio.hpp>

#include <atomic>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <string>
#include <thread>

struct CameraConfig {
    std::string url;               // rtsp://..., /dev/video0, 0, hoac duong dan file .mp4
    bool realtime = false;         // chi cho file: gia lap camera
    double start_s = 0;            // chi cho file: bat dau tu giay nay
    double stale_s = 1.0;          // camera: qua so giay nay khong co khung moi thi healthy() = false
    int open_timeout_ms = 5000;    // camera mang: cho mo luong toi da
    int read_timeout_ms = 2000;    // camera mang: cho mot khung toi da, qua thi coi la rot
    double reconnect_min_s = 0.5;  // camera: cho truoc lan noi lai dau tien
    double reconnect_max_s = 5.0;  // camera: cho toi da giua hai lan noi lai
};

struct Frame {
    cv::Mat bgr;
    double t = 0;                                   // giay, xem dau file
    long seq = 0;                                   // so thu tu khung nhan duoc (tu 0)
    std::chrono::steady_clock::time_point arrived;  // luc khung den, de do do tre
};

struct CameraStats {
    long produced = 0;    // so khung nguon da phat
    long dropped = 0;     // so khung bi bo vi xu ly khong kip
    long reconnects = 0;  // so lan phai noi lai
};

class CameraSource
{
public:
    enum Status { OK, TIMEOUT, END };

    ~CameraSource();

    // Mo nguon. File mo khong duoc thi tra false va ghi *err.
    // Camera mo khong duoc van tra true (opened() = false): luong doc se thu lai lien tuc.
    bool open(const CameraConfig &cfg, std::string *err);
    bool opened() { return cap_.isOpened(); }  // chi goi truoc start()
    // Bat dau dem gio va chay luong doc (neu can). Goi ngay truoc vong xu ly.
    void start();
    // Lay khung tiep theo. Camera: cho toi da timeout_ms, khong co khung thi TIMEOUT.
    // File: het video thi END.
    Status next(Frame &out, int timeout_ms);
    void stop();

    bool live() const { return live_; }          // camera that (khong phai file)
    bool threaded() const { return live_ || cfg_.realtime; }
    bool healthy() const;                        // camera dang co hinh
    CameraStats stats();

    // Thong tin luc mo
    int width() const { return width_; }
    int height() const { return height_; }
    double fps() const { return fps_; }
    long frame_count() const { return frame_count_; }
    long start_frame() const { return start_frame_; }

    static bool is_live(const std::string &url);

private:
    bool open_capture(std::string *err);
    void reader_file();
    void reader_live();
    void put(const cv::Mat &f, std::chrono::steady_clock::time_point arrived, double t);

    CameraConfig cfg_;
    bool live_ = false;
    bool network_ = false;
    cv::VideoCapture cap_;
    int width_ = 0, height_ = 0;
    double fps_ = 0;
    long frame_count_ = 0, start_frame_ = 0;

    std::chrono::steady_clock::time_point t0_;
    std::thread reader_;
    std::atomic<bool> stop_{false};
    std::atomic<long long> last_ok_ns_{0};  // luc co khung gan nhat (steady clock, ns)

    // O chua mot khung moi nhat: luong doc ghi vao, luong xu ly lay ra
    std::mutex m_;
    std::condition_variable cv_;
    Frame slot_;
    bool has_ = false, closed_ = false;
    long seq_ = 0;
    CameraStats st_;
};

#endif
