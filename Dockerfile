# Two images from one file. `docker build .` (no --target) builds the last stage: the HOSTED version, where visitors paste
# their own API key and nothing is shared between them (not for running on your own computer). `--target local` builds
# the one for your own computer: no sign-in, one library, your own key in Settings. See the README ("Run it with Docker").
FROM python:3.12-slim AS local

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core fonts-wqy-microhei \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 oh
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir /data && chown oh /data

USER oh
ENV HOST=0.0.0.0 PORT=8787 DATA_DIR=/data
VOLUME /data
EXPOSE 8787
CMD ["python", "app.py"]


FROM local AS hosted
ENV OH_HOSTED=1 OH_BASE_PATH=/open-higgsfield
