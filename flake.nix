{
  description = "Self-learning Agents";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs =
    {
      self,
      nixpkgs,
      flake-utils,
    }:
    flake-utils.lib.eachDefaultSystem (
      system:
      let
        pkgs = import nixpkgs {
          inherit system;
          config.allowUnfree = true;
        };
      in
      {
        devShells.default = pkgs.mkShell {
          buildInputs = [
            pkgs.playwright-driver.browsers
            pkgs.uv
            pkgs.patchelf
          ]
          ++ (with pkgs; [
            glib
            atk
            at-spi2-atk
            gtk3
            pango
            cairo
            gdk-pixbuf
            libgbm
            nss
            libxkbcommon
            xorg.libXcomposite
            xorg.libXdamage
            xorg.libXfixes
            xorg.libXrandr
            alsa-lib
            cups
            dbus
            expat
            libdrm
            mesa
            nspr
            xorg.libX11
            xorg.libxcb
            xorg.libXext
          ]);

          shellHook = ''
            # Set up Playwright browsers path
            export PLAYWRIGHT_BROWSERS_PATH=${pkgs.playwright-driver.browsers}
            export PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS=true

            # Add binary path to PATH
            export PATH="$PWD/.venv/bin:$PATH"
            
            # Library path for browsers
            export LD_LIBRARY_PATH="${pkgs.lib.makeLibraryPath [
              pkgs.glib
              pkgs.nss
              pkgs.nspr
              pkgs.at-spi2-atk
              pkgs.libdrm
              pkgs.libxkbcommon
              pkgs.mesa
              pkgs.alsa-lib
              pkgs.cups
              pkgs.dbus
              pkgs.expat
              pkgs.cairo
              pkgs.pango
              pkgs.gtk3
              pkgs.gdk-pixbuf
              pkgs.xorg.libX11
              pkgs.xorg.libXcomposite
              pkgs.xorg.libXdamage
              pkgs.xorg.libXext
              pkgs.xorg.libXfixes
              pkgs.xorg.libXrandr
              pkgs.xorg.libxcb
            ]}:$LD_LIBRARY_PATH"
          '';
        };
      }
    );
}
