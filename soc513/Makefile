LDLIBS ?= -ljpeg
.PHONY: test arm
FLAGS = -O2 -std=gnu11 -Wall -Wextra -Werror
T = arm-rockchip830-linux-uclibcgnueabihf
J = $(SDK)/project/app/component/third_libs
A = $(SDK)/media/isp/release_camera_engine_rkaiq_rv1106_$(T)
H = $(A)/include/rkaiq
build/camera: camera.c controls.h session.h gallery.h
	mkdir -p build
	$(CC) $(CPPFLAGS) $(FLAGS) -DHOST_TEST $< $(LDLIBS) -lm -o $@
test: build/camera
	$(CC) $(CPPFLAGS) $(FLAGS) test_pixels.c $(LDLIBS) -o build/test_pixels
	build/test_pixels
	$(CC) $(FLAGS) test_layout.c -o build/test_layout
	build/test_layout
	$(CC) $(FLAGS) test_graph.c -o build/test_graph
	build/test_graph
	$(CC) $(FLAGS) test_storage.c -o build/test_storage
	build/test_storage
	$(CC) $(FLAGS) test_panel.c -o build/test_panel
	build/test_panel
	$(CC) $(CPPFLAGS) $(FLAGS) test_review.c $(LDLIBS) -o build/test_review
	build/test_review
	$(CC) $(FLAGS) -DPANEL -I. -DLENS_K='"0"' -DPHOTO_ID='"test"' -DPHOTO_UUID='{0}' panel.c image/bench-init.c -o build/test_init
	$(CC) $(FLAGS) -DLENS_K='"0.000000000"' -fsyntax-only image/bench-init.c
	bash -n image/build.sh
	python3 -m py_compile image/audit.py image/check_media.py
	python3 test.py
	python3 -m unittest -v test_fit
arm:
	test "$$(git -C "$(SDK)" rev-parse HEAD)" = 824b817f889c2cbff1d48fcdb18ab494a68f69d1
	mkdir -p build
	$(SDK)/tools/linux/toolchain/$(T)/bin/$(T)-gcc $(FLAGS) -I$(J)/include/libjpeg9 \
		$(foreach path,. common algos uAPI2 xcore iq_parser iq_parser_v2,-isystem $(H)/$(path)) \
		camera.c sensor.c graph.c panel.c -L$(J)/lib/$(T) -L$(A)/lib -lrkaiq -ljpeg -lm -o build/camera-arm
	readelf -d build/camera-arm | grep NEEDED
