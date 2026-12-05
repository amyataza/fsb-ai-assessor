# Hugging Face Space (Docker SDK). Project 1 (the FSB report index) is fetched at a pinned commit; the report
# itself is downloaded from the FSB at build time and never stored in either repository.
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 user

USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH
WORKDIR /home/user/app

ARG FSB_RAG_COMMIT=__FSB_RAG_COMMIT__
RUN git clone https://github.com/amyataza/fsb-ai-assistant.git /home/user/fsb-rag \
    && git -C /home/user/fsb-rag checkout $FSB_RAG_COMMIT

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Bake the embedding model, the report and the chunk vectors into the image so a cold start embeds nothing.
ENV FASTEMBED_CACHE_PATH=/home/user/.fastembed_cache
RUN cd /home/user/fsb-rag && python scripts/fetch_pdf.py && python scripts/build_index.py

COPY --chown=user . .
ENV PYTHONPATH=/home/user/fsb-rag GRADIO_SERVER_NAME=0.0.0.0 GRADIO_SERVER_PORT=7860
EXPOSE 7860
CMD ["python", "app.py"]
