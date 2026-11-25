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

#include "tracking/tracker.hpp"

void draw_tracks(cv::Mat &img, const std::vector<const Track *> &tracks, double fps);

#endif
