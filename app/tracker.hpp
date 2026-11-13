/*
 * tracker.hpp
 *
 * Theo doi xe kieu ByteTrack (dac ta 0.2, muc 2):
 *  - Kalman tren khung anh (tam, ti le rong/cao, chieu cao + van toc), buoc thoi gian theo thoi diem that.
 *  - Ghep 3 luot theo IoU: khung chac voi xe dang theo/vua mat dau; khung yeu voi xe dang theo;
 *    khung chac con lai voi xe moi thay o khung truoc.
 *  - Xe moi phai khop 2 khung lien tiep moi duoc cap ID. Mat dau qua max_lost_s thi xoa.
 *  - Nhan xe bo phieu theo thoi gian: car so voi nhom xe lon (bus + truck).
 */
#ifndef TRACKER_HPP
#define TRACKER_HPP

#include <opencv2/core.hpp>
#include <opencv2/video/tracking.hpp>

#include <vector>

// Lop xe dung chung: 0 car, 1 bus, 2 truck
struct Detection {
    cv::Rect2f box;
    int cls;
    float score;
};

struct Track {
    int id = 0;               // 0: chua duoc cap ID (chua xac nhan)
    cv::Rect2f box;           // khung sau loc Kalman
    int cls = 0;              // nhan sau bo phieu
    float score = 0.f;        // diem khung khop gan nhat
    float votes[3] = {0, 0, 0};
    int hits = 0;             // so lan khop
    double t_first = 0;       // thoi diem duoc cap ID (s)
    double t_last = 0;        // thoi diem khop gan nhat (s)
    double t_pred = 0;        // thoi diem cua trang thai Kalman hien tai (s)
    bool confirmed = false;
    bool updated = false;     // co khop o khung hien tai khong
    bool lost = false;        // da xac nhan nhung khung truoc khong khop
    cv::KalmanFilter kf;
};

class ByteTracker
{
public:
    struct Params {
        float high = 0.4f;        // khung chac
        float low = 0.1f;         // khung yeu (duoi muc nay da bi loai tu luc giai ma)
        float new_track = 0.5f;   // diem toi thieu de mo xe moi
        float iou_high = 0.2f;    // luot 1
        float iou_low = 0.5f;     // luot 2
        float iou_new = 0.3f;     // luot 3
        float center_gate = 0.5f; // luot 1b: tam lech < center_gate * chieu cao khung
        float size_ratio = 1.5f;  // luot 1b: chieu cao hai khung chenh khong qua 1,5 lan
        double max_lost_s = 1.0;  // giu ID khi mat dau
        float vote_decay = 0.9f;  // giam phieu cu moi lan khop
    };

    ByteTracker() : ByteTracker(Params()) {}
    explicit ByteTracker(const Params &p) : p_(p) {}

    // dets: moi khung sau NMS, ke ca khung diem thap. t: thoi diem cua khung hinh (giay).
    void update(const std::vector<Detection> &dets, double t);

    // Cac xe da co ID va khop o khung hien tai
    std::vector<const Track *> active() const;

    int ids_issued() const { return next_id_ - 1; }

    // Ket thuc: tinh thoi gian song cho cac xe con lai
    void finish();

    // Thoi gian song (s) cua cac xe da ket thuc, de danh gia ID co ben khong
    const std::vector<double> &finished_lifetimes() const { return lifetimes_; }

private:
    void init_track(Track &tr, const Detection &d, double t);
    void predict(Track &tr, double t);
    void correct(Track &tr, const Detection &d, double t);

    Params p_;
    std::vector<Track> tracks_;
    int next_id_ = 1;
    bool first_frame_ = true;
    std::vector<double> lifetimes_;
};

#endif
