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
SELF_PROBES = $(shell $(PYTHON) scripts/self_host_matrix.py execution-probes)
SELF_PARITY_COMPILER ?= $(SELF_REBUILD)/dewdrop-native$(SELF_HOST_SUFFIX)
SELF_PARITY_FIXTURES ?= $(SELF_REBUILD)/fixtures
SELF_PARITY_PROBE ?= $(SELF_REBUILD)/probe$(SELF_HOST_SUFFIX)
SELF_PARITY_PROBE_DIRECTORY ?= $(SELF_REBUILD)
SELF_PARITY_PROBE_SUFFIX ?= $(SELF_HOST_SUFFIX)
SELF_PARITY_REPORT ?= $(SELF_REBUILD)/native-measurements.json

.PHONY: all check check-stdlib check-stdlib-self-host check-output-parity check-encoders check-cross check-wasm-runtime check-desktop check-bootstrap self-host check-self-host-native check-self-host-rebuild check-self-host-native-rebuild check-self-host-parity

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

check-output-parity: build/dewdrop
	$(PYTHON) scripts/check_bootstrap_output_parity.py --compiler build/dewdrop --goose "$(GOOSE)"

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
	$(MAKE) check-self-host-parity
ifeq ($(SELF_HOST_PLATFORM),linux-x86_64)
	$(PYTHON) scripts/check_native_fp_effects.py --oracle build/dewdrop \
		--compiler "$(SELF_REBUILD)/dewdrop-native" --cc "$(CC)"
endif

check-self-host-parity:
	$(PYTHON) scripts/check_self_host_parity.py --compiler "$(SELF_PARITY_COMPILER)" \
		--fixtures "$(SELF_PARITY_FIXTURES)" \
		--probe "$(SELF_PARITY_PROBE)" --execution-probe-directory "$(SELF_PARITY_PROBE_DIRECTORY)" \
		--execution-probe-suffix "$(SELF_PARITY_PROBE_SUFFIX)" --report "$(SELF_PARITY_REPORT)"
