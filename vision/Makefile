# Bien dich ngay tren Orange Pi:   cd ~/ATGT2026/MAIN/vision && make
# Chay tren xe:                    ./chay_xe.sh            (camera that theo ../config/camera.ini)
# Chay thu voi video:              xem README.md
#
# Can co san (khong nam trong git):
#   ../npu-yolo26/src/common/npuruntime   ma nguon NPU runtime tu Model Zoo
#   ../npu-yolo26/A733                    libNBGlinker.so, libVIPhal.so
# Chuong trinh tu tim 2 thu vien NPU qua rpath, khong can dat LD_LIBRARY_PATH.
#
# Them file .cpp moi trong src/<khoi>/ thi tu duoc bien dich, khong can sua Makefile.

CXX      ?= g++
NPU_DIR  ?= ../npu-yolo26/src/common/npuruntime
NPU_LIB  ?= ../npu-yolo26/A733
BUILD    := build
TARGET   := $(BUILD)/yolo26_video

OPENCV_CFLAGS := $(shell pkg-config --cflags opencv4)
OPENCV_LIBS   := -lopencv_core -lopencv_imgproc -lopencv_imgcodecs -lopencv_videoio -lopencv_video

CXXFLAGS += -O2 -std=c++14 -Isrc -I$(NPU_DIR) -I$(NPU_DIR)/include $(OPENCV_CFLAGS) -MMD -MP
# --disable-new-dtags: rpath ap dung ca cho libVIPhal (do libNBGlinker nap),
# tranh lay nham ban driver cu trong /lib cua he thong
LDFLAGS  += -L$(NPU_LIB) -Wl,--disable-new-dtags,-rpath,'$$ORIGIN/../$(NPU_LIB)'
LDLIBS   += $(OPENCV_LIBS) -lNBGlinker -lVIPhal -lm -ldl -lpthread

# Ma nguon cua nhom: moi file .cpp trong src/ (ca thu muc con)
SRCS     := $(shell find src -name '*.cpp')
OBJS     := $(patsubst src/%.cpp,$(BUILD)/%.o,$(SRCS))
# Ma nguon NPU cua Allwinner
NPU_OBJS := $(BUILD)/npu/npulib.o $(BUILD)/npu/npu_util.o

all: $(TARGET)

$(TARGET): $(OBJS) $(NPU_OBJS) Makefile
	$(CXX) $(LDFLAGS) -o $@ $(OBJS) $(NPU_OBJS) $(LDLIBS)

$(BUILD)/%.o: src/%.cpp Makefile
	@mkdir -p $(dir $@)
	$(CXX) $(CXXFLAGS) -Wall -Wextra -c -o $@ $<

# Ma nguon cua Allwinner: tat canh bao
$(BUILD)/npu/%.o: $(NPU_DIR)/%.cpp
	@mkdir -p $(dir $@)
	$(CXX) $(CXXFLAGS) -w -c -o $@ $<

clean:
	rm -rf $(BUILD)

.PHONY: all clean

-include $(OBJS:.o=.d) $(NPU_OBJS:.o=.d)
