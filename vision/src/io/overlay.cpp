#include "overlay.hpp"

#include <opencv2/imgproc.hpp>

#include <algorithm>
#include <cstdio>

#include "detector/yolo26_npu.hpp"  // kVehicleNames, kVehicleColors

void draw_tracks(cv::Mat &img, const std::vector<const Track *> &tracks, double fps)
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

void draw_risk(cv::Mat &img, const std::vector<const Track *> &tracks, const RiskResult &risk)
{
    static const cv::Scalar kLevel[4] = {cv::Scalar(80, 200, 80), cv::Scalar(0, 230, 255), cv::Scalar(0, 140, 255),
                                         cv::Scalar(40, 40, 255)};
    const int bar = std::max(12, img.cols / 60);
    for (int s = 0; s < 2; s++) {
        const int lv = std::min(std::max(risk.level[s], 0), 3);
        const cv::Rect r(s == 0 ? 0 : img.cols - bar, 0, bar, img.rows);
        cv::Mat roi = img(r);
        cv::Mat fill(roi.size(), roi.type(), kLevel[lv]);
        cv::addWeighted(fill, lv ? 0.75 : 0.35, roi, lv ? 0.25 : 0.65, 0, roi);
        char t[24];
        std::snprintf(t, sizeof(t), "%s%d", risk.holding[s] ? "giu " : "", lv);
        const int x = s == 0 ? bar + 6 : img.cols - bar - (risk.holding[s] ? 90 : 40);
        cv::putText(img, t, cv::Point(x, img.rows / 2), cv::FONT_HERSHEY_SIMPLEX, 1.2, kLevel[lv], 3);
    }
    if (risk.vehicles.size() != tracks.size())
        return;
    for (size_t i = 0; i < tracks.size(); i++) {
        const VehicleRisk &v = risk.vehicles[i];
        if (v.zone.empty())
            continue;
        char t[48];
        if (v.dwell_s >= 0)
            std::snprintf(t, sizeof(t), "%s %.1fs muc %d", v.zone.c_str(), v.dwell_s, v.level);
        else
            std::snprintf(t, sizeof(t), "%s muc %d", v.zone.c_str(), v.level);
        const cv::Rect2f &b = tracks[i]->box;
        const int lv = std::min(std::max(v.level, 0), 3);
        cv::putText(img, t, cv::Point((int)b.x + 4, (int)(b.y + b.height) - 8), cv::FONT_HERSHEY_SIMPLEX, 0.8,
                    kLevel[lv], 2);
    }
}

