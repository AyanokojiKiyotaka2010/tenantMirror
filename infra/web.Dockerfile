FROM node:26-alpine
WORKDIR /web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci
COPY apps/web ./
RUN npm run build
USER node
CMD ["npm","start"]
