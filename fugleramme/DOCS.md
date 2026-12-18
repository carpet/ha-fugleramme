# Fugleramme

Runs [fugleramme](https://github.com/arnegiacomo/fugleramme), which renders
collages of illustrated birds from your
[BirdNET-Go](https://github.com/tphakala/birdnet-go) detections.

## Settings

The options on the **Configuration** tab seed fugleramme's settings:

- **BirdNET-Go address** (required): BirdNET-Go's base URL, for example
  `http://homeassistant.local:8080`.
- **Bird name language**: `station` uses BirdNET-Go's own locale; or a code
  such as `en`.
- **Picture size** and **Picture shape**: the size of pictures from
  `/preview.png`.
- **Log level**.

Everything else is on fugleramme's admin page: **Open web UI**, or
**Fugleramme** in the sidebar (administrators only) once you turn on **Show in
sidebar** on the app's **Info** tab. Once you save settings
on the admin page, they win over the options above, which then have no
effect.

## Pictures for automations

Home Assistant can fetch pictures from the app at
`http://<hostname>:8080/preview.png`, where `<hostname>` is shown on the app's
**Info** tab and in its log at start (`run.sh: hostname=...`). Examples:

| Picture | Query |
|---|---|
| Spotlight collage | `?spotlight=true&primary_language=station` |
| Collage with a key to the names | `?show_names=true&name_key=true&primary_language=station` |
| Newest arrival | `?mode=arrival&show_names=true&primary_language=station` |

Do not set an admin password in fugleramme: it would also protect
`/preview.png`, and Home Assistant could no longer fetch pictures.

## Who can reach it

fugleramme runs without a password, so anything that can connect to it could
change its settings or make it fetch other URLs. The app therefore lets
connections in by where they come from:

- Home Assistant's Ingress proxy reaches everything, including the admin page.
- Home Assistant Core can read, but not change anything: GET or HEAD of
  `/preview.png`, `/health`, and the pages fugleramme shows to anyone even
  with a password set, such as `/state`, `/collage.png` and the kiosk page.
  It cannot reach the admin page. Apps with host networking and programs on
  the Home Assistant host connect from the same address as Core, so they get
  the same.
- Other apps on the Supervisor network are refused.

Refusals are logged at most once an hour per address, with the refused
request when there is one (`gate: refused ...`). No port is opened on the
host.

## Traffic leaving your network

fugleramme itself checks GitHub once an hour for a new release (it does not
install it), and the admin page's station finder queries BirdWeather. While
the admin page is open, your browser loads logos from cdn.jsdelivr.net and
app.birdweather.com, and the place search queries photon.komoot.io.

## Updating

Each app version builds a fixed fugleramme commit, named in the changelog.
An update downloads fugleramme's source again and rebuilds the app.

fugleramme's admin page may report a newer fugleramme release before this app
has one. It then shows "Update the Fugleramme app in Home Assistant": the
release arrives when a new app version builds it.

The app has a health check. Home Assistant restarts the app when that check
fails only if **Watchdog** is turned on on the app's **Info** tab.

## Licences

The packaging is MIT licensed. fugleramme's code, artwork, fonts and data
come under their own licences: see upstream's
[License section](https://github.com/arnegiacomo/fugleramme#license) and the
ATTRIBUTION files under `/app` in the app.
