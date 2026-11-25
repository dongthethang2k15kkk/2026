#include "vision_message.hpp"

#include <chrono>
#include <cmath>
#include <cstdio>

#include "detector/yolo26_npu.hpp"  // kVehicleNames

namespace vision_message {

std::string build(const VisionStatus &st, const std::vector<const Track *> &tracks)
{
    // t: dong ho CLOCK_MONOTONIC (giay), cung dong ho voi time.monotonic() cua Python,
    // de ben nhan tinh duoc goi da cu bao lau
    const double t = std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
    char buf[256];
    std::string s;
    s.reserve(256 + tracks.size() * 96);
    std::snprintf(buf, sizeof(buf),
                  "{\"v\":%d,\"src\":\"vision\",\"seq\":%ld,\"t\":%.3f,\"cam_ok\":%s,\"fps\":%.1f,\"tre_ms\":%.0f,"
                  "\"anh\":[%d,%d],\"muc_trai\":null,\"muc_phai\":null,\"xe\":[",
                  kVersion, st.seq, t, st.cam_ok ? "true" : "false", st.fps, st.tre_ms, st.anh_w, st.anh_h);
    s += buf;
    if (st.cam_ok) {
        bool first = true;
        for (const Track *tr : tracks) {
            std::snprintf(buf, sizeof(buf), "%s{\"id\":%d,\"lop\":\"%s\",\"diem\":%.2f,\"khung\":[%.0f,%.0f,%.0f,%.0f],\"tau\":",
                          first ? "" : ",", tr->id, kVehicleNames[tr->cls], tr->score, tr->box.x, tr->box.y,
                          tr->box.x + tr->box.width, tr->box.y + tr->box.height);
            s += buf;
            if (tr->tau_valid && std::isfinite(tr->tau)) {
                std::snprintf(buf, sizeof(buf), "%.2f}", tr->tau);
                s += buf;
            } else {
                s += "null}";
            }
            first = false;
        }
    }
    s += "]}";
    return s;
}

}  // namespace vision_message
