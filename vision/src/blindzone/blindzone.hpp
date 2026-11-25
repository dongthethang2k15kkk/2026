/*
 * blindzone.hpp
 *
 * Ban do nhin tu tren xuong + vung mu quanh xe (dac ta 0.2 buoc 3e; bang vung mu: ban 0.1 muc 3.6).
 *
 * *** THU LUONG: chua co camera hieu chuan va chua co buoc do vi tri (3c). ***
 * Vi tri xe theo met chi la uoc luong tho tu canh duoi cua khung (0.1 muc 3.4a), voi do cao camera
 * va goc nhin gia dinh trong ZoneParams. Khong dung de chinh nguong.
 *
 * He toa do (0.1 muc 3.4): goc o chan camera tren mat duong, Z huong truoc, X sang phai.
 * Xe phia truoc coi nhu chay song song voi xe may. s la vi tri doc tinh tu duoi xe ve phia truoc
 * (s = -Z_sau doi voi xe may), g la khe ho ngang tu hong xe toi mep xe may.
 */
#ifndef BLINDZONE_HPP
#define BLINDZONE_HPP

#include <opencv2/core.hpp>

#include <vector>

#include "tracking/tracker.hpp"

struct ZoneParams {
    // May anh (gia dinh, do lai khi co camera that)
    float cam_height_m = 0.85f;     // do cao camera so voi mat duong
    float cam_hfov_deg = 150.f;     // goc nhin ngang phu het chieu rong anh (anh tru, 0.1 muc 3.1)
    float horizon_frac = 0.5f;      // hang anh cua duong chan troi / chieu cao anh
    float moto_half_width_m = 0.4f; // nua be rong xe may
    // Kich thuoc xe (0.1 muc 3.6)
    float len_truck_m = 10.f, len_bus_m = 12.f, len_car_m = 4.5f;
    float wid_large_m = 2.5f, wid_car_m = 1.8f;
    // Vung mu (0.1 muc 3.6)
    float p_s_min = -3.f, p_g_max = 3.5f;   // P: ben phai, s tu p_s_min toi L, g tu 0 toi p_g_max
    float t_trim = 1.5f, t_g_max = 1.8f;    // T: ben trai, s tu 0 toi L - t_trim
    float s_s_min = -9.f, s_margin = 0.5f;  // S: sau duoi, s tu s_s_min toi 0, lech tim <= W/2 + s_margin
    float car_s_min = -1.f, car_s_max = 1.5f, car_g_max = 1.5f;  // goc sau o to con, hai ben
    // Ban do
    float map_z_max = 17.f, map_z_min = -3.f, map_half_x = 8.f;  // pham vi ve (met)
};

enum ZoneId { ZONE_P = 0, ZONE_T, ZONE_S, ZONE_CAR, ZONE_COUNT };

struct VehiclePose {
    int id = 0;
    int cls = 0;
    float z_rear = 0.f;   // m, khoang cach toi duoi xe
    float x_center = 0.f; // m, tam duoi xe (X duong = ben phai)
    float len = 0.f, wid = 0.f;
    bool in_zone[ZONE_COUNT] = {false, false, false, false};  // xe may dang nam trong vung nao cua xe nay
};

class BlindZoneMap
{
public:
    explicit BlindZoneMap(const ZoneParams &p) : p_(p) {}

    // Doi khung anh cua cac xe dang theo doi sang vi tri met. Bo xe khong do duoc:
    // canh duoi cham mep anh, nam tren duong chan troi, hoac xa hon pham vi ban do.
    std::vector<VehiclePose> locate(const std::vector<const Track *> &tracks, int frame_w, int frame_h) const;

    // Ve ban do len goc tren phai cua anh
    void draw(cv::Mat &img, const std::vector<VehiclePose> &poses) const;

    static const char *zone_name(int z);

private:
    ZoneParams p_;
};

#endif
