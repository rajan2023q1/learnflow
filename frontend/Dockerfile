# LearnFlow frontend — Vite/React build served by nginx on Cloud Run.
# Build context is the frontend/ directory.

# --- Build stage: compile the SPA to static assets in /app/dist ---
FROM node:22-slim AS build
WORKDIR /app

# Install deps first (needs devDependencies: tsc + vite) for cached layers.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

# --- Serve stage: nginx serving the built dist on 8080 with SPA fallback ---
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

# Cloud Run's default container port.
EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]
