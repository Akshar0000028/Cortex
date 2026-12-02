FROM node:24-alpine AS build
WORKDIR /srv
COPY frontend/package*.json ./
RUN npm ci
COPY frontend ./
ARG API_INTERNAL_URL=http://api:8000
ENV API_INTERNAL_URL=$API_INTERNAL_URL
RUN npm run build
FROM node:24-alpine
WORKDIR /srv
ENV NODE_ENV=production HOSTNAME=0.0.0.0 PORT=3000 API_INTERNAL_URL=http://api:8000
COPY --from=build --chown=node:node /srv/dist ./dist
COPY --from=build --chown=node:node /srv/server.mjs ./server.mjs
USER node
EXPOSE 3000
CMD ["node", "server.mjs"]
