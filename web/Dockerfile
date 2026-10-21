FROM node:24-alpine AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG VITE_API=/api
RUN VITE_API=$VITE_API npm run build

FROM nginxinc/nginx-unprivileged:1.29-alpine
COPY --from=build /web/dist /usr/share/nginx/html
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
EXPOSE 8080
