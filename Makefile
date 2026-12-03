CORE := $(wildcard photon/app/src/main/java/com/particlesdevs/photoncamera/m10m/*.java)
CLASSES := build/classes

.PHONY: host test
host: $(CLASSES)/.built

$(CLASSES)/.built: $(CORE) host/RenderPlane.java
	mkdir -p $(CLASSES)
	java -m jdk.compiler/com.sun.tools.javac.Main -source 8 -target 8 -Xlint:-options -d $(CLASSES) $^
	touch $@

test: host
	java -m jdk.compiler/com.sun.tools.javac.Main -cp $(CLASSES) -d $(CLASSES) tests/RowStrideCheck.java
	java -cp $(CLASSES) RowStrideCheck build/curves/standard.u16le
	python3 -m unittest discover -s tests
