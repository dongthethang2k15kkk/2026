/*
 * overlay.hpp
 *
 * Ve khung xe, ID, tau va FPS len hinh (de xem qua -http hoac ghi -o).
 * Ve ban do vung mu nam o blindzone (BlindZoneMap::draw).
 */
#ifndef OVERLAY_HPP
#define OVERLAY_HPP

#include <opencv2/core.hpp>

#include <vector>

#include "risk/risk_scorer.hpp"
#include "tracking/tracker.hpp"

void draw_tracks(cv::Mat &img, const std::vector<const Track *> &tracks, double fps);

// Muc canh bao: dai mau o mep trai / phai (xanh 0, vang 1, cam 2, do 3) + vung, nan lai cua tung xe.
// risk.vehicles cung thu tu voi tracks.
void draw_risk(cv::Mat &img, const std::vector<const Track *> &tracks, const RiskResult &risk);

#endif
