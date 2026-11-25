/*
 * mjpeg_server.hpp
 *
 * May chu MJPEG toi gian de xem ket qua bang trinh duyet, nhu mot camera IP.
 * Chi nghe tren 127.0.0.1 cua Pi. Xem tu laptop qua duong ham SSH:
 *   ssh -N -L 8080:127.0.0.1:8080 atgt-pi     roi mo http://localhost:8080
 * (VS Code Remote-SSH cung tu chuyen tiep cong nay.)
 *
 * Khung hinh duoc sao chep roi ma hoa JPEG o luong rieng, chi khi co nguoi xem,
 * nen khong lam cham vong xu ly chinh.
 */
#ifndef MJPEG_SERVER_HPP
#define MJPEG_SERVER_HPP

#include <opencv2/core.hpp>

#include <atomic>
#include <condition_variable>
#include <memory>
#include <mutex>
#include <thread>
#include <vector>

class MjpegServer
{
public:
    ~MjpegServer();

    bool start(int port);
    void stop();

    // Cho toi khi co nguoi mo trinh duyet; tra ve false neu bi dung giua chung
    bool wait_for_client(const std::atomic<bool> &stop_flag);

    // Gui mot khung BGR cho nguoi xem (bo qua neu khong ai xem)
    void publish(const cv::Mat &bgr);

private:
    void accept_loop();
    void encode_loop();
    void client_loop(int fd);

    int listen_fd_ = -1;
    std::atomic<bool> running_{false};
    std::atomic<int> n_clients_{0};
    std::thread accept_thr_, encode_thr_;

    std::mutex m_;
    std::condition_variable cv_raw_, cv_jpg_;
    cv::Mat raw_;
    bool has_raw_ = false;
    std::shared_ptr<const std::vector<unsigned char>> jpg_;
    long jpg_seq_ = 0;
    std::vector<int> client_fds_;
    std::vector<std::thread> client_thrs_;
};

#endif
