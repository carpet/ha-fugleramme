# Changelog

## 0.1.2

- Home Assistant Core can again read `/state`, `/collage.png` and the other
  pages fugleramme shows without a password. 0.1.1 allowed it only
  `/preview.png` and `/health`, so anything in Home Assistant reading
  `/state` stopped working.
- The admin page and anything that changes settings stay refused to it.
- A refusal's log line names the refused request.
- Same fugleramme commit as 0.1.0.

## 0.1.1

- Home Assistant Core, and anything else on the host's address, now gets only
  `/preview.png` and `/health`, not the admin page.
- The admin page names updating the app as the way to get a new fugleramme
  release.
- The log no longer shows the Ingress path.
- Same fugleramme commit as 0.1.0.

## 0.1.0

- First version. Builds fugleramme at commit
  [3d4583f](https://github.com/arnegiacomo/fugleramme/commit/3d4583f7f43b8c1265b4ee829576882a48873bb1)
  (main, 2026-12-12; after v1.0.0).
