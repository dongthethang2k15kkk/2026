# Bien dich ngay tren Orange Pi:   cd ~/ATGT2026/MAIN/app && make
# Chay:  ./build/yolo26_video -nb <model.nb> -i <video.mp4 | /dev/video0>
#
# Can co san (khong nam trong git):
#   ../npu-yolo26/src/common/npuruntime   ma nguon NPU runtime tu Model Zoo
#   ../npu-yolo26/A733                    libNBGlinker.so, libVIPhal.so
# Chuong trinh tu tim 2 thu vien NPU qua rpath, khong can dat LD_LIBRARY_PATH.

CXX      ?= g++
NPU_DIR  ?= ../npu-yolo26/src/common/npuruntime
NPU_LIB  ?= ../npu-yolo26/A733
BUILD    := build
TARGET   := $(BUILD)/yolo26_video

OPENCV_CFLAGS := $(shell pkg-config --cflags opencv4)
OPENCV_LIBS   := -lopencv_core -lopencv_imgproc -lopencv_imgcodecs -lopencv_videoio -lopencv_video

CXXFLAGS += -O2 -std=c++14 -I$(NPU_DIR) -I$(NPU_DIR)/include $(OPENCV_CFLAGS)
# --disable-new-dtags: rpath ap dung ca cho libVIPhal (do libNBGlinker nap),
# tranh lay nham ban driver cu trong /lib cua he thong
LDFLAGS  += -L$(NPU_LIB) -Wl,--disable-new-dtags,-rpath,'$$ORIGIN/../$(NPU_LIB)'
LDLIBS   += $(OPENCV_LIBS) -lNBGlinker -lVIPhal -lm -ldl -lpthread

OBJS := $(BUILD)/yolo26_video.o $(BUILD)/mjpeg_server.o $(BUILD)/tracker.o $(BUILD)/blindzone.o $(BUILD)/npulib.o $(BUILD)/npu_util.o

all: $(TARGET)

$(TARGET): $(OBJS) Makefile
	$(CXX) $(LDFLAGS) -o $@ $(OBJS) $(LDLIBS)

$(BUILD)/yolo26_video.o: yolo26_video.cpp mjpeg_server.hpp tracker.hpp config.hpp blindzone.hpp | $(BUILD)
	$(CXX) $(CXXFLAGS) -Wall -Wextra -c -o $@ $<

$(BUILD)/blindzone.o: blindzone.cpp blindzone.hpp tracker.hpp | $(BUILD)
	$(CXX) $(CXXFLAGS) -Wall -Wextra -c -o $@ $<

$(BUILD)/tracker.o: tracker.cpp tracker.hpp | $(BUILD)
	$(CXX) $(CXXFLAGS) -Wall -Wextra -c -o $@ $<

$(BUILD)/mjpeg_server.o: mjpeg_server.cpp mjpeg_server.hpp | $(BUILD)
	$(CXX) $(CXXFLAGS) -Wall -Wextra -c -o $@ $<

# Ma nguon cua Allwinner: tat canh bao
$(BUILD)/%.o: $(NPU_DIR)/%.cpp | $(BUILD)
	$(CXX) $(CXXFLAGS) -w -c -o $@ $<

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

.PHONY: all clean
