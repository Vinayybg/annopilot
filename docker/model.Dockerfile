FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/cache/hf \
    TORCH_HOME=/cache/torch \
    MPLCONFIGDIR=/cache/mpl

# OpenCV (pulled in by supervision/rfdetr) needs these shared libraries.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# CPU-only PyTorch keeps the image a few GB smaller than the default CUDA build.
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu

COPY apps/model/pyproject.toml ./
COPY apps/model/app ./app
RUN pip install --no-cache-dir ".[rfdetr,openvocab]"

RUN useradd --create-home appuser && mkdir -p /cache /models && chown -R appuser /cache
USER appuser

EXPOSE 8001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
