#include "blindzone.hpp"

#include <opencv2/imgproc.hpp>

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace {

const float kPi = 3.14159265f;

const cv::Scalar kZoneColor[ZONE_COUNT] = {
    cv::Scalar(60, 60, 255),    // P: do
    cv::Scalar(0, 150, 255),    // T: cam
    cv::Scalar(0, 230, 255),    // S: vang
    cv::Scalar(255, 80, 255),   // goc sau o to con: tim
};

}  // namespace

const char *BlindZoneMap::zone_name(int z)
{
    static const char *names[ZONE_COUNT] = {"P", "T", "S", "goc"};
    return names[z];
}

std::vector<VehiclePose> BlindZoneMap::locate(const std::vector<const Track *> &tracks, int fw, int fh) const
{
    std::vector<VehiclePose> out;
    if (fw <= 0 || fh <= 0)
        return out;
    const float f = fw / (p_.cam_hfov_deg * kPi / 180.f);  // tieu cu anh tru, diem anh
    const float cu = fw / 2.f, cv_row = fh * p_.horizon_frac;
    const float edge = 0.005f * fw;

    for (const Track *tr : tracks) {
        const float v_bottom = tr->box.y + tr->box.height;
        if (v_bottom >= fh - edge)  // canh duoi bi cat: khong do duoc khoang cach (0.1 muc 3.4a)
            continue;
        const float tan_beta = (v_bottom - cv_row) / f;
        if (tan_beta <= 1e-3f)  // tren hoac sat duong chan troi
            continue;
        VehiclePose ps;
        ps.id = tr->id;
        ps.cls = tr->cls;
        ps.z_rear = p_.cam_height_m / tan_beta;  // Z_sau ~ rho (0.1 muc 3.4b)
        if (ps.z_rear > p_.map_z_max + 10.f)
            continue;
        const float u_center = tr->box.x + tr->box.width / 2.f;
        ps.x_center = ps.z_rear * std::tan((u_center - cu) / f);
        const bool large = tr->cls != 0;  // bus, truck; chua hoc chieu cao H (3c) nen theo nhan
        ps.len = tr->cls == 1 ? p_.len_bus_m : tr->cls == 2 ? p_.len_truck_m : p_.len_car_m;
        ps.wid = large ? p_.wid_large_m : p_.wid_car_m;

        // Xe may o goc (0,0): xet nam trong vung nao cua xe nay
        const float s = -ps.z_rear;
        const float right_flank = ps.x_center + ps.wid / 2;  // hong phai cua xe phia truoc
        const float left_flank = ps.x_center - ps.wid / 2;
        if (large) {
            if (right_flank <= 0) {  // xe may o ben phai xe lon -> vung P
                const float g = -right_flank - p_.moto_half_width_m;
                ps.in_zone[ZONE_P] = g >= 0 && g <= p_.p_g_max && s >= p_.p_s_min && s <= ps.len;
            }
            if (left_flank >= 0) {  // xe may o ben trai xe lon -> vung T
                const float g = left_flank - p_.moto_half_width_m;
                ps.in_zone[ZONE_T] = g >= 0 && g <= p_.t_g_max && s >= 0 && s <= ps.len - p_.t_trim;
            }
            ps.in_zone[ZONE_S] = std::fabs(ps.x_center) <= ps.wid / 2 + p_.s_margin && s >= p_.s_s_min && s <= 0;
        } else {
            float g = -1.f;
            if (right_flank <= 0)
                g = -right_flank - p_.moto_half_width_m;
            else if (left_flank >= 0)
                g = left_flank - p_.moto_half_width_m;
            ps.in_zone[ZONE_CAR] = g >= 0 && g <= p_.car_g_max && s >= p_.car_s_min && s <= p_.car_s_max;
        }
        out.push_back(ps);
    }
    return out;
}

void BlindZoneMap::draw(cv::Mat &img, const std::vector<VehiclePose> &poses) const
{
    const float z_span = p_.map_z_max - p_.map_z_min;
    const int ph = std::max(240, (int)(0.45f * img.rows));
    const float scale = ph / z_span;
    const int pw = (int)(2 * p_.map_half_x * scale);
    const int margin = 10;
    if (pw + 2 * margin > img.cols || ph + 2 * margin > img.rows)
        return;
    const cv::Rect roi(img.cols - pw - margin, margin, pw, ph);

    cv::Mat pan = img(roi).clone();
    pan = pan * 0.35;  // nen toi de de nhin

    auto px = [&](float x) { return (int)std::lround((x + p_.map_half_x) * scale); };
    auto py = [&](float z) { return (int)std::lround((p_.map_z_max - z) * scale); };
    auto rect = [&](float x0, float x1, float z0, float z1) {
        return cv::Rect(cv::Point(px(std::min(x0, x1)), py(std::max(z0, z1))),
                        cv::Point(px(std::max(x0, x1)), py(std::min(z0, z1))));
    };

    // Luoi 5 m
    for (float z = 0; z <= p_.map_z_max; z += 5.f) {
        cv::line(pan, cv::Point(0, py(z)), cv::Point(pw, py(z)), cv::Scalar(90, 90, 90), 1);
        char t[16];
        std::snprintf(t, sizeof(t), "%.0fm", z);
        cv::putText(pan, t, cv::Point(3, py(z) - 3), cv::FONT_HERSHEY_SIMPLEX, 0.4, cv::Scalar(160, 160, 160), 1);
    }
    cv::line(pan, cv::Point(px(0), 0), cv::Point(px(0), ph), cv::Scalar(90, 90, 90), 1);

    // Vung mu, ve ra lop phu mo roi tron len nen
    cv::Mat zones = pan.clone();
    struct Outline {
        cv::Rect r;
        int zone;
    };
    std::vector<Outline> hit;  // vung ma xe may dang nam trong
    for (const VehiclePose &v : poses) {
        const float zr = v.z_rear, xl = v.x_center - v.wid / 2, xr = v.x_center + v.wid / 2;
        std::vector<std::pair<int, cv::Rect>> zs;
        if (v.cls != 0) {
            zs.emplace_back(ZONE_P, rect(xr, xr + p_.p_g_max, zr + p_.p_s_min, zr + v.len));
            zs.emplace_back(ZONE_T, rect(xl - p_.t_g_max, xl, zr, zr + v.len - p_.t_trim));
            zs.emplace_back(ZONE_S, rect(xl - p_.s_margin, xr + p_.s_margin, zr + p_.s_s_min, zr));
        } else {
            zs.emplace_back(ZONE_CAR, rect(xr, xr + p_.car_g_max, zr + p_.car_s_min, zr + p_.car_s_max));
            zs.emplace_back(ZONE_CAR, rect(xl - p_.car_g_max, xl, zr + p_.car_s_min, zr + p_.car_s_max));
        }
        for (const auto &z : zs) {
            cv::rectangle(zones, z.second, kZoneColor[z.first], cv::FILLED);
            if (v.in_zone[z.first])
                hit.push_back({z.second, z.first});
        }
    }
    cv::addWeighted(zones, 0.45, pan, 0.55, 0, pan);
    for (const Outline &o : hit)
        cv::rectangle(pan, o.r, cv::Scalar(255, 255, 255), 2);

    // Than xe
    for (const VehiclePose &v : poses) {
        const cv::Rect body = rect(v.x_center - v.wid / 2, v.x_center + v.wid / 2, v.z_rear, v.z_rear + v.len);
        cv::rectangle(pan, body, cv::Scalar(170, 170, 170), cv::FILLED);
        cv::rectangle(pan, body, cv::Scalar(255, 255, 255), 1);
        char t[16];
        std::snprintf(t, sizeof(t), "#%d", v.id);
        cv::putText(pan, t, body.tl() + cv::Point(2, 14), cv::FONT_HERSHEY_SIMPLEX, 0.45, cv::Scalar(0, 0, 0), 1);
    }

    // Xe may (goc toa do)
    cv::rectangle(pan, rect(-p_.moto_half_width_m, p_.moto_half_width_m, -1.2f, 0.8f), cv::Scalar(60, 220, 60),
                  cv::FILLED);

    // Chu thich
    cv::putText(pan, "THU LUONG: met chua hieu chuan", cv::Point(4, 14), cv::FONT_HERSHEY_SIMPLEX, 0.4,
                cv::Scalar(0, 200, 255), 1);
    int line = ph - 6;
    for (const VehiclePose &v : poses)
        for (int z = 0; z < ZONE_COUNT; z++)
            if (v.in_zone[z]) {
                char t[48];
                std::snprintf(t, sizeof(t), "xe may trong vung %s cua #%d", zone_name(z), v.id);
                cv::putText(pan, t, cv::Point(4, line), cv::FONT_HERSHEY_SIMPLEX, 0.45, cv::Scalar(255, 255, 255), 1);
                line -= 16;
            }

    cv::rectangle(pan, cv::Rect(0, 0, pw, ph), cv::Scalar(200, 200, 200), 1);
    pan.copyTo(img(roi));
}
