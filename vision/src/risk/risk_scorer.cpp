#include "risk_scorer.hpp"

#include <algorithm>
#include <cmath>
#include <set>

const char *RiskScorer::side_name(int side)
{
    switch (side) {
        case SIDE_LEFT: return "trai";
        case SIDE_RIGHT: return "phai";
        case SIDE_BOTH: return "giua";
        default: return nullptr;
    }
}

void RiskScorer::reset()
{
    dwell_.clear();
    memory_.clear();
    for (int s = 0; s < 2; s++) {
        latch_[s] = Latch();
        hyst_[s] = Hyst();
    }
}

int RiskScorer::hysteresis(Hyst &h, int raw, double t)
{
    if (raw == h.shown) {
        h.pending = -1;
        return h.shown;
    }
    const bool up = raw > h.shown;
    const bool pending_up = h.pending > h.shown;
    if (h.pending < 0 || up != pending_up) {  // bat dau cho (hoac doi chieu): dem lai tu dau
        h.pending = raw;
        h.since = t;
        h.extreme = raw;
    } else {
        h.pending = raw;
        h.extreme = up ? std::min(h.extreme, raw) : std::max(h.extreme, raw);
    }
    if (t - h.since >= (up ? p_.up_s : p_.down_s)) {
        h.shown = h.extreme;  // muc da dung lien tuc suot thoi gian cho
        h.pending = -1;
    }
    return h.shown;
}

RiskResult RiskScorer::update(const std::vector<const Track *> &tracks, const std::vector<VehiclePose> &poses,
                              int fw, int fh, double t)
{
    RiskResult r;
    std::map<int, const VehiclePose *> pose_of;
    for (const VehiclePose &p : poses)
        pose_of[p.id] = &p;
    const float edge = p_.edge_frac * fw;
    int raw[2] = {0, 0};
    std::set<int> seen;

    auto add = [&](int side, int level) {
        for (int s = 0; s < 2; s++)
            if (side == s || side == SIDE_BOTH) {
                raw[s] = std::max(raw[s], level);
                if (level >= 2)
                    r.visible_high[s] = true;
            }
    };
    auto side_of_x = [](float x, float half_w) {
        return std::fabs(x) <= half_w ? SIDE_BOTH : (x < 0 ? SIDE_LEFT : SIDE_RIGHT);
    };

    for (const Track *tr : tracks) {
        VehicleRisk v;
        v.id = tr->id;
        v.large = tr->cls != 0;
        seen.insert(tr->id);
        auto it = pose_of.find(tr->id);
        const VehiclePose *ps = it == pose_of.end() ? nullptr : it->second;
        if (ps) {
            v.has_pose = true;
            v.x_m = ps->x_center;
            v.z_m = ps->z_rear;
            v.len_m = ps->len;
            v.wid_m = ps->wid;
        }
        const bool touch_l = tr->box.x <= edge;
        const bool touch_r = tr->box.x + tr->box.width >= fw - edge;
        const bool touch_b = tr->box.y + tr->box.height >= fh - edge;
        const bool tall = tr->box.height >= p_.side_h_frac * fh;

        if (v.large) {
            if (ps && ps->in_zone[ZONE_P]) {  // xe may o ben phai xe lon: xe lon nam ben trai
                v.zone = "P";
                v.side = SIDE_LEFT;
                const float s = -ps->z_rear;
                const float g = -(ps->x_center + ps->wid / 2) - zp_.moto_half_width_m;
                if (s >= ps->len - p_.p0_len_m && g <= p_.p0_g_max_m)
                    v.zone = "P0";
            } else if (ps && ps->in_zone[ZONE_T]) {
                v.zone = "T";
                v.side = SIDE_RIGHT;
            } else if (ps && ps->in_zone[ZONE_S]) {
                v.zone = "S";
                v.side = side_of_x(ps->x_center, ps->wid / 2);
            } else if (tall && touch_l != touch_r) {  // kenh hong: xe lon cao, chi cham mot mep ben
                v.zone = "hong";
                v.side = touch_l ? SIDE_LEFT : SIDE_RIGHT;
            } else if (tall && touch_b && !touch_l && !touch_r) {  // sat duoi xe lon, ngay truoc mat
                v.zone = "S";
                v.side = SIDE_BOTH;
            }

            if (!v.zone.empty()) {
                Dwell &d = dwell_[tr->id];
                if (d.t_seen == 0 || t - d.t_seen > p_.dwell_gap_s)
                    d.t_enter = t;
                d.t_seen = t;
                v.dwell_s = t - d.t_enter;
                v.level = v.dwell_s >= p_.dwell_s ? 2 : 1;
                if (v.level == 2 &&
                    (v.zone == "P0" || (v.zone == "S" && tr->tau_valid && tr->tau < p_.s_tau_s)))
                    v.level = 3;
            } else if (ps && tr->tau_valid && tr->tau < p_.approach_tau_s &&
                       std::fabs(ps->x_center) <= p_.approach_x_max_m) {
                v.zone = "toi";  // sap vao vung mu (dac ta muc 4: chua co V_z nen dung nguong tau)
                v.side = side_of_x(ps->x_center, ps->wid / 2);
                v.level = 1;
            }
        } else if (ps && ps->in_zone[ZONE_CAR]) {
            v.zone = "goc";
            v.side = ps->x_center < 0 ? SIDE_LEFT : SIDE_RIGHT;
            v.level = 1;  // o to con khong bao gio qua muc 1 (dac ta muc 3.3)
        }

        add(v.side, v.level);
        Memory &m = memory_[tr->id];
        m.level = v.level;
        m.side = v.side;
        m.edge = touch_l || touch_r;
        m.t = t;
        r.vehicles.push_back(v);
    }

    // Chot trang thai: xe lon muc 2+ vua bien mat o mep anh thi giu canh bao ben do
    for (const auto &kv : memory_) {
        const Memory &m = kv.second;
        if (seen.count(kv.first) || m.level < 2 || !m.edge || t - m.t >= p_.latch_max_s)
            continue;
        for (int s = 0; s < 2; s++) {
            const bool this_side = m.side == SIDE_BOTH || m.side == s;
            if (this_side && (!latch_[s].on || latch_[s].level < m.level) && latch_[s].id != kv.first) {
                latch_[s].on = true;
                latch_[s].id = kv.first;
                latch_[s].level = m.level;
                latch_[s].t_start = m.t;
            }
        }
    }
    for (int s = 0; s < 2; s++) {
        Latch &l = latch_[s];
        if (!l.on)
            continue;
        if (seen.count(l.id) || t - l.t_start > p_.latch_max_s) {  // xe hien lai (tinh binh thuong) / het gio
            l = Latch();
            continue;
        }
        raw[s] = std::max(raw[s], l.level);
        r.holding[s] = true;
    }

    for (int s = 0; s < 2; s++) {
        const int before = hyst_[s].shown;
        r.level[s] = hysteresis(hyst_[s], raw[s], t);
        r.new_alarm[s] = before < 2 && r.level[s] >= 2;
    }

    // Don trang thai cu
    for (auto it = dwell_.begin(); it != dwell_.end();)
        it = t - it->second.t_seen > 5.0 ? dwell_.erase(it) : std::next(it);
    for (auto it = memory_.begin(); it != memory_.end();)
        it = t - it->second.t > p_.latch_max_s + 1.0 ? memory_.erase(it) : std::next(it);
    return r;
}
