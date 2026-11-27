/*
 * vision_message.hpp
 *
 * Dung goi tin vision gui cho cac module khac. Day la HOP DONG, mo ta day du o
 * vision/hop_dong.py va muc "Dau ra" cua vision/README.md. Doi truong nao thi sua ca hai, cung commit,
 * doi nghia/xoa truong thi tang kVersion.
 */
#ifndef VISION_MESSAGE_HPP
#define VISION_MESSAGE_HPP

#include <string>
#include <vector>

#include "risk/risk_scorer.hpp"
#include "tracking/tracker.hpp"

struct VisionStatus {
    long seq = 0;          // so thu tu goi, tang 1 moi goi
    bool cam_ok = false;   // JSON "ok". false: dang KHONG thay gi, khong duoc hieu la "khong co xe"
    double fps = 0;        // toc do xu ly hien tai
    double tre_ms = -1;    // do tre khung den -> co ket qua; -1 khi khong do (doc file tung khung)
    int anh_w = 0, anh_h = 0;
    std::string anh_canh_bao;  // ten file anh chup luc vua len muc 2+, rong = khong co
};

namespace vision_message {
const int kVersion = 1;
// Mot dong JSON, khong xuong dong ben trong. risk: cung thu tu voi tracks; nullptr = chua tinh duoc
// (muc_trai / muc_phai la null).
std::string build(const VisionStatus &st, const std::vector<const Track *> &tracks, const RiskResult *risk);
}  // namespace vision_message

#endif
