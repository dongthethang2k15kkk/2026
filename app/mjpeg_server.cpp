#include "mjpeg_server.hpp"

#include <opencv2/imgcodecs.hpp>
#include <opencv2/imgproc.hpp>

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>

namespace {

const int kMaxWidth = 960;      // thu nho truoc khi gui cho nhe mang
const int kJpegQuality = 75;

bool send_all(int fd, const void *data, size_t len)
{
    const char *p = static_cast<const char *>(data);
    while (len > 0) {
        const ssize_t n = ::send(fd, p, len, MSG_NOSIGNAL);
        if (n <= 0)
            return false;
        p += n;
        len -= (size_t)n;
    }
    return true;
}

}  // namespace

MjpegServer::~MjpegServer() { stop(); }

bool MjpegServer::start(int port)
{
    listen_fd_ = ::socket(AF_INET, SOCK_STREAM, 0);
    if (listen_fd_ < 0)
        return false;
    int one = 1;
    ::setsockopt(listen_fd_, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));

    sockaddr_in addr;
    std::memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_port = htons((uint16_t)port);
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (::bind(listen_fd_, (sockaddr *)&addr, sizeof(addr)) < 0 || ::listen(listen_fd_, 4) < 0) {
        ::close(listen_fd_);
        listen_fd_ = -1;
        return false;
    }

    running_ = true;
    accept_thr_ = std::thread(&MjpegServer::accept_loop, this);
    encode_thr_ = std::thread(&MjpegServer::encode_loop, this);
    return true;
}

void MjpegServer::stop()
{
    if (!running_.exchange(false))
        return;

    ::shutdown(listen_fd_, SHUT_RDWR);  // mo khoa accept()
    {
        std::lock_guard<std::mutex> lk(m_);
        for (int fd : client_fds_)
            ::shutdown(fd, SHUT_RDWR);  // mo khoa send() dang cho
    }
    cv_raw_.notify_all();
    cv_jpg_.notify_all();

    if (accept_thr_.joinable())
        accept_thr_.join();
    if (encode_thr_.joinable())
        encode_thr_.join();
    for (std::thread &t : client_thrs_)
        if (t.joinable())
            t.join();
    ::close(listen_fd_);
    listen_fd_ = -1;
}

bool MjpegServer::wait_for_client(const std::atomic<bool> &stop_flag)
{
    while (running_ && !stop_flag && n_clients_ == 0)
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
    return n_clients_ > 0;
}

void MjpegServer::publish(const cv::Mat &bgr)
{
    if (!running_ || n_clients_ == 0)
        return;
    cv::Mat copy = bgr.clone();
    {
        std::lock_guard<std::mutex> lk(m_);
        raw_ = copy;
        has_raw_ = true;
    }
    cv_raw_.notify_one();
}

void MjpegServer::accept_loop()
{
    while (running_) {
        const int fd = ::accept(listen_fd_, nullptr, nullptr);
        if (fd < 0) {
            if (!running_)
                break;
            std::this_thread::sleep_for(std::chrono::milliseconds(50));
            continue;
        }
        std::lock_guard<std::mutex> lk(m_);
        client_fds_.push_back(fd);
        client_thrs_.emplace_back(&MjpegServer::client_loop, this, fd);
    }
}

void MjpegServer::encode_loop()
{
    const std::vector<int> params{cv::IMWRITE_JPEG_QUALITY, kJpegQuality};
    cv::Mat img, small;
    while (true) {
        {
            std::unique_lock<std::mutex> lk(m_);
            cv_raw_.wait(lk, [this] { return !running_ || has_raw_; });
            if (!running_)
                break;
            img = raw_;
            raw_ = cv::Mat();
            has_raw_ = false;
        }
        const cv::Mat *src = &img;
        if (img.cols > kMaxWidth) {
            cv::resize(img, small, cv::Size(kMaxWidth, img.rows * kMaxWidth / img.cols), 0, 0, cv::INTER_AREA);
            src = &small;
        }
        auto buf = std::make_shared<std::vector<unsigned char>>();
        cv::imencode(".jpg", *src, *buf, params);
        {
            std::lock_guard<std::mutex> lk(m_);
            jpg_ = buf;
            jpg_seq_++;
        }
        cv_jpg_.notify_all();
    }
}

void MjpegServer::client_loop(int fd)
{
    // Chi phuc vu "GET /"; cac yeu cau khac (vd. favicon) tra 404
    char req[1024] = {0};
    const ssize_t n = ::recv(fd, req, sizeof(req) - 1, 0);
    const bool ok = n > 0 && (std::strncmp(req, "GET / ", 6) == 0 || std::strncmp(req, "GET /stream", 11) == 0);

    if (!ok) {
        static const char kNotFound[] = "HTTP/1.0 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n";
        send_all(fd, kNotFound, sizeof(kNotFound) - 1);
    } else {
        static const char kHeader[] =
            "HTTP/1.0 200 OK\r\n"
            "Cache-Control: no-cache\r\n"
            "Connection: close\r\n"
            "Content-Type: multipart/x-mixed-replace; boundary=frame\r\n\r\n";
        if (send_all(fd, kHeader, sizeof(kHeader) - 1)) {
            n_clients_++;
            long last = -1;
            while (running_) {
                std::shared_ptr<const std::vector<unsigned char>> jpg;
                {
                    std::unique_lock<std::mutex> lk(m_);
                    cv_jpg_.wait(lk, [&] { return !running_ || (jpg_ && jpg_seq_ != last); });
                    if (!running_)
                        break;
                    jpg = jpg_;
                    last = jpg_seq_;
                }
                char part[128];
                const int len = std::snprintf(part, sizeof(part),
                                              "--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %zu\r\n\r\n",
                                              jpg->size());
                if (!send_all(fd, part, (size_t)len) || !send_all(fd, jpg->data(), jpg->size()) ||
                    !send_all(fd, "\r\n", 2))
                    break;
            }
            n_clients_--;
        }
    }

    {
        std::lock_guard<std::mutex> lk(m_);
        client_fds_.erase(std::remove(client_fds_.begin(), client_fds_.end(), fd), client_fds_.end());
    }
    ::close(fd);
}
