LDLIBS ?= -ljpeg
.PHONY: test arm
FLAGS = -O2 -std=gnu11 -Wall -Wextra -Werror
T = arm-rockchip830-linux-uclibcgnueabihf
J = $(SDK)/project/app/component/third_libs
A = $(SDK)/media/isp/release_camera_engine_rkaiq_rv1106_$(T)
H = $(A)/include/rkaiq
build/camera: camera.c
	mkdir -p build
	$(CC) $(CPPFLAGS) $(FLAGS) -DHOST_TEST $< $(LDLIBS) -lm -o $@
test: build/camera
	python3 test.py
	python3 -m unittest -v test_fit
arm:
	test "$$(git -C "$(SDK)" rev-parse HEAD)" = 824b817f889c2cbff1d48fcdb18ab494a68f69d1
	mkdir -p build
	$(SDK)/tools/linux/toolchain/$(T)/bin/$(T)-gcc $(FLAGS) -I$(J)/include/libjpeg9 \
		$(foreach path,. common algos uAPI2 xcore iq_parser iq_parser_v2,-isystem $(H)/$(path)) \
		camera.c sensor.c -L$(J)/lib/$(T) -L$(A)/lib -lrkaiq -ljpeg -lm -o build/camera-arm
	readelf -d build/camera-arm | grep NEEDED
