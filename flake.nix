{
  description = "NBA Clutch Notifier";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";
  };

  outputs = { self, nixpkgs }:
    let
      supportedSystems = [ "x86_64-linux" "aarch64-linux" ];
      forAllSystems = nixpkgs.lib.genAttrs supportedSystems;
      nixpkgsFor = forAllSystems (system: import nixpkgs { inherit system; });

      commonModule = { config, lib, pkgs, ... }:
        with lib;
        let
          cfg = config.services."clutch-notifier";
        in
        {
          options.services."clutch-notifier" = {
            enable = mkEnableOption "NBA Clutch Notifier";
            pointDifferential = mkOption {
              type = types.int;
              default = 5;
              description = "Maximum point differential to trigger notification.";
            };
            minutesRemaining = mkOption {
              type = types.int;
              default = 5;
              description = "Maximum minutes remaining in the 4th/OT to trigger notification.";
            };
            pollInterval = mkOption {
              type = types.int;
              default = 60;
              description = "Seconds between checks.";
            };
            package = mkOption {
              type = types.package;
              default = self.packages.${pkgs.system}.default;
              description = "The package to use for the notifier.";
            };
          };

          config = mkIf cfg.enable {
            systemd.user.services."clutch-notifier" = {
              description = "NBA Clutch Notifier";
              wantedBy = [ "graphical-session.target" ];
              partOf = [ "graphical-session.target" ];
              serviceConfig = {
                ExecStart = "${cfg.package}/bin/clutch-notifier";
                Environment = [
                  "CLUTCH_POINT_DIFF=${toString cfg.pointDifferential}"
                  "CLUTCH_MINS_REMAINING=${toString cfg.minutesRemaining}"
                  "CLUTCH_POLL_INTERVAL=${toString cfg.pollInterval}"
                ];
                Restart = "always";
                RestartSec = "10";
              };
            };
          };
        };
    in
    {
      packages = forAllSystems (system:
        let
          pkgs = nixpkgsFor.${system};
        in
        {
          default = pkgs.stdenv.mkDerivation {
            pname = "clutch-notifier";
            version = "0.1.0";
            src = ./.;
            
            buildInputs = [
              (pkgs.python3.withPackages (ps: with ps; [
                requests
                pydbus
                pygobject3
              ]))
            ];

            nativeBuildInputs = [ pkgs.makeWrapper ];

            installPhase = ''
              mkdir -p $out/bin
              cp clutch_notifier.py $out/bin/clutch-notifier-script
              makeWrapper ${pkgs.python3.withPackages (ps: with ps; [ requests pydbus pygobject3 ])}/bin/python3 $out/bin/clutch-notifier \
                --add-flags "$out/bin/clutch-notifier-script" \
                --prefix PATH : ${pkgs.lib.makeBinPath [ pkgs.xdg-utils pkgs.libnotify ]}
            '';

            meta = with pkgs.lib; {
              description = "Check for clutch NBA games and notify";
              license = licenses.mit;
              platforms = platforms.linux;
            };
          };
        }
      );

      homeManagerModules.default = commonModule;
      nixosModules.default = commonModule;
    };
}
