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

