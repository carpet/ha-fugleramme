# Fugleramme for Home Assistant

A Home Assistant app (formerly called an add-on) that runs
[fugleramme](https://github.com/arnegiacomo/fugleramme), which turns
[BirdNET-Go](https://github.com/tphakala/birdnet-go) detections into collages
of illustrated birds. Home Assistant can fetch the pictures from the app, for
example to send them to a digital photo frame.

This repository only packages fugleramme for Home Assistant. It is not
affiliated with or endorsed by fugleramme's author.

## Requirements

- Home Assistant OS or Supervised (the app needs the Supervisor).
- amd64.
- BirdNET-Go reachable from Home Assistant.
- About 2 GB of free disk while the app builds; the installed app takes about
  600 MB.

## Install

1. Add the app repository:

   [![Open your Home Assistant instance and add this app repository.](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fcarpet%2Fha-fugleramme)

   Or by hand: **Settings > Apps > App store**, the menu, **Repositories**,
   then `https://github.com/carpet/ha-fugleramme`.
2. Install **Fugleramme**. Home Assistant builds it on your machine, which
   downloads fugleramme's source (about 340 MB) and takes several minutes.
3. On the app's **Configuration** tab, set **BirdNET-Go address**, then start
   the app.

See [the app's documentation](fugleramme/DOCS.md) for settings and picture
URLs.

## How it differs from joergzschimmer/ha-fugleramme

[joergzschimmer/ha-fugleramme](https://github.com/joergzschimmer/ha-fugleramme)
is an earlier, separate wrapper with the same repository name. This one builds
a pinned fugleramme commit for amd64 with a Dockerfile adapted from upstream's,
opens the admin page only through Home Assistant's Ingress, and gives Home
Assistant Core read-only access: pictures and status, not the admin page.

## Licences

The packaging files in this repository are MIT licensed (see
[LICENSE](LICENSE)). The repository contains none of fugleramme's code or
assets: the build downloads them from GitHub. fugleramme's code, artwork,
fonts and data come under their own licences; see upstream's
[License section](https://github.com/arnegiacomo/fugleramme#license) and its
ATTRIBUTION files, which the built app also carries under `/app`.
