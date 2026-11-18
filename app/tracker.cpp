#include "tracker.hpp"

#include <algorithm>
#include <cmath>
#include <tuple>

namespace {

// Do nhieu theo ti le chieu cao khung, nhu DeepSORT/ByteTrack. Tinh theo "khung hinh"
// o 30 fps; buoc thoi gian that duoc doi ra so khung danh nghia.
const double kNominalFps = 30.0;
const float kStdPos = 1.f / 20.f;
const float kStdVel = 1.f / 160.f;

cv::Rect2f state_to_box(const cv::Mat &x)
{
    const float cx = x.at<float>(0), cy = x.at<float>(1);
    const float a = std::max(x.at<float>(2), 0.05f);
    const float h = std::max(x.at<float>(3), 1.f);
    const float w = a * h;
    return cv::Rect2f(cx - w / 2, cy - h / 2, w, h);
}

cv::Mat box_to_meas(const cv::Rect2f &b)
{
    return (cv::Mat_<float>(4, 1) << b.x + b.width / 2, b.y + b.height / 2, b.width / std::max(b.height, 1.f),
            b.height);
}

float iou(const cv::Rect2f &a, const cv::Rect2f &b)
{
    const float inter = (a & b).area();
    const float uni = a.area() + b.area() - inter;
    return uni > 0.f ? inter / uni : 0.f;
}

cv::Mat diag(const float (&v)[8], int n)
{
    cv::Mat m = cv::Mat::zeros(n, n, CV_32F);
    for (int i = 0; i < n; i++)
        m.at<float>(i, i) = v[i];
    return m;
}

// Dat lai trang thai Kalman ve khung `box`, van toc 0, do khong chac ban dau nhu xe moi
void reset_state(Track &tr, const cv::Rect2f &box)
{
    const float h = std::max(box.height, 1.f);
    cv::Mat z = box_to_meas(box);
    tr.kf.statePost = cv::Mat::zeros(8, 1, CV_32F);
    z.copyTo(tr.kf.statePost.rowRange(0, 4));
    const float sp = 2 * kStdPos * h, sv = 10 * kStdVel * h;
    const float var[8] = {sp * sp, sp * sp, 1e-4f, sp * sp, sv * sv, sv * sv, 1e-10f, sv * sv};
    tr.kf.errorCovPost = diag(var, 8);
}

}  // namespace

bool ByteTracker::touches_edge(const cv::Rect2f &b) const
{
    if (fw_ <= 0 || fh_ <= 0)
        return false;
    const float m = p_.edge_margin * fw_;
    return b.x <= m || b.y <= m || b.x + b.width >= fw_ - m || b.y + b.height >= fh_ - m;
}

// tau = h / (dh/dt) = 1 / (d ln h / dt). Chi dung cac khung thay tron chieu cao xe (canh tren va canh
// duoi khong cham mep anh); khung cham mep thi bo lich su cu vi chieu cao bi cat.
void ByteTracker::update_tau(Track &tr, double t)
{
    tr.tau_valid = false;
    const float m = p_.edge_margin * fw_;
    const bool full_height = fw_ <= 0 || fh_ <= 0 || (tr.box.y > m && tr.box.y + tr.box.height < fh_ - m);
    if (!full_height) {
        tr.h_hist.clear();
        return;
    }
    tr.h_hist.emplace_back(t, std::log(std::max(tr.box.height, 1.f)));
    while (t - tr.h_hist.front().first > p_.tau_window_s)
        tr.h_hist.pop_front();
    const int n = (int)tr.h_hist.size();
    if (n < p_.tau_min_samples || t - tr.h_hist.front().first < p_.tau_min_span_s)
        return;

    double mt = 0, my = 0;
    for (const auto &s : tr.h_hist) {
        mt += s.first;
        my += s.second;
    }
    mt /= n;
    my /= n;
    double sxy = 0, sxx = 0;
    for (const auto &s : tr.h_hist) {
        sxy += (s.first - mt) * (s.second - my);
        sxx += (s.first - mt) * (s.first - mt);
    }
    if (sxx <= 0)
        return;
    const double slope = sxy / sxx;  // 1/giay
    if (slope <= 0)
        return;  // khung khong phinh: xe khong tien lai
    const double tau = 1.0 / slope;
    if (tau > p_.tau_max_s)
        return;
    tr.tau = (float)tau;
    tr.tau_valid = true;
}

void ByteTracker::init_track(Track &tr, const Detection &d, double t)
{
    tr.kf.init(8, 4, 0, CV_32F);
    tr.kf.measurementMatrix = cv::Mat::eye(4, 8, CV_32F);
    reset_state(tr, d.box);
    tr.det_box = d.box;
    tr.at_edge = false;
    tr.t_pred = t;
    tr.box = d.box;
    tr.cls = d.cls;
    tr.score = d.score;
    tr.votes[0] = tr.votes[1] = tr.votes[2] = 0.f;
    tr.votes[d.cls] = d.score;
    tr.hits = 1;
    tr.t_last = t;
    tr.updated = true;
    tr.lost = false;
    tr.h_hist.clear();
    update_tau(tr, t);
}

void ByteTracker::predict(Track &tr, double t)
{
    const double dtf = (t - tr.t_pred) * kNominalFps;
    if (dtf <= 0)
        return;
    if (tr.at_edge) {  // xe roi anh o mep: khong ngoai suy, cho xe hien lai tai cho cu
        tr.t_pred = t;
        return;
    }
    cv::Mat F = cv::Mat::eye(8, 8, CV_32F);
    for (int i = 0; i < 4; i++)
        F.at<float>(i, i + 4) = (float)dtf;
    const float h = std::max(tr.kf.statePost.at<float>(3), 1.f);
    const float sp = kStdPos * h, sv = kStdVel * h, k = (float)dtf;
    const float var[8] = {sp * sp * k, sp * sp * k, 1e-4f * k, sp * sp * k,
                          sv * sv * k, sv * sv * k, 1e-10f * k, sv * sv * k};
    tr.kf.transitionMatrix = F;
    tr.kf.processNoiseCov = diag(var, 8);
    tr.kf.predict();  // OpenCV chep statePre sang statePost, nen goi lien tiep duoc khi mat dau
    tr.t_pred = t;
    tr.box = state_to_box(tr.kf.statePost);
}

void ByteTracker::correct(Track &tr, const Detection &d, double t)
{
    const float h = std::max(d.box.height, 1.f);
    const float sp = kStdPos * h;
    const float var[8] = {sp * sp, sp * sp, 1e-2f, sp * sp, 0, 0, 0, 0};
    tr.kf.measurementNoiseCov = diag(var, 4);
    tr.kf.correct(box_to_meas(d.box));
    tr.box = state_to_box(tr.kf.statePost);
    tr.det_box = d.box;
    tr.at_edge = false;
    tr.score = d.score;
    tr.hits++;
    tr.t_last = t;
    tr.updated = true;
    tr.lost = false;
    update_tau(tr, t);

    for (float &v : tr.votes)
        v *= p_.vote_decay;
    tr.votes[d.cls] += d.score;
    if (tr.votes[0] >= tr.votes[1] + tr.votes[2])
        tr.cls = 0;
    else
        tr.cls = tr.votes[1] >= tr.votes[2] ? 1 : 2;
}

void ByteTracker::update(const std::vector<Detection> &dets, double t)
{
    for (Track &tr : tracks_) {
        tr.updated = false;
        predict(tr, t);
    }

    std::vector<int> high, low;
    for (int i = 0; i < (int)dets.size(); i++) {
        if (dets[i].box.height <= 0 || dets[i].box.width <= 0)
            continue;
        (dets[i].score >= p_.high ? high : low).push_back(i);
    }

    // Ghep tham lam theo IoU giam dan. Giu lai cac chi so chua ghep.
    auto match = [&](std::vector<int> &tr_idx, std::vector<int> &det_idx, float thr) {
        std::vector<std::tuple<float, int, int>> pairs;
        for (int a = 0; a < (int)tr_idx.size(); a++)
            for (int b = 0; b < (int)det_idx.size(); b++) {
                const float v = iou(tracks_[tr_idx[a]].box, dets[det_idx[b]].box);
                if (v >= thr)
                    pairs.emplace_back(v, a, b);
            }
        std::sort(pairs.begin(), pairs.end(),
                  [](const std::tuple<float, int, int> &x, const std::tuple<float, int, int> &y) {
                      return std::get<0>(x) > std::get<0>(y);
                  });
        std::vector<bool> tr_used(tr_idx.size(), false), det_used(det_idx.size(), false);
        for (const auto &pr : pairs) {
            const int a = std::get<1>(pr), b = std::get<2>(pr);
            if (tr_used[a] || det_used[b])
                continue;
            tr_used[a] = det_used[b] = true;
            Track &tr = tracks_[tr_idx[a]];
            correct(tr, dets[det_idx[b]], t);
            if (!tr.confirmed) {
                tr.confirmed = true;
                tr.id = next_id_++;
                tr.t_first = t;
            }
        }
        std::vector<int> tr_left, det_left;
        for (int a = 0; a < (int)tr_idx.size(); a++)
            if (!tr_used[a])
                tr_left.push_back(tr_idx[a]);
        for (int b = 0; b < (int)det_idx.size(); b++)
            if (!det_used[b])
                det_left.push_back(det_idx[b]);
        tr_idx.swap(tr_left);
        det_idx.swap(det_left);
    };

    std::vector<int> confirmed, unconfirmed;
    for (int i = 0; i < (int)tracks_.size(); i++)
        (tracks_[i].confirmed ? confirmed : unconfirmed).push_back(i);

    // Luot 1: khung chac voi xe da xac nhan (ca xe vua mat dau)
    match(confirmed, high, p_.iou_high);

    // Luot 2: khung yeu voi xe dang theo (khong tinh xe da mat dau)
    std::vector<int> tracked_left;
    for (int i : confirmed)
        if (!tracks_[i].lost)
            tracked_left.push_back(i);
    match(tracked_left, low, p_.iou_low);

    // Luot 3: khung chac con lai voi xe moi thay o khung truoc -> cap ID
    match(unconfirmed, high, p_.iou_new);

    // Xe moi
    for (int b : high) {
        if (dets[b].score < p_.new_track)
            continue;
        Track tr;
        init_track(tr, dets[b], t);
        if (first_frame_) {
            tr.confirmed = true;
            tr.id = next_id_++;
            tr.t_first = t;
        }
        tracks_.push_back(std::move(tr));
    }
    first_frame_ = false;

    // Danh dau mat dau, xoa xe het han va xe moi khong khop lai
    for (Track &tr : tracks_)
        if (tr.confirmed && !tr.updated) {
            if (!tr.lost && touches_edge(tr.det_box)) {
                // Vua mat dau o mep anh: tra khung ve cho cu (predict da day no di 1 buoc), bo van toc
                tr.at_edge = true;
                reset_state(tr, tr.det_box);
                tr.box = tr.det_box;
            }
            tr.lost = true;
        }
    auto dead = [&](const Track &tr) {
        if (!tr.confirmed)
            return !tr.updated;
        return t - tr.t_last > p_.max_lost_s;
    };
    for (const Track &tr : tracks_)
        if (tr.confirmed && dead(tr))
            lifetimes_.push_back(tr.t_last - tr.t_first);
    tracks_.erase(std::remove_if(tracks_.begin(), tracks_.end(), dead), tracks_.end());
}

std::vector<const Track *> ByteTracker::active() const
{
    std::vector<const Track *> out;
    for (const Track &tr : tracks_)
        if (tr.confirmed && tr.updated)
            out.push_back(&tr);
    return out;
}

void ByteTracker::finish()
{
    for (const Track &tr : tracks_)
        if (tr.confirmed)
            lifetimes_.push_back(tr.t_last - tr.t_first);
    tracks_.clear();
}
