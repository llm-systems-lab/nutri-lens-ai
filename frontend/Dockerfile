# syntax=docker/dockerfile:1

# --- Build stage: compile the Vite app with Yarn (unchanged workflow) ---
# Node version matches the pin in frontend/.nvmrc and the CI workflow (Node 24).
FROM node:24-alpine AS build

WORKDIR /app

# Corepack uses the Yarn version pinned in package.json (yarn@1.22.22).
ENV COREPACK_ENABLE_DOWNLOAD_PROMPT=0
RUN corepack enable

# Install dependencies first so this layer is cached until the lockfile changes.
COPY package.json yarn.lock ./
RUN yarn install --frozen-lockfile

COPY . .

# The browser calls the API on the same origin; nginx (below) proxies /api and
# /health to the backend over the Compose network. An empty value keeps the
# client's requests relative (see src/api.ts), so no host is baked in.
ARG VITE_API_URL=""
ENV VITE_API_URL=$VITE_API_URL

RUN yarn build

# --- Runtime stage: serve the static build with nginx ---
FROM nginx:1.27-alpine AS runtime

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
