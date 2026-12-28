FROM node:22-alpine AS builder

WORKDIR /app
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci
COPY frontend ./
# Next.js rewrites are compiled into the build output, so the API target must
# be set at build time for container-to-container networking.
ENV NEXT_TELEMETRY_DISABLED=1 \
    ULTRON_API_URL=http://backend:8000
RUN npm run build

FROM node:22-alpine

WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    ULTRON_API_URL=http://backend:8000 \
    PORT=3000 \
    HOSTNAME=0.0.0.0

COPY --from=builder /app/package*.json ./
RUN npm ci --omit=dev
COPY --from=builder /app/.next ./.next
COPY --from=builder /app/next.config.js ./next.config.js

EXPOSE 3000
CMD ["npm", "run", "start"]
