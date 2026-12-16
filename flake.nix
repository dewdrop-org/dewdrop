{
  description = "Dewdrop — Self-hosted AOT compiler and toolchain for the Dew programming language";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  };

  outputs = { self, nixpkgs }:
    let
      supportedSystems = [
        "x86_64-linux"
        "aarch64-linux"
      ];

      forAllSystems = f:
        nixpkgs.lib.genAttrs supportedSystems (system: f nixpkgs.legacyPackages.${system});

      # Release tag used to bootstrap the self-hosted compiler in `nix build`.
      # On your first `nix build`, Nix will print the expected SRI hash for your
      # architecture — paste it into `seedHashes` below.
      seedVersion = "v0.2.0";
      seedHashes = {
        x86_64-linux = nixpkgs.lib.fakeHash;
        aarch64-linux = nixpkgs.lib.fakeHash;
      };

      platformFor = system:
        {
          x86_64-linux = "linux-x86_64";
          aarch64-linux = "linux-aarch64";
        }.${system};
    in
    {
      packages = forAllSystems (pkgs:
        let
          system = pkgs.stdenv.hostPlatform.system;
          platform = platformFor system;

          seedTarball = pkgs.fetchurl {
            url = "https://github.com/dewdrop-org/dewdrop/releases/download/${seedVersion}/dewdrop-${platform}.tar.gz";
            hash = seedHashes.${system};
          };

          # Tools needed at runtime by `dew build` / `dew link` / `dew run`
          runtimePath = pkgs.lib.makeBinPath [
            pkgs.clangStdenv.cc
            pkgs.llvmPackages.lld
            pkgs.llvmPackages.llvm
            pkgs.binutils
          ];

          dewdrop = pkgs.clangStdenv.mkDerivation {
            pname = "dewdrop";
            version = "0.2.0";
            src = ./.;

            # Freestanding runtime stubs use -ffreestanding -Werror and -no-pie,
            # which conflict with Nixpkgs cc-wrapper hardening flags and extra args.
            hardeningDisable = [ "all" ];
            NIX_CFLAGS_COMPILE = "-Qunused-arguments -Wno-unused-command-line-argument";

            # Binaries are already stripped with --strip-section-headers by the build;
            # running Nix's strip/patchelf hooks on section-header-stripped ELFs fails.
            dontStrip = true;
            dontPatchELF = true;

            nativeBuildInputs = [
              pkgs.just
              pkgs.python3
              pkgs.llvmPackages.lld
              pkgs.llvmPackages.llvm
              pkgs.binutils
              pkgs.makeWrapper
              pkgs.gnutar
              pkgs.gzip
              pkgs.diffutils
              pkgs.gnused
              pkgs.gnugrep
            ];

            # OpenSSL is dynamically linked by `dewpkg` (--allow-extern libc --host-tls).
            buildInputs = [
              pkgs.openssl
            ];

            buildPhase = ''
              runHook preBuild

              export HOME="$TMPDIR/home"
              export XDG_CACHE_HOME="$TMPDIR/cache"
              mkdir -p "$HOME" "$XDG_CACHE_HOME"

              # Extract the pinned bootstrap seed compiler (static zero-libc binary).
              seed_dir="$TMPDIR/dew-seed"
              mkdir -p "$seed_dir"
              tar -xzf "${seedTarball}" -C "$seed_dir"
              seed_bin="$(find "$seed_dir" -maxdepth 2 -type f -name dewdrop -print -quit)"
              if [[ -z "$seed_bin" ]]; then
                echo "error: seed archive did not contain a dewdrop binary" >&2
                exit 1
              fi
              chmod +x "$seed_bin"

              export SELF_HOST_PLATFORM="${platform}"
              export DEW_SEED_COMPILER="$seed_bin"
              export PYTHON="${pkgs.python3}/bin/python3"

              # 1. Build the self-hosted compiler (3-stage fixed-point on x86_64-linux).
              just self-host

              # 2. Produce and verify the stripped compiler binary.
              if [[ "${platform}" == "linux-x86_64" ]]; then
                just release-linux
              else
                cp --preserve=mode build/dewdrop-dew build/dewdrop-dew-stripped
                strip -s --strip-section-headers \
                  --remove-section=.eh_frame \
                  --remove-section=.eh_frame_hdr \
                  --remove-section=.comment \
                  build/dewdrop-dew-stripped
              fi

              # 3. Build all standalone native tools (dew, dewlink, dewfmt, dewbug,
              #    dewtest, dewbench, dewdis, dewpkg).
              python3 scripts/build_release_tools.py "${platform}" \
                --compiler build/dewdrop-dew-stripped \
                --out-dir build/release-tools

              runHook postBuild
            '';

            installPhase = ''
              runHook preInstall

              # Keep binaries alongside runtime/ and stdlib/ (without self_host/, so
              # runtime caches go to $XDG_CACHE_HOME rather than the read-only store).
              root="$out/lib/dewdrop"
              mkdir -p "$root" "$out/bin"

              install -m 755 build/dewdrop-dew-stripped "$root/dewdrop"
              for tool in dew dewlink dewfmt dewbug dewtest dewbench dewdis dewpkg; do
                if [[ -f "build/release-tools/$tool" ]]; then
                  install -m 755 "build/release-tools/$tool" "$root/$tool"
                fi
              done

              cp -r runtime stdlib "$root/"
              install -m 644 LICENSE "$root/LICENSE"

              for bin in dewdrop dew dewlink dewfmt dewbug dewtest dewbench dewdis dewpkg; do
                if [[ -x "$root/$bin" ]]; then
                  makeWrapper "$root/$bin" "$out/bin/$bin" \
                    --set-default DEW_ROOT "$root" \
                    --set-default NIX_CFLAGS_COMPILE "-Qunused-arguments" \
                    --suffix PATH : "${runtimePath}"
                fi
              done

              runHook postInstall
            '';

            doInstallCheck = true;
            installCheckPhase = ''
              runHook preInstallCheck

              export HOME="$TMPDIR/check-home"
              export XDG_CACHE_HOME="$TMPDIR/check-cache"
              mkdir -p "$HOME" "$XDG_CACHE_HOME" "$TMPDIR/smoke"

              "$out/bin/dew" --version
              "$out/bin/dewfmt" --help >/dev/null
              "$out/bin/dewpkg" --help >/dev/null

              printf 'pub fn main() -> U32 { 42 }\n' > "$TMPDIR/smoke/hello.dew"
              "$out/bin/dew" build -o "$TMPDIR/smoke/hello" "$TMPDIR/smoke/hello.dew"
              set +e
              "$TMPDIR/smoke/hello"
              rc=$?
              set -e
              if [[ "$rc" -ne 42 ]]; then
                echo "smoke binary exited with $rc (expected 42)" >&2
                exit 1
              fi

              runHook postInstallCheck
            '';

            meta = with pkgs.lib; {
              description = "Self-hosted AOT compiler and toolchain for the Dew programming language";
              homepage = "https://dewdrop.sh";
              license = licenses.mit;
              platforms = supportedSystems;
              mainProgram = "dew";
            };
          };
        in
        {
          default = dewdrop;
          inherit dewdrop;
        });

      apps = forAllSystems (pkgs:
        let
          pkg = self.packages.${pkgs.stdenv.hostPlatform.system}.default;
        in
        {
          default = {
            type = "app";
            program = "${pkg}/bin/dew";
          };
          dew = {
            type = "app";
            program = "${pkg}/bin/dew";
          };
          dewdrop = {
            type = "app";
            program = "${pkg}/bin/dewdrop";
          };
        });

      devShells = forAllSystems (pkgs:
        let
          mkClangShell = pkgs.mkShell.override { stdenv = pkgs.clangStdenv; };

          # Nixpkgs' wabt (< 1.0.37) does not enable multi-memory by default,
          # whereas Dewdrop pins wabt 1.0.42 in .mise.toml where it is default-on.
          wabtMultiMem = pkgs.symlinkJoin {
            name = "wabt-multi-memory";
            paths = [ pkgs.wabt ];
            nativeBuildInputs = [ pkgs.makeWrapper ];
            postBuild = ''
              for bin in wasm-validate wat2wasm wasm2wat; do
                if [[ -e "$out/bin/$bin" ]]; then
                  rm "$out/bin/$bin"
                  makeWrapper "${pkgs.wabt}/bin/$bin" "$out/bin/$bin" \
                    --add-flags "--enable-multi-memory"
                fi
              done
            '';
          };

          corePackages = [
            pkgs.just
            pkgs.python3
            pkgs.llvmPackages.lld
            pkgs.llvmPackages.llvm
            pkgs.binutils
            pkgs.curl
            pkgs.gnutar
            pkgs.gzip
            # Wasm / LSP / formatter tooling
            pkgs.wasmtime
            pkgs.wasm-tools
            wabtMultiMem
            pkgs.binaryen
            pkgs.nodejs
          ];
        in
        {
          default = mkClangShell {
            hardeningDisable = [ "all" ];
            NIX_CFLAGS_COMPILE = "-Qunused-arguments -Wno-unused-command-line-argument";

            packages = corePackages;
            buildInputs = [ pkgs.openssl ];

            shellHook = ''
              export SELF_HOST_PLATFORM="${platformFor pkgs.stdenv.hostPlatform.system}"
              echo "Dewdrop NixOS devShell ready ($SELF_HOST_PLATFORM)"
              echo "  Build compiler & tools:  just self-host && just tools"
              echo "  Run smoke tests:         just check-cli"
            '';
          };

          # Extended shell with QEMU (cross-target checks) and uv (Python wasmtime tests)
          full = mkClangShell {
            hardeningDisable = [ "all" ];
            NIX_CFLAGS_COMPILE = "-Qunused-arguments -Wno-unused-command-line-argument";

            packages = corePackages ++ [
              pkgs.qemu
              pkgs.uv
            ];
            buildInputs = [ pkgs.openssl ];

            shellHook = ''
              export SELF_HOST_PLATFORM="${platformFor pkgs.stdenv.hostPlatform.system}"
              echo "Dewdrop NixOS full devShell ready ($SELF_HOST_PLATFORM)"
              echo "  Build compiler & tools:  just self-host && just tools"
              echo "  Full pre-PR suite:       just pre-pr"
            '';
          };
        });
    };
}
