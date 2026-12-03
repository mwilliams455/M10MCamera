CORE := $(wildcard photon/app/src/main/java/com/particlesdevs/photoncamera/m10m/*.java)
CLASSES := build/classes
NATIVE := photon/full/cpp

.PHONY: host test
host: $(CLASSES)/.built build/render_bayer

build/render_bayer: host/render_bayer.cpp $(NATIVE)/bayer_luma.cpp $(NATIVE)/bayer_luma.h
	mkdir -p build
	$(CXX) -std=c++14 -O3 -Wall -Wextra -I$(NATIVE) host/render_bayer.cpp $(NATIVE)/bayer_luma.cpp -o $@

$(CLASSES)/.built: $(CORE) host/RenderPlane.java
	mkdir -p $(CLASSES)
	java -m jdk.compiler/com.sun.tools.javac.Main -source 8 -target 8 -Xlint:-options -d $(CLASSES) $^
	touch $@

build/check_bayer_stride: tests/FullBayerStrideCheck.cpp $(NATIVE)/bayer_luma.cpp $(NATIVE)/bayer_luma.h
	mkdir -p build
	$(CXX) -std=c++14 -O2 -Wall -Wextra -I$(NATIVE) tests/FullBayerStrideCheck.cpp $(NATIVE)/bayer_luma.cpp -o $@

test: host build/check_bayer_stride
	build/check_bayer_stride
	java -m jdk.compiler/com.sun.tools.javac.Main -cp $(CLASSES) -d $(CLASSES) tests/RowStrideCheck.java tests/RawLayoutCheck.java
	java -cp $(CLASSES) RowStrideCheck build/curves/standard.u16le
	java -cp $(CLASSES) com.particlesdevs.photoncamera.m10m.RawLayoutCheck
	python3 -m unittest discover -s tests
