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
SELF_HOST_EXE ?= build/dewdrop-dew

.PHONY: all check check-encoders check-cross check-wasm-runtime check-desktop check-bootstrap self-host check-self-host-native check-self-host-rebuild

all: build/dewdrop

build/dewdrop: Makefile .mise.toml $(wildcard compiler/*.goose compiler/*.c compiler/*.build)
	mkdir -p build
	$(GOOSE) build compiler/dewdrop.goose -O2 -o $@

check:
	$(PYTHON) scripts/check.py --goose "$(GOOSE)" --cc "$(CC)" --zig "$(ZIG)" \
		--wasm-validate "$(WASM_VALIDATE)" --wasm2wat "$(WASM2WAT)" \
		--objdump "$(OBJDUMP)" --readelf "$(READELF)" \
		--llvm-mc "$(LLVM_MC)" --llvm-objcopy "$(LLVM_OBJCOPY)"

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
	$(PYTHON) scripts/check_self_host_native.py --oracle build/dewdrop --fixtures build/self-rebuild/fixtures
	$(PYTHON) scripts/check_self_host_wasm.py --compiler "$(SELF_HOST_EXE)" --zig "$(ZIG)" \
		--fixtures build/self-rebuild/fixtures --output build/self-rebuild
