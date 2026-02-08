# NBA Clutch Notifier 🏀

A Linux service that monitors live NBA games for "clutch" situations and sends desktop notifications with direct links to live streams.

## Features

- **Real-time Monitoring**: Polls the ESPN Scoreboard API for live game data.
- **Clutch Detection**: Automatically identifies games in the 4th quarter or Overtime with:
  - ≤ 5 points score differential.
  - ≤ 5 minutes remaining on the clock.
- **Stream Integration**: Maps games to [streamed.pk](https://streamed.pk) and provides a clickable notification to open the stream.
- **Nix Support**: Provides a Flake with NixOS and Home Manager modules for easy installation and management.
- **Smart Notifications**: Uses D-Bus for interactive notifications and prevents duplicate alerts for the same game.

## Installation

### Using Nix Flakes

Add the flake to your inputs:

```nix
{
  inputs.clutch-notifier.url = "github:borisbabic/clutch-notifier";
  # ...
}
```

### NixOS Module

Add the module to your `nixosConfigurations`:

```nix
{
  modules = [
    inputs.clutch-notifier.nixosModules.default
    {
      services.clutch-notifier.enable = true;
      # Optional configuration
      # services.clutch-notifier.pointDifferential = 5;
      # services.clutch-notifier.minutesRemaining = 5;
    }
  ];
}
```

### Home Manager Module

Add the module to your Home Manager configuration:

```nix
{
  imports = [
    inputs.clutch-notifier.homeManagerModules.default
  ];
  
  services.clutch-notifier.enable = true;
}
```

## Configuration

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `services.clutch-notifier.enable` | bool | `false` | Enable the service. |
| `services.clutch-notifier.pointDifferential` | int | `5` | Max score difference for clutch detection. |
| `services.clutch-notifier.minutesRemaining` | int | `5` | Max minutes left in 4th/OT for clutch detection. |
| `services.clutch-notifier.pollInterval` | int | `60` | Polling interval in seconds. |

## Development

To run the notifier directly from the repository:

```bash
nix run github:borisbabic/clutch-notifier
```

## License

MIT
