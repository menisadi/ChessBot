FROM public.ecr.aws/lambda/python:3.13

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Install locked runtime dependencies into the function's root
COPY pyproject.toml uv.lock ./
RUN uv export --frozen --no-dev --no-hashes --no-emit-project -o /tmp/requirements.txt \
    && uv pip install --no-cache --target "${LAMBDA_TASK_ROOT}" -r /tmp/requirements.txt

COPY bot.py storage.py lambda_handler.py fenToImage.py book.bin ./
COPY Engines ./Engines
COPY pgn2gif ./pgn2gif
COPY staunty ./staunty

CMD ["lambda_handler.handler"]
