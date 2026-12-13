FROM node:20-alpine AS build
WORKDIR /app
COPY package.json ./
RUN npm install --no-audit --no-fund
COPY . .
ARG VITE_API_BASE_URL=
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

FROM nginx:1.27-alpine
ENV NGINX_ENVSUBST_FILTER=^(FLEXY_TRUSTED_PROXY_SECRET|FLEXY_BACKEND_HOST)$
ENV FLEXY_BACKEND_HOST=flexy-ai-backend-production.up.railway.app
RUN apk add --no-cache ca-certificates
COPY validate-backend-host.sh /docker-entrypoint.d/05-validate-backend-host.sh
RUN chmod +x /docker-entrypoint.d/05-validate-backend-host.sh
# The official Nginx entrypoint expands the secret from the runtime environment.
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=20s --timeout=3s --start-period=10s --retries=3 CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1
