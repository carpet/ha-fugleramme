# fugleramme (https://github.com/arnegiacomo/fugleramme) as a Home Assistant app.
#
# Adapted from upstream's Dockerfile at the pinned commit: the build stage is
# upstream's, the runtime stage is changed for Home Assistant, and the source
# is fetched by commit and checksum instead of taken from a build context. Re-sync
# both stages by hand when the commit moves. run.sh and gate.py are the entry
# point. Upstream's code and assets are not copied into
# this repository; the build downloads them.

# Pinned upstream commit, and the sha256 of GitHub's tarball of it.
ARG FUGLERAMME_COMMIT=3d4583f7f43b8c1265b4ee829576882a48873bb1
ARG FUGLERAMME_SHA256=29353f17338b44d3e2c8831406634b13497f71e620873891f32069d5777fa2d0


FROM python:3.12-slim-bookworm AS source
ARG FUGLERAMME_COMMIT
ARG FUGLERAMME_SHA256
ADD --checksum=sha256:${FUGLERAMME_SHA256} \
    https://codeload.github.com/arnegiacomo/fugleramme/tar.gz/${FUGLERAMME_COMMIT} /src.tgz
# Only what upstream's .dockerignore lets into its own build.
RUN mkdir /src \
    && tar -xzf /src.tgz -C /src --strip-components=1 \
       fugleramme-${FUGLERAMME_COMMIT}/pyproject.toml \
       fugleramme-${FUGLERAMME_COMMIT}/uv.lock \
       fugleramme-${FUGLERAMME_COMMIT}/README.md \
       fugleramme-${FUGLERAMME_COMMIT}/LICENSE \
       fugleramme-${FUGLERAMME_COMMIT}/src \
       fugleramme-${FUGLERAMME_COMMIT}/assets \
    && rm /src.tgz \
    && find /src -name __pycache__ -prune -exec rm -rf {} + \
    && find /src -name '*.pyc' -delete


FROM python:3.12-slim-bookworm AS build

COPY --from=ghcr.io/astral-sh/uv:0.12.5 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON=/usr/local/bin/python \
    UV_PYTHON_DOWNLOADS=never

# The package must sit at /app/src: config.REPO_ROOT is derived from it.
WORKDIR /app

COPY --from=source /src/pyproject.toml /src/uv.lock ./
RUN uv sync --locked --no-install-project --no-dev

COPY --from=source /src/README.md /src/LICENSE ./
COPY --from=source /src/src ./src
RUN uv sync --locked --no-dev


FROM python:3.12-slim-bookworm
ARG FUGLERAMME_COMMIT

RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata libfribidi0 ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --gid 1000 fugleramme \
    && useradd --uid 1000 --gid 1000 --no-create-home --shell /usr/sbin/nologin fugleramme

WORKDIR /app

COPY --from=build /app/.venv ./.venv

COPY --from=source /src/LICENSE ./LICENSE
COPY --from=source /src/assets/ATTRIBUTION.md /src/assets/bird_sizes.csv /src/assets/birdnet_aliases.json /src/assets/bird_labels.txt ./assets/
COPY --from=source /src/assets/fonts ./assets/fonts
COPY --from=source /src/assets/artwork/custom ./assets/artwork/custom
COPY --from=source /src/assets/artwork/classic/ATTRIBUTION.md /src/assets/artwork/classic/manifest.json /src/assets/artwork/classic/geometry.json ./assets/artwork/classic/
COPY --from=source /src/assets/artwork/classic/perches ./assets/artwork/classic/perches
COPY --from=source /src/assets/artwork/classic/birds ./assets/artwork/classic/birds
COPY --from=source /src/src ./src

ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    TZ=UTC \
    FUGLERAMME_CONTAINER=1 \
    FUGLERAMME_UPDATE_COMMAND="Update the Fugleramme app in Home Assistant"

RUN python -c "from fugleramme.config import REPO_ROOT; assert str(REPO_ROOT) == '/app', REPO_ROOT"

COPY run.sh gate.py /app/
RUN chmod 755 /app/run.sh

LABEL org.opencontainers.image.source="https://github.com/carpet/ha-fugleramme" \
      io.github.fugleramme.commit="${FUGLERAMME_COMMIT}"

# Stays root: run.sh prepares /data/fugleramme, then drops to uid 1000.
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=3)"

ENTRYPOINT ["/app/run.sh"]
