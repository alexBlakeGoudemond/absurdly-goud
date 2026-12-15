FROM ruby:3.3.14

# Install Python (for the Obsidian converter) and image conversion tools
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        python3 python3-pip ca-certificates imagemagick webp fonts-dejavu-core libcairo2 \
    && rm -rf /var/lib/apt/lists/*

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
