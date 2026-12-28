FROM mambaorg/micromamba:2.0.8

WORKDIR /app/data-pipeline
RUN micromamba install -y -n base -c conda-forge python=3.12 osmium-tool=1.19.1 \
    && micromamba clean --all --yes
COPY --chown=$MAMBA_USER:$MAMBA_USER scripts/download_osm.py scripts/filter_osm.py scripts/
COPY --chown=$MAMBA_USER:$MAMBA_USER filters/ filters/
COPY --chown=$MAMBA_USER:$MAMBA_USER reference/colombia-colmaps.osm.pbf reference/
RUN mkdir -p raw processed
ENV PYTHONUNBUFFERED=1
CMD ["python", "scripts/filter_osm.py"]
