FROM ruby:3.3.14 AS imagemagick-build

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential ca-certificates curl inkscape libbz2-dev libfontconfig1-dev \
        libfreetype6-dev libjpeg-dev liblcms2-dev libltdl-dev liblzma-dev \
        libpng-dev librsvg2-dev libtiff-dev libwebp-dev libxml2-dev pkg-config \
    && rm -rf /var/lib/apt/lists/*

ARG IMAGEMAGICK_VERSION=7.1.2-26
ARG IMAGEMAGICK_SHA256=D63594E334E1C410F600FB9370D78D49E4DC6F315722CA4BA083E864E5C354CB
RUN curl -fsSL "https://github.com/ImageMagick/ImageMagick/archive/refs/tags/${IMAGEMAGICK_VERSION}.tar.gz" \
        -o /tmp/imagemagick.tar.gz \
    && echo "${IMAGEMAGICK_SHA256}  /tmp/imagemagick.tar.gz" | sha256sum --check \
    && tar -xzf /tmp/imagemagick.tar.gz -C /tmp \
    && cd "/tmp/ImageMagick-${IMAGEMAGICK_VERSION}" \
    && ./configure --prefix=/usr/local --enable-hdri --with-fontconfig=yes --with-freetype=yes \
        --with-rsvg=yes --with-webp=yes \
    && make -j"$(nproc)" \
    && make install \
    && ldconfig \
    && rm -rf "/tmp/ImageMagick-${IMAGEMAGICK_VERSION}" /tmp/imagemagick.tar.gz

FROM ruby:3.3.14

# Install Python (for the Obsidian converter), ImageMagick SVG/runtime delegates, and WebP tools.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        python3 python3-pip ca-certificates inkscape webp fonts-dejavu-core libcairo2 \
        libbz2-1.0 libfontconfig1 libfreetype6 libjpeg62-turbo liblcms2-2 \
        libltdl7 liblzma5 libpng16-16 librsvg2-2 libtiff6 libwebp7 libxml2 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=imagemagick-build /usr/local /usr/local
RUN ldconfig \
    && magick -version \
    && magick -list format | grep -F 'Scalable Vector Graphics (RSVG'

COPY requirements.txt /tmp/requirements.txt
RUN python3 -m pip install --break-system-packages --no-cache-dir -r /tmp/requirements.txt

WORKDIR /_site

# Copy Gemfiles and install gems at image build time to avoid long startup
COPY Gemfile Gemfile.lock /_site/
RUN bundle config set --local path /usr/local/bundle \
 && bundle install --jobs 4 --retry 3 || true

# Copy entrypoint into image (volume mount will override /_site at runtime but not /usr/local/bin)
COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh
