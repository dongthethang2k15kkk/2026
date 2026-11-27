#include "vision_message.hpp"

#include <chrono>
#include <cmath>
#include <cstdio>

#include "detector/yolo26_npu.hpp"  // kVehicleNames

namespace vision_message {

namespace {

// So hoac null (JSON khong co NaN/Inf)
std::string num(double v, bool valid, const char *fmt)
{
    if (!valid || !std::isfinite(v))
        return "null";
    char b[32];
    std::snprintf(b, sizeof(b), fmt, v);
    return b;
}

std::string str_or_null(const char *s)
{
    // Chi dung cho chuoi cua chinh chuong trinh (ten vung, ben, ten file khong co dau nhay)
    return s && *s ? std::string("\"") + s + "\"" : "null";
}

}  // namespace

std::string build(const VisionStatus &st, const std::vector<const Track *> &tracks, const RiskResult *risk)
{
    // t: dong ho CLOCK_MONOTONIC (giay), cung dong ho voi time.monotonic() cua Python,
    // de ben nhan tinh duoc goi da cu bao lau
    const double t = std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
    const bool has_risk = st.cam_ok && risk && risk->vehicles.size() == tracks.size();
    char buf[320];
    std::string s;
    s.reserve(320 + tracks.size() * 220);
    std::snprintf(buf, sizeof(buf),
                  "{\"v\":%d,\"src\":\"vision\",\"seq\":%ld,\"t\":%.3f,\"ok\":%s,\"fps\":%.1f,\"tre_ms\":%.0f,"
                  "\"anh\":[%d,%d],\"muc_trai\":%s,\"muc_phai\":%s,\"giu_trai\":%s,\"giu_phai\":%s,"
                  "\"anh_canh_bao\":%s,\"xe\":[",
                  kVersion, st.seq, t, st.cam_ok ? "true" : "false", st.fps, st.tre_ms, st.anh_w, st.anh_h,
                  has_risk ? std::to_string(risk->level[0]).c_str() : "null",
                  has_risk ? std::to_string(risk->level[1]).c_str() : "null",
                  has_risk && risk->holding[0] ? "true" : "false", has_risk && risk->holding[1] ? "true" : "false",
                  str_or_null(st.cam_ok ? st.anh_canh_bao.c_str() : nullptr).c_str());
    s += buf;
    if (st.cam_ok) {
        for (size_t i = 0; i < tracks.size(); i++) {
            const Track *tr = tracks[i];
            std::snprintf(buf, sizeof(buf), "%s{\"id\":%d,\"lop\":\"%s\",\"diem\":%.2f,\"khung\":[%.0f,%.0f,%.0f,%.0f],\"tau\":%s",
                          i ? "," : "", tr->id, kVehicleNames[tr->cls], tr->score, tr->box.x, tr->box.y,
                          tr->box.x + tr->box.width, tr->box.y + tr->box.height,
                          num(tr->tau, tr->tau_valid, "%.2f").c_str());
            s += buf;
            if (has_risk) {
                const VehicleRisk &v = risk->vehicles[i];
                std::snprintf(buf, sizeof(buf),
                              ",\"lon\":%s,\"muc\":%d,\"vung\":%s,\"ben\":%s,\"nan_lai_s\":%s,"
                              "\"x_m\":%s,\"z_m\":%s,\"dai_m\":%s,\"rong_m\":%s}",
                              v.large ? "true" : "false", v.level, str_or_null(v.zone.c_str()).c_str(),
                              str_or_null(RiskScorer::side_name(v.side)).c_str(),
                              num(v.dwell_s, v.dwell_s >= 0, "%.2f").c_str(), num(v.x_m, v.has_pose, "%.2f").c_str(),
                              num(v.z_m, v.has_pose, "%.2f").c_str(), num(v.len_m, v.has_pose, "%.1f").c_str(),
                              num(v.wid_m, v.has_pose, "%.1f").c_str());
            } else {
                std::snprintf(buf, sizeof(buf),
                              ",\"lon\":%s,\"muc\":0,\"vung\":null,\"ben\":null,\"nan_lai_s\":null,"
                              "\"x_m\":null,\"z_m\":null,\"dai_m\":null,\"rong_m\":null}",
                              tr->cls != 0 ? "true" : "false");
            }
            s += buf;
        }
    }
    s += "]}";
    return s;
}

}  // namespace vision_message
