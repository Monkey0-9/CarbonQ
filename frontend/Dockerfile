FROM node:20-alpine
WORKDIR /app

# NEXT_PUBLIC_* variables are inlined into the client bundle during `next build`,
# so they must be supplied as build args (see docker-compose.yml).
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
# Legacy alias — lib/api.ts prefers NEXT_PUBLIC_API_URL.
ENV NEXT_PUBLIC_API=$NEXT_PUBLIC_API_URL

COPY package.json package-lock.json* ./
RUN npm ci || npm install
COPY . .
RUN npm run build
EXPOSE 3000
CMD ["npm","start"]
