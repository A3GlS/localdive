# localdive brand kit

The localdive mark is an open pointer ring with a centre dot, a short stem and a foot. The logo pairs it with the wordmark `localdive` set in Archivo.

## Files

| Use | File |
|---|---|
| Logo on a light background | `svg/localdive-logo-on-light.svg`, `png/localdive-logo-on-light-1600.png` |
| Logo on a dark background | `svg/localdive-logo-on-dark.svg`, `png/localdive-logo-on-dark-1600.png` |
| Mark alone on a light background | `svg/localdive-mark.svg`, `png/localdive-mark-1024.png` |
| Mark alone on a dark background | `svg/localdive-mark-on-dark.svg` |
| App icon (512 px tile, corner radius 112) | `svg/localdive-appicon.svg`, `png/localdive-appicon-1024.png` |
| Favicon, the app icon tile at small size (reads on light and dark tabs) | `favicon/favicon.svg` |
| The same favicon for older browsers (16, 32 and 48 px in one file) | `favicon/favicon.ico` |
| The same favicon as a 32 px PNG | `favicon/favicon-32.png` |
| Home screen icon (180 px, opaque) | `favicon/apple-touch-icon.png` |

The logo and mark PNGs have transparent backgrounds. The app icon PNG and the favicons have transparent rounded corners. The home screen icon is a full opaque square, because iOS rounds the corners itself.

## Colour

| Role | Light surfaces | Contrast on #FFFFFF / #FDF8F1 | Dark surfaces | Contrast on #0D1117 / #12171D |
|---|---|---|---|---|
| Ink | `#14231E` | 16.29 / 15.42 | `#EDF3EE` | 16.81 / 16.00 |
| Accent | `#176B58` | 6.40 / 6.06 | `#74C3A8` | 9.11 / 8.67 |

| App icon | Colour | Contrast on the tile |
|---|---|---|
| Tile | `#F2F5F0` | |
| Ink | `#14231E` | 14.81 |
| Accent | `#176B58` | 5.82 |

README icon colour: `#398672`, 4.35 on #FFFFFF and 4.35 on #0D1117.

## Usage

- Pick the file that matches the background: on-light files for white or paper, on-dark files for dark surfaces. In a README, use a `<picture>` element with the dark logo as the `prefers-color-scheme: dark` source.
- Keep clear space around the logo of at least half the height of the mark.
- Smallest sizes: 16 px for the mark, 120 px wide for the logo.
- The wordmark is drawn as outlined paths, so it looks the same everywhere. Use the supplied files and leave the letters as they are.
- Do not recolour, rotate, stretch, outline or add effects to the mark.

## Font

Archivo, wght 600, wdth 112, tracking -0.035 em (the localdive site header setting). Source: `Archivo[wdth,wght].ttf` from [google/fonts](https://github.com/google/fonts/tree/86aced91de05cd4f96a06838124cca45be337b2b/ofl/archivo) at commit `86aced91de05`. Licence: SIL Open Font License 1.1. The letters are converted to paths, so the font is not needed to display the logo.
