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

#include <deque>
#include <utility>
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
    cv::Rect2f det_box;       // khung do duoc o lan khop gan nhat (chua loc)
    bool at_edge = false;     // mat dau khi khung cham mep anh: giu nguyen cho cho toi khi xe hien lai
    // Thoi gian toi va cham tu do phinh cua khung (dac ta 0.2, muc 4): tau = h / (dh/dt)
    std::deque<std::pair<double, float>> h_hist;  // (thoi diem, ln chieu cao khung sau loc), cac khung thay tron chieu cao
    float tau = 0.f;          // giay, chi co nghia khi tau_valid
    bool tau_valid = false;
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
        double max_lost_s = 1.0;  // giu ID khi mat dau
        float vote_decay = 0.9f;  // giam phieu cu moi lan khop
        // Xe mat dau khi khung cham mep anh: camera quet nhanh co the dua xe ra ngoai roi dua lai,
        // nen bo ngoai suy van toc va giu khung tai cho cu (dac ta 0.2, muc 6 "chot trang thai").
        float edge_margin = 0.005f;  // ti le chieu rong anh coi la cham mep
        // Thoi gian toi va cham tau: hoi quy tuyen tinh ln(chieu cao khung) theo thoi gian
        double tau_window_s = 0.5;    // cua so (dac ta muc 4)
        int tau_min_samples = 4;      // it nhat bay nhieu khung trong cua so
        double tau_min_span_s = 0.25; // va cach nhau it nhat bay nhieu giay
        float tau_max_s = 30.f;       // tau lon hon muc nay coi nhu khong tien lai (doc do doc be, do nhieu)
    };

    ByteTracker() : ByteTracker(Params()) {}
    explicit ByteTracker(const Params &p) : p_(p) {}

    // Kich thuoc khung hinh (diem anh), de biet khung nao cham mep. Goi truoc update().
    void set_frame_size(int w, int h) { fw_ = w; fh_ = h; }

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

    bool touches_edge(const cv::Rect2f &b) const;
    void update_tau(Track &tr, double t);

    Params p_;
    int fw_ = 0, fh_ = 0;  // 0: chua biet kich thuoc, khong xet mep
    std::vector<Track> tracks_;
    int next_id_ = 1;
    bool first_frame_ = true;
    std::vector<double> lifetimes_;
};

#endif
