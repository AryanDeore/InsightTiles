FROM node:22-alpine AS base

FROM base AS deps
RUN apk add --no-cache libc6-compat
WORKDIR /app

# --ignore-scripts: postinstall runs `pdfjs:sync`, which needs scripts/ and
# public/ from the full source tree — neither exists yet at this stage
# (only the two manifest files are copied in). It runs for real in the
# builder stage below, once COPY . . has brought the rest of the tree in.
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts

FROM base AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .

# NEXT_PUBLIC_* vars get inlined into the client bundle at build time, not
# read at container start — Railway does inject service variables into the
# build, but only ones a Dockerfile stage explicitly opts into via ARG, so
# without this the build silently falls back to the localhost:8000 default
# in lib/api.ts and every deployed client calls out to nothing.
ARG NEXT_PUBLIC_API_URL
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run pdfjs:sync
RUN npm run build

FROM base AS runner
WORKDIR /app

ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1

RUN addgroup --system --gid 1001 nodejs
RUN adduser --system --uid 1001 nextjs

COPY --from=builder /app/public ./public

RUN mkdir .next
RUN chown nextjs:nodejs .next

COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static

USER nextjs

ENV PORT=3000
EXPOSE 3000

CMD ["node", "server.js"]
