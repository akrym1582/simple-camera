.PHONY: test arm
CFLAGS = -pthread -std=c11 -Wall -Wextra -Werror -O2
LDLIBS ?= -ljpeg
REV = 824b817f889c2cbff1d48fcdb18ab494a68f69d1
TRIPLE = arm-rockchip830-linux-uclibcgnueabihf
TC = $(SDK)/tools/linux/toolchain/$(TRIPLE)
LIB = $(SDK)/project/app/component/third_libs

build/litecam: litecam.c sensor.c inputs.c mount.c
	mkdir -p build
	$(CC) $(CPPFLAGS) $(CFLAGS) $^ $(LDLIBS) -o $@

build/fault: litecam.c sensor.c inputs.c mount.c
	mkdir -p build
	$(CC) $(CPPFLAGS) $(CFLAGS) -DTEST_FAULTS $^ $(LDLIBS) -o $@

build/mount-test: mount.c
	mkdir -p build
	$(CC) $(CFLAGS) -DTEST_MOUNT $< -o $@

test: build/litecam build/fault build/mount-test
	python3 test.py

arm:
	test -n "$(SDK)" && test "$$(git -C "$(SDK)" rev-parse HEAD)" = "$(REV)"
	mkdir -p build
	"$(TC)/bin/$(TRIPLE)-gcc" $(CFLAGS) -I"$(LIB)/include/libjpeg9" litecam.c sensor.c inputs.c mount.c -L"$(LIB)/lib/$(TRIPLE)" -ljpeg -o build/litecam-arm
	readelf -h build/litecam-arm | grep -E 'ELF32|ARM|hard-float'
	readelf -d build/litecam-arm | grep NEEDED
