/*
 * vision_message.hpp
 *
 * Dung goi tin vision gui cho cac module khac. Day la HOP DONG, mo ta day du o
 * docs/giao_tiep/vision.md. Doi truong nao thi sua ca file do va tang kVersion.
 */
#ifndef VISION_MESSAGE_HPP
#define VISION_MESSAGE_HPP

#include <string>
#include <vector>

#include "tracking/tracker.hpp"

struct VisionStatus {
    long seq = 0;          // so thu tu goi, tang 1 moi goi
    bool cam_ok = false;   // false: dang KHONG thay gi, khong duoc hieu la "khong co xe"
    double fps = 0;        // toc do xu ly hien tai
    double tre_ms = -1;    // do tre khung den -> co ket qua; -1 khi khong do (doc file tung khung)
    int anh_w = 0, anh_h = 0;
};

namespace vision_message {
const int kVersion = 1;
// Mot dong JSON, khong xuong dong ben trong
std::string build(const VisionStatus &st, const std::vector<const Track *> &tracks);
}  // namespace vision_message

#endif
