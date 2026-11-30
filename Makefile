GOOSE ?= goose
CC = gcc
PYTHON ?= python3
WASM_VALIDATE ?= wasm-validate
WASM2WAT ?= wasm2wat
OBJDUMP ?= llvm-objdump
LLVM_MC ?= llvm-mc
LLVM_OBJCOPY ?= llvm-objcopy
READELF ?= readelf
READOBJ ?= llvm-readobj
WASM_TOOLS ?= wasm-tools
CARGO ?= $(if $(wildcard $(HOME)/.cargo/bin/cargo),$(HOME)/.cargo/bin/cargo,cargo)
ZIG ?= zig
SELF_HOST_PLATFORM ?= linux-x86_64
SELF_HOST_EXE ?= build/dewdrop-dew$(SELF_HOST_SUFFIX)
SELF_HOST_ARCH = $(word 2,$(subst -, ,$(SELF_HOST_PLATFORM)))
SELF_HOST_SUFFIX = $(if $(filter windows-%,$(SELF_HOST_PLATFORM)),.exe)
SELF_REBUILD = build/self-rebuild
SELF_PROBES = simd-lanes simd-loops nested-aggregates generic-types generic-functions growable-arrays dot-calls package-imports guarded-patterns recursive-aggregates return-facts
SELF_PROBES += generic-matrix pattern-edges recursion-limits loop-carried-branches

.PHONY: all check check-stdlib check-stdlib-self-host check-encoders check-cross check-wasm-runtime check-desktop check-bootstrap self-host check-self-host-native check-self-host-rebuild check-self-host-native-rebuild

all: build/dewdrop

build/dewdrop: Makefile .mise.toml $(wildcard compiler/*.goose compiler/*.c compiler/*.build)
	mkdir -p build
	$(GOOSE) build compiler/dewdrop.goose -O2 -o $@

check:
	$(PYTHON) scripts/check.py --goose "$(GOOSE)" --cc "$(CC)" --zig "$(ZIG)" \
		--wasm-validate "$(WASM_VALIDATE)" --wasm2wat "$(WASM2WAT)" \
		--objdump "$(OBJDUMP)" --readelf "$(READELF)" \
		--llvm-mc "$(LLVM_MC)" --llvm-objcopy "$(LLVM_OBJCOPY)"
	$(PYTHON) scripts/check_stdlib.py --compiler build/dewdrop --zig "$(ZIG)" \
		--wasm-validate "$(WASM_VALIDATE)"

check-stdlib: build/dewdrop
	$(PYTHON) scripts/check_stdlib.py --compiler build/dewdrop --zig "$(ZIG)" \
		--wasm-validate "$(WASM_VALIDATE)"

check-stdlib-self-host: self-host
	$(PYTHON) scripts/check_stdlib.py --compiler build/dewdrop --self-host "$(SELF_HOST_EXE)" \
		--zig "$(ZIG)" --wasm-validate "$(WASM_VALIDATE)"

check-encoders:
	$(PYTHON) scripts/check_encoders.py --goose "$(GOOSE)" \
		--llvm-mc "$(LLVM_MC)" --llvm-objcopy "$(LLVM_OBJCOPY)" \
		--wasm-tools "$(WASM_TOOLS)" --wasm-validate "$(WASM_VALIDATE)" --cargo "$(CARGO)"

check-cross: build/dewdrop
	$(PYTHON) scripts/check_cross.py --zig "$(ZIG)" --objdump "$(OBJDUMP)" --readelf "$(READELF)"


check-wasm-runtime: build/dewdrop
	$(PYTHON) scripts/check_wasm_runtime.py --zig "$(ZIG)"

check-desktop: build/dewdrop
	$(PYTHON) scripts/check_desktop_runtime.py --zig "$(ZIG)" --objdump "$(OBJDUMP)" \
		--readobj "$(READOBJ)" $(if $(WINE),--wine "$(WINE)")

check-bootstrap: build/dewdrop
	$(PYTHON) scripts/check_bootstrap.py --goose "$(GOOSE)"


self-host: build/dewdrop
	$(PYTHON) scripts/build_self_host.py "$(SELF_HOST_PLATFORM)" "$(SELF_HOST_EXE)" --zig "$(ZIG)"

check-self-host-native: self-host
	$(PYTHON) scripts/check_self_host_native.py --oracle build/dewdrop --compiler "$(SELF_HOST_EXE)" \
		--report build/self-host-measurements.json

check-self-host-rebuild: self-host
	$(PYTHON) scripts/check_self_host_native.py --oracle build/dewdrop --fixtures $(SELF_REBUILD)/fixtures
	$(PYTHON) scripts/check_self_host_wasm.py --compiler "$(SELF_HOST_EXE)" --zig "$(ZIG)" \
		--fixtures $(SELF_REBUILD)/fixtures --output $(SELF_REBUILD)

check-self-host-native-rebuild: check-self-host-rebuild
	$(PYTHON) scripts/link_native.py "$(SELF_HOST_PLATFORM)" $(SELF_REBUILD)/fixtures/complete-compiler.$(SELF_HOST_ARCH).o \
		$(SELF_REBUILD)/dewdrop-native$(SELF_HOST_SUFFIX) --compiler-host --zig "$(ZIG)"
	"$(SELF_HOST_EXE)" --target=$(SELF_HOST_ARCH) < fixtures/self-host-native.dew > $(SELF_REBUILD)/probe.o
	$(PYTHON) scripts/link_native.py "$(SELF_HOST_PLATFORM)" $(SELF_REBUILD)/probe.o $(SELF_REBUILD)/probe$(SELF_HOST_SUFFIX) --zig "$(ZIG)"
	set -e; for fixture in $(SELF_PROBES); do \
		$(PYTHON) scripts/link_native.py "$(SELF_HOST_PLATFORM)" "$(SELF_REBUILD)/fixtures/$$fixture.$(SELF_HOST_ARCH).o" \
			"$(SELF_REBUILD)/$$fixture$(SELF_HOST_SUFFIX)" --zig "$(ZIG)"; \
	done
	$(PYTHON) scripts/check_self_host_native.py --compiler $(SELF_REBUILD)/dewdrop-native$(SELF_HOST_SUFFIX) \
		--fixtures $(SELF_REBUILD)/fixtures --rebuild --rebuild-native x86_64 --rebuild-native aarch64 \
		--probe $(SELF_REBUILD)/probe$(SELF_HOST_SUFFIX) $(foreach probe,$(SELF_PROBES),--execution-probe $(SELF_REBUILD)/$(probe)$(SELF_HOST_SUFFIX)) \
		--report $(SELF_REBUILD)/native-measurements.json
