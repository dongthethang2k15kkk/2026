/*
 * risk_scorer.hpp
 *
 * Cham muc canh bao 0-3 cho moi ben trai / phai cua xe may (dac ta 0.2 muc 6, buoc 3d).
 *
 *  Muc 1: sap vao vung mu xe lon (tau < approach_tau_s), hoac dang trong vung mu chua qua dwell_s,
 *         hoac trong vung mu goc sau o to con (o to con khong bao gio qua muc 1).
 *  Muc 2: o trong vung mu cua xe lon lien tuc qua dwell_s (thoi gian nan lai).
 *  Muc 3: dang muc 2 va: o vung P0 (canh cua ca-bin ben phai), hoac o vung S voi tau < s_tau_s.
 *         (Cac dau hieu khac cua muc 3 can xi-nhan, GPS + ban do, van toc ngang: chua co.)
 *
 *  Vung mu lay tu BlindZoneMap (vi tri met, THU LUONG). Them kenh "hong": xe lon cao, khung cham mep
 *  trai/phai cua anh = dang o ngay ben hong (camera nhin truoc khong thay tron xe, ban do met khong do
 *  duoc). Day la luc nguy hiem nhat nen khong bo qua.
 *
 *  Chot trang thai (muc 6): xe lon dang o muc 2+ ma mat dau thi giu muc do toi khi xe hien lai hoac
 *  qua latch_max_s.
 *  Chong nhap nhay: len muc phai dung lien tuc up_s, xuong muc phai dung lien tuc down_s.
 *
 * Ben: "trai" = xe lon nam ben trai xe may (xe may o vung P cua no), "phai" = ben phai (vung T),
 *      "giua" = ngay truoc mat (vung S), tinh cho ca hai ben.
 */
#ifndef RISK_SCORER_HPP
#define RISK_SCORER_HPP

#include <map>
#include <string>
#include <vector>

#include "blindzone/blindzone.hpp"
#include "tracking/tracker.hpp"

enum Side { SIDE_NONE = -1, SIDE_LEFT = 0, SIDE_RIGHT = 1, SIDE_BOTH = 2 };

struct VehicleRisk {
    int id = 0;
    bool large = false;      // xe lon (bus/truck theo nhan; chua hoc chieu cao H, buoc 3c)
    int level = 0;           // muc tho cua rieng xe nay (chua chong nhap nhay)
    int side = SIDE_NONE;
    std::string zone;        // "P0","P","T","S","goc","hong","toi" hoac rong
    double dwell_s = -1;     // thoi gian nan lai trong vung mu, -1 khi khong o trong vung
    bool has_pose = false;   // co vi tri met (thu luong)
    float x_m = 0, z_m = 0, len_m = 0, wid_m = 0;
};

struct RiskResult {
    int level[2] = {0, 0};          // muc da chong nhap nhay: [trai, phai]
    bool holding[2] = {false, false};  // dang giu canh bao do xe lon mat dau ben do
    bool new_alarm[2] = {false, false};  // vua len muc >= 2 o khung nay
    bool visible_high[2] = {false, false};  // co xe dang thay trong anh, muc tho >= 2, o ben nay (de chup anh)
    std::vector<VehicleRisk> vehicles;   // cung thu tu voi tracks dua vao
};

class RiskScorer
{
public:
    struct Params {
        double dwell_s = 2.0;          // nan lai bao lau thi len muc 2 (dac ta muc 8)
        double dwell_gap_s = 0.5;      // ra khoi vung ngan hon muc nay van tinh la lien tuc
        float approach_tau_s = 3.f;    // tau duoi muc nay: sap vao vung mu (muc 1)
        float approach_x_max_m = 4.f;  // chi xet xe lech ngang khong qua bay nhieu met
        float s_tau_s = 1.5f;          // vung S + tau duoi muc nay: muc 3
        float p0_len_m = 3.f;          // P0: s tu L - p0_len_m toi L
        float p0_g_max_m = 2.f;        // P0: khe ho ngang toi da
        float side_h_frac = 0.35f;     // kenh hong: chieu cao khung >= ti le nay cua chieu cao anh
        float edge_frac = 0.01f;       // ti le chieu rong anh coi la cham mep trai/phai
        double latch_max_s = 8.0;      // giu canh bao toi da sau khi xe lon mat dau
        double up_s = 0.3;             // chong nhap nhay: len muc
        double down_s = 1.0;           //                  xuong muc
    };

    RiskScorer(const Params &p, const ZoneParams &zp) : p_(p), zp_(zp) {}

    // Goi moi khung co ket qua. poses: tu BlindZoneMap::locate cho cung tracks.
    RiskResult update(const std::vector<const Track *> &tracks, const std::vector<VehiclePose> &poses, int fw,
                      int fh, double t);

    // Camera rot: xoa trang thai de lan co hinh lai khong mang muc cu
    void reset();

    static const char *side_name(int side);

private:
    struct Dwell {
        double t_enter = 0, t_seen = 0;
    };
    struct Memory {      // trang thai cuoi cua xe, de chot khi mat dau
        int level = 0, side = SIDE_NONE;
        bool edge = false;  // khung cham mep trai/phai luc thay lan cuoi
        double t = 0;
    };
    struct Latch {
        bool on = false;
        int id = 0, level = 0;
        double t_start = 0;
    };
    struct Hyst {        // chong nhap nhay cho mot ben
        int shown = 0;
        int pending = -1;      // muc dang cho; -1 = khong cho
        double since = 0;
        int extreme = 0;       // len: muc nho nhat trong luc cho; xuong: muc lon nhat
    };

    int hysteresis(Hyst &h, int raw, double t);

    Params p_;
    ZoneParams zp_;
    std::map<int, Dwell> dwell_;
    std::map<int, Memory> memory_;
    Latch latch_[2];
    Hyst hyst_[2];
};

#endif
