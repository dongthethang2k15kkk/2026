#include "camera_source.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdlib>
#include <vector>

namespace {

using Clock = std::chrono::steady_clock;

bool all_digits(const std::string &s)
{
    return !s.empty() && std::all_of(s.begin(), s.end(), ::isdigit);
}

bool is_network(const std::string &url) { return url.find("://") != std::string::npos; }

long long now_ns()
{
    return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now().time_since_epoch()).count();
}

}  // namespace

bool CameraSource::is_live(const std::string &url)
{
    return all_digits(url) || url.rfind("/dev/video", 0) == 0 || is_network(url);
}

CameraSource::~CameraSource() { stop(); }

bool CameraSource::open_capture(std::string *err)
{
    const std::string &url = cfg_.url;
    bool ok;
    if (all_digits(url)) {
        ok = cap_.open(std::atoi(url.c_str()), cv::CAP_V4L2);
    } else if (url.rfind("/dev/video", 0) == 0) {
        ok = cap_.open(url, cv::CAP_V4L2);
    } else if (network_) {
        // Co han thoi gian: camera chet thi read() tra loi sau read_timeout_ms thay vi treo mai
        const std::vector<int> params = {cv::CAP_PROP_OPEN_TIMEOUT_MSEC, cfg_.open_timeout_ms,
                                         cv::CAP_PROP_READ_TIMEOUT_MSEC, cfg_.read_timeout_ms};
        ok = cap_.open(url, cv::CAP_FFMPEG, params);
    } else {
        ok = cap_.open(url);
    }
    if (!ok || !cap_.isOpened()) {
        cap_.release();
        if (err)
            *err = "khong mo duoc nguon video: " + url;
        return false;
    }
    if (live_)
        cap_.set(cv::CAP_PROP_BUFFERSIZE, 1);
    return true;
}

bool CameraSource::open(const CameraConfig &cfg, std::string *err)
{
    cfg_ = cfg;
    live_ = is_live(cfg.url);
    network_ = is_network(cfg.url);
    if (live_)
        cfg_.realtime = false;  // camera that luon chay theo thoi gian that
    // RTSP qua TCP: chong vo hinh khi xe rung (testcam.py). Dat tu ngoai thi giu cua nguoi dung.
    if (cfg.url.rfind("rtsp://", 0) == 0)
        setenv("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp", 0);

    if (!open_capture(err)) {
        // Camera that: tren xe camera IP thuong khoi dong cham hon Pi. Khong thoat, luong doc
        // se thu lai lien tuc (cam_ok = false trong luc cho). File thi bao loi ngay.
        return live_;
    }
    width_ = (int)cap_.get(cv::CAP_PROP_FRAME_WIDTH);
    height_ = (int)cap_.get(cv::CAP_PROP_FRAME_HEIGHT);
    fps_ = cap_.get(cv::CAP_PROP_FPS);
    frame_count_ = (long)cap_.get(cv::CAP_PROP_FRAME_COUNT);

    if (cfg.start_s > 0 && !live_ && fps_ > 1) {
        cap_.set(cv::CAP_PROP_POS_FRAMES, std::floor(cfg.start_s * fps_));
        start_frame_ = (long)cap_.get(cv::CAP_PROP_POS_FRAMES);
    }
    return true;
}

void CameraSource::start()
{
    t0_ = Clock::now();
    last_ok_ns_ = cap_.isOpened() ? now_ns() : 0;  // chua mo duoc camera: cam_ok = false ngay
    if (live_)
        reader_ = std::thread(&CameraSource::reader_live, this);
    else if (cfg_.realtime)
        reader_ = std::thread(&CameraSource::reader_file, this);
}

void CameraSource::put(const cv::Mat &f, Clock::time_point arrived, double t)
{
    std::lock_guard<std::mutex> lk(m_);
    if (has_)
        st_.dropped++;
    slot_.bgr = f;
    slot_.t = t;
    slot_.seq = seq_++;
    slot_.arrived = arrived;
    has_ = true;
    st_.produced++;
    cv_.notify_one();
}

// Gia lap camera bang file: khung i "den" luc i / fps
void CameraSource::reader_file()
{
    const double fps = fps_ > 1 ? fps_ : 30.0;
    for (long i = 0; !stop_; i++) {
        cv::Mat f;
        if (!cap_.read(f) || f.empty())
            break;
        const auto due = t0_ + std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(i / fps));
        std::this_thread::sleep_until(due);
        put(f, due, i / fps);
    }
    std::lock_guard<std::mutex> lk(m_);
    closed_ = true;
    cv_.notify_one();
}

// Camera that: doc mai, rot thi noi lai voi thoi gian cho tang dan
void CameraSource::reader_live()
{
    double backoff = cfg_.reconnect_min_s;
    while (!stop_) {
        if (!cap_.isOpened()) {
            // Cho tung 50 ms de dung lai ngay khi stop()
            const auto until = Clock::now() + std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(backoff));
            while (!stop_ && Clock::now() < until)
                std::this_thread::sleep_for(std::chrono::milliseconds(50));
            if (stop_)
                break;
            if (open_capture(nullptr)) {
                std::lock_guard<std::mutex> lk(m_);
                st_.reconnects++;
                backoff = cfg_.reconnect_min_s;
            } else {
                backoff = std::min(backoff * 2, cfg_.reconnect_max_s);
            }
            continue;
        }
        cv::Mat f;
        if (!cap_.read(f) || f.empty()) {
            cap_.release();  // rot luong: vong sau se noi lai
            continue;
        }
        const auto now = Clock::now();
        last_ok_ns_ = now_ns();
        put(f, now, std::chrono::duration<double>(now - t0_).count());
    }
    cap_.release();
    std::lock_guard<std::mutex> lk(m_);
    closed_ = true;
    cv_.notify_one();
}

CameraSource::Status CameraSource::next(Frame &out, int timeout_ms)
{
    if (!threaded()) {
        // File doc tung khung: thoi diem theo so thu tu khung
        if (!cap_.read(out.bgr) || out.bgr.empty())
            return END;
        const double fps = fps_ > 1 ? fps_ : 30.0;
        out.seq = seq_++;
        out.t = out.seq / fps;
        out.arrived = Clock::now();
        std::lock_guard<std::mutex> lk(m_);
        st_.produced++;
        return OK;
    }
    std::unique_lock<std::mutex> lk(m_);
    cv_.wait_for(lk, std::chrono::milliseconds(timeout_ms), [this] { return has_ || closed_; });
    if (!has_)
        return closed_ ? END : TIMEOUT;
    out.bgr = slot_.bgr;
    slot_.bgr.release();
    out.t = slot_.t;
    out.seq = slot_.seq;
    out.arrived = slot_.arrived;
    has_ = false;
    return OK;
}

bool CameraSource::healthy() const
{
    if (!live_)
        return true;
    return (now_ns() - last_ok_ns_.load()) < (long long)(cfg_.stale_s * 1e9);
}

CameraStats CameraSource::stats()
{
    std::lock_guard<std::mutex> lk(m_);
    return st_;
}

void CameraSource::stop()
{
    stop_ = true;
    if (reader_.joinable())
        reader_.join();
}
