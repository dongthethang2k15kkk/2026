#include "udp_publisher.hpp"

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cerrno>
#include <cstring>

UdpPublisher::~UdpPublisher()
{
    if (fd_ >= 0)
        ::close(fd_);
}

bool UdpPublisher::open(int port, std::string *err)
{
    if (port <= 0 || port > 65535) {
        *err = "cong UDP khong hop le: " + std::to_string(port);
        return false;
    }
    fd_ = ::socket(AF_INET, SOCK_DGRAM, 0);
    if (fd_ < 0) {
        *err = std::string("khong tao duoc socket UDP: ") + std::strerror(errno);
        return false;
    }
    port_ = port;
    return true;
}

void UdpPublisher::send(const std::string &json_line)
{
    if (fd_ < 0)
        return;
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons((uint16_t)port_);
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    // Chua ai nghe (ECONNREFUSED) hay bo dem day: bo goi nay, goi sau gui tiep
    (void)::sendto(fd_, json_line.data(), json_line.size(), MSG_DONTWAIT, (const sockaddr *)&addr, sizeof(addr));
}
