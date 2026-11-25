/*
 * udp_publisher.hpp
 *
 * Gui goi tin JSON mot dong, multicast noi bo 239.255.0.1:<cong> (chi trong Pi), giong common/bus.py.
 * Bao nhieu tien trinh nghe cung duoc. Hop dong: <module>/hop_dong.py, quy tac: quytac.md.
 *  - Khong bao gio chan vong xu ly: gui khong cho, chua ai nghe thi goi bi bo, khong loi.
 *  - Do tre do tren Pi: ~0,1 ms cho goi 15 xe, so voi ~50 ms moi khung hinh.
 * Xem goi tin dang gui:  python3 -m common.bus nghe <module>   (chay o thu muc MAIN)
 */
#ifndef UDP_PUBLISHER_HPP
#define UDP_PUBLISHER_HPP

#include <string>

class UdpPublisher
{
public:
    ~UdpPublisher();
    bool open(int port, std::string *err);
    void send(const std::string &json_line);
    bool is_open() const { return fd_ >= 0; }

private:
    int fd_ = -1;
    int port_ = 0;
};

#endif
