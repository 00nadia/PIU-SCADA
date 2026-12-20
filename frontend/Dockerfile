FROM node:22-alpine AS builder

WORKDIR /app

COPY package.json package-lock.json* ./
RUN npm ci

COPY . .

ARG PUBLIC_API_URL=http://localhost:8000
ARG PUBLIC_WS_URL=ws://localhost:8000/ws
ENV PUBLIC_API_URL=${PUBLIC_API_URL}
ENV PUBLIC_WS_URL=${PUBLIC_WS_URL}

RUN npm run build

FROM nginx:1.27-alpine AS runner

COPY --from=builder /app/build /usr/share/nginx/html/PIU-SCADA
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]