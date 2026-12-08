CC ?= gcc
PYTHON ?= python3

CPPFLAGS := -Isrc -Igenerated
WARNINGS := -Wall -Wextra -Wpedantic -Wconversion -Wshadow
COMMON_CFLAGS := -std=c11 $(WARNINGS) -fPIE -fstack-protector-strong -D_FORTIFY_SOURCE=2
COMMON_LDFLAGS := -pie -Wl,-z,relro,-z,now
SOURCES := src/main.c src/vm.c src/sha256.c
GENERATED := generated/node_handlers.inc generated/secret_data.inc generator/graph_private.json

.PHONY: all generate debug asan release package test clean

all: release

generate: $(GENERATED)

$(GENERATED): generator/generate.py generator/flag_private.txt
	$(PYTHON) generator/generate.py

build:
	mkdir -p build

dist:
	mkdir -p dist

debug: generate build
	$(CC) $(CPPFLAGS) $(COMMON_CFLAGS) -O0 -g $(SOURCES) $(COMMON_LDFLAGS) -o build/fdijkstra-debug

asan: generate build
	$(CC) $(CPPFLAGS) $(COMMON_CFLAGS) -O1 -g -fsanitize=address,undefined $(SOURCES) $(COMMON_LDFLAGS) -fsanitize=address,undefined -o build/fdijkstra-asan

release: generate dist
	$(CC) $(CPPFLAGS) $(COMMON_CFLAGS) -O2 $(SOURCES) $(COMMON_LDFLAGS) -o dist/fdijkstra
	strip --strip-all dist/fdijkstra
	cp README.challenge.txt dist/README.txt

package: release
	mkdir -p package
	rm -f package/fdijkstra package/README.txt
	cp dist/fdijkstra package/fdijkstra
	cp README.challenge.txt package/README.txt
	$(PYTHON) scripts/check_package.py

test: release
	$(PYTHON) scripts/verify.py

clean:
	rm -f build/fdijkstra-debug build/fdijkstra-asan dist/fdijkstra dist/README.txt
	rm -f package/fdijkstra package/README.txt
	rm -f generated/node_handlers.inc generated/secret_data.inc generator/graph_private.json
